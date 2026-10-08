# AUDITORÍA — Jeantren

- Fecha de la auditoría: 2026-10-03
- Alcance: todo el repositorio (Django 3.1.6 / PostgreSQL / Heroku). Solo lectura: no se modificó código, no se instalaron dependencias y no se ejecutaron migraciones.
- Estado de cada punto: `PENDIENTE` · `EN REVISIÓN` · `APLICADO` · `MODIFICADO` · `POSPUESTO` · `DESCARTADO`.
- Esfuerzo: **S** (< 2 h) · **M** (2 h – 1 día) · **L** (> 1 día).
- Limitación: no se ejecutó la aplicación ni se tiene acceso a la base de datos de producción. Los hallazgos salen de leer el código; los escenarios de carrera y de red son razonados, no reproducidos.

---

## 1. Resumen del sistema

Aplicación web de gestión comercial (ventas, inventario, crédito de clientes, caja, cuentas por pagar, presupuestos, reportes PDF) con moneda dual USD/Bs y tasa manual.

- **Stack:** Django 3.1.6, Python 3.11.7, PostgreSQL, gunicorn + whitenoise en Heroku. Frontend: AdminLTE, jQuery, DataTables, AJAX con `FormData`.
- **Estructura:** `app/config/` (settings), `app/mf/crud/` (negocio: modelos, formularios, 15 módulos de vistas, 230+ migraciones), `app/mf/user/`, `app/mf/login/`, `app/static/<modulo>/js/`.
- **No existen:** colas, jobs, Celery, modo offline, tests, CI, logging propio.

### Flujo de una venta
1. `static/sale/js/form.js` valida el carrito y hace `POST` AJAX a `/panel/ventas/registrar/` (`action=add`).
2. `SaleCreateView.post` → `addSale` (`app/mf/crud/views/sale/views.py:297-418`) abre `transaction.atomic()`.
3. Crea `Sale`; si es crédito, crea o actualiza `Credit` y crea `DetCredit`.
4. Por cada producto: `select_for_update()` → valida stock → resta → `DetSale`.
5. Responde `{id}`. El navegador recarga la página.
6. Anulación: `SaleListView` `action=return` (`views.py:58-83`) devuelve stock y revierte crédito.
7. Abonos de crédito: `credit/views.py` `action=payment`.

**Veredicto:** el camino principal de la venta es atómico y usa bloqueo de fila. Los fallos de inventario vienen de los "bordes": otras operaciones que sobrescriben el stock con datos viejos, reintentos sin idempotencia y falta de trazabilidad.

---

## 2. Escenarios que explican "el inventario a veces no se descuenta"

**A. Actualizar la tasa del dólar pisa el stock (más probable) — VI-01.**
`update_prices` recorre `Product.objects.all()` y hace `p.save()` de cada uno, escribiendo todas las columnas incluida `quantity`, sin transacción. Si durante el bucle se registra una venta, ese `save()` devuelve el producto al stock viejo. Cuanto más productos y más lenta la base de datos, más larga la ventana.

**B. Editar un producto con datos viejos — VI-02.**
El modal de editar envía `quantity` de la tabla cargada antes (`static/products/js/list.js:165`) y el servidor lo guarda como valor absoluto. Cualquier venta hecha entre la carga de la lista y el guardado se pierde.

**C. Reintento tras timeout o respuesta perdida — VI-03.**
La venta se confirma en el servidor, la respuesta no llega, el botón se rehabilita y el vendedor reintenta. Resultado: dos ventas y dos descuentos de stock.

**D. Doble anulación — VI-04.**
Dos anulaciones casi simultáneas pasan la comprobación `status == 2` sin bloqueo y devuelven el stock dos veces.

---

## 3. Hallazgos (ordenados por prioridad; ventas e inventario primero)

### 3.1 Ventas e inventario

#### VI-01 · `update_prices` reescribe todo el producto y pisa el stock
- **Categoría:** Inventario / Concurrencia · **Severidad:** Crítica · **Estado:** APLICADO (pendiente de prueba manual)
- **Archivos:** `app/mf/crud/views/dashboard/views.py:75-81` (llamado desde `:53-73`)
- **Qué pasa:** carga todos los productos en memoria y guarda cada uno completo. Cualquier cambio de `quantity` ocurrido entre la lectura y el `save()` se sobrescribe.
- **Ejemplo:** producto X con stock 10 → se inicia la actualización de tasa → caja vende 3 (stock 7) → el bucle llega a X y guarda 10.
- **Solución:** actualizar solo precios, de forma atómica en la base de datos: `Product.objects.update(price_bs=F('price_dl') * tasa)` dentro de `transaction.atomic()`, o `save(update_fields=['price_bs'])`. Añadir test.
- **Esfuerzo:** S

#### VI-02 · Editar un producto guarda el stock como valor absoluto desde datos viejos
- **Categoría:** Inventario / Concurrencia · **Severidad:** Crítica · **Estado:** APLICADO (pendiente de prueba manual)
- **Archivos:** `app/mf/crud/views/product/views.py:140-153`; `app/static/products/js/list.js:165`
- **Qué pasa:** el formulario de edición reenvía el stock que el navegador tenía al abrir la tabla y el servidor lo escribe tal cual, sin bloqueo.
- **Solución:** que `edit` no modifique `quantity` (el stock cambia solo por ventas, anulaciones y entradas registradas) o, si debe poder ajustarse, que sea un ajuste explícito con motivo, bloqueo de fila y registro de movimiento (ver VI-06).
- **Esfuerzo:** M

#### VI-03 · Sin idempotencia ni control de timeout: un reintento duplica la venta
- **Categoría:** Ventas / Resiliencia · **Severidad:** Alta · **Estado:** DESCARTADO
- **Archivos:** `app/static/sale/js/form.js:60-87`; `app/static/js/functions.js:77-102`; `app/mf/crud/views/sale/views.py:297-418`
- **Qué pasa:** el cliente no define `timeout` y, en `.fail`, rehabilita el botón con el carrito intacto. El servidor no recibe ni verifica ninguna clave de operación. Router de Heroku corta a los 30 s, gunicorn no tiene configuración propia.
- **Ejemplo:** venta confirmada en servidor + respuesta perdida → el vendedor reintenta → segunda venta con otro número de factura y segundo descuento de stock.
- **Solución:** generar un UUID por intento de venta en el navegador, enviarlo con el POST y guardarlo en `Sale` con restricción `unique`; si ya existe, devolver la venta existente. En el cliente, ante error de red, consultar el estado de la operación antes de permitir reintentar.
- **Esfuerzo:** M

#### VI-04 · Anulación sin bloqueo: doble devolución de stock
- **Categoría:** Inventario / Concurrencia · **Severidad:** Alta · **Estado:** APLICADO (pendiente de prueba manual)
- **Archivos:** `app/mf/crud/views/sale/views.py:58-83`
- **Qué pasa:** `sale.status` se lee fuera de la transacción y sin `select_for_update`. Dos peticiones simultáneas devuelven el stock dos veces. Además suma con `float`, por producto, leyendo y guardando.
- **Solución:** dentro de `atomic()`, `Sale.objects.select_for_update().get(...)`, volver a comprobar el estado y devolver stock con `F('quantity') + cantidad`.
- **Esfuerzo:** S

#### VI-05 · `IncreaseProduct` y `delete` de producto: leer, sumar en Python y guardar el objeto completo
- **Categoría:** Inventario / Concurrencia · **Severidad:** Alta · **Estado:** APLICADO (pendiente de prueba manual)
- **Archivos:** `app/mf/crud/views/product/views.py:155-175`
- **Qué pasa:** `p.quantity = float(p.quantity) + float(...)` y `p.save()` sin bloqueo ni `update_fields`. Una entrada de mercancía concurrente con una venta pierde una de las dos escrituras. Se mezcla `float` con campos `Decimal`.
- **Solución:** `Product.objects.filter(pk=...).update(quantity=F('quantity') + Decimal(...))` dentro de `atomic()`, con `Decimal`, y `update_fields` en el borrado lógico.
- **Esfuerzo:** S

#### VI-06 · No existe histórico de movimientos de inventario
- **Categoría:** Trazabilidad · **Severidad:** Alta · **Estado:** DESCARTADO
- **Archivos:** `app/mf/crud/models.py` (`Product`), `product/views.py`
- **Qué pasa:** el stock es un solo número que se sobrescribe. Entradas, ajustes, ventas y anulaciones no dejan rastro (quién, cuándo, cuánto, stock antes y después). Hoy, si una venta no descontó, no hay forma de comprobarlo ni de reconstruir el stock correcto.
- **Solución:** tabla `InventoryMovement` (producto, delta, stock resultante, tipo, referencia a venta o usuario, fecha), escrita dentro de las mismas transacciones que mueven stock. Esto es endurecimiento para auditar, no una funcionalidad nueva de negocio.
- **Esfuerzo:** M

#### VI-07 · Sin logging: los fallos de una venta no dejan rastro
- **Categoría:** Trazabilidad · **Severidad:** Alta · **Estado:** APLICADO (pendiente de prueba manual)
- **Archivos:** `app/mf/crud/views/sale/views.py:292-294, 413-416` y resto de vistas (13 `print`, 0 usos de `logging`)
- **Qué pasa:** las excepciones se convierten en `data['error'] = str(e)` sin registrar traza ni contexto (usuario, productos, factura).
- **Solución:** `logging.getLogger(__name__).exception(...)` con usuario, id de operación y productos; mensaje genérico para el usuario; configurar `LOGGING` a consola.
- **Esfuerzo:** S

#### VI-08 · Número de factura sin garantía de unicidad
- **Categoría:** Ventas / Integridad · **Severidad:** Alta · **Estado:** APLICADO (pendiente de prueba manual)
- **Archivos:** `app/mf/crud/views/sale/views.py:426-434`; `app/mf/crud/models.py` (`Sale.invoice_number`, sin `unique`)
- **Qué pasa:** `Sale.objects.last()` + 1 sin bloqueo: dos ventas simultáneas obtienen el mismo número. Si el último número no es numérico, el `except:` desnudo reinicia la numeración en `00000001`.
- **Solución:** contador en tabla con `select_for_update` (o secuencia de PostgreSQL), restricción `unique` (tras revisar duplicados existentes) y sin `except` genérico.
- **Esfuerzo:** M

#### VI-09 · El servidor confía en totales y pagos enviados por el navegador
- **Categoría:** Ventas / Integridad · **Severidad:** Alta · **Estado:** DESCARTADO
- **Archivos:** `app/mf/crud/views/sale/views.py:314-340, 402-409`
- **Qué pasa:** `total`, `discount` y `received*` vienen del cliente; los precios de las líneas sí se leen de la base de datos. Si el precio cambia (por ejemplo, tras actualizar la tasa) entre cargar el carrito y enviarlo, la cabecera y el detalle no cuadran. Tampoco se valida en el servidor que los pagos cubran el total ni que el descuento sea razonable.
- **Solución:** recalcular subtotal y total en el servidor a partir de `DetSale`; validar descuento (≥ 0, ≤ subtotal) y pagos (suma ≥ total para contado).
- **Esfuerzo:** M

#### VI-10 · Crédito y abonos: saldo con `float`, sin bloqueo y reversos incorrectos
- **Categoría:** Ventas / Crédito · **Severidad:** Alta · **Estado:** APLICADO PARCIAL (pendiente de prueba manual)
- **Archivos:** `app/mf/crud/views/credit/views.py:79-140, 148-160`
- **Qué pasa:**
  - `payment` calcula `totalDebt` con `float` leído sin bloqueo (carrera con una venta a crédito del mismo cliente) y no valida sobrepago.
  - `deleteItem` suma `d.quantity` al saldo sin comprobar que la fila ya estuviera anulada (doble clic = deuda duplicada) ni el signo de la operación (`+` o `-`).
  - `delete` compara `group != 1` (un objeto contra un entero): siempre es verdadero, así que nadie puede borrar créditos.
- **Solución:** `select_for_update` sobre `Credit`, `Decimal`, validar que el abono ≤ saldo, y que `deleteItem` ignore filas ya anuladas y respete la operación.
- **Esfuerzo:** M

#### VI-11 · Stock negativo permitido
- **Categoría:** Inventario / Validación · **Severidad:** Media · **Estado:** APLICADO (pendiente de prueba manual)
- **Archivos:** `app/mf/crud/views/product/views.py:140-164`; `app/mf/crud/models.py`
- **Qué pasa:** `edit` e `IncreaseProduct` aceptan cantidades negativas y no hay restricción en la base de datos.
- **Solución:** validar en la vista y añadir `CheckConstraint(quantity >= 0)` tras limpiar datos existentes.
- **Esfuerzo:** S

#### VI-12 · Decimales inconsistentes entre stock y detalle de venta
- **Categoría:** Inventario / Modelo de datos · **Severidad:** Media · **Estado:** APLICADO (requiere ejecutar la migración 0327)
- **Archivos:** `app/mf/crud/models.py` (`Product.quantity` 3 decimales; `DetSale.quantity` 2 decimales)
- **Qué pasa:** vender 0,125 descuenta 0,125 del stock pero guarda 0,12 en el detalle; al anular se devuelve 0,12.
- **Solución:** igualar a 3 decimales con migración y revisar `DetSale.toJSON` (`'.0f'` redondea).
- **Esfuerzo:** S

#### VI-13 · La anulación no deja responsable ni motivo
- **Categoría:** Ventas / Trazabilidad · **Severidad:** Media · **Estado:** APLICADO (requiere ejecutar la migración 0328)
- **Archivos:** `app/mf/crud/views/sale/views.py:58-83`; `app/mf/crud/models.py` (`Sale`)
- **Qué pasa:** solo cambia `status` a 2. No hay usuario, fecha ni motivo de anulación. No existen devoluciones parciales.
- **Solución:** campos `cancelled_by`, `cancelled_at`, `cancel_reason`, con permiso específico.
- **Esfuerzo:** S

#### VI-14 · Riesgo de deadlock en ventas simultáneas
- **Categoría:** Ventas / Concurrencia · **Severidad:** Media · **Estado:** APLICADO (pendiente de prueba manual)
- **Archivos:** `app/mf/crud/views/sale/views.py:385-386`
- **Qué pasa:** los productos se bloquean en el orden del carrito. Dos ventas con los mismos productos en orden distinto pueden bloquearse entre sí; PostgreSQL aborta una y el usuario ve un error técnico.
- **Solución:** ordenar los ids antes de bloquear (`select_for_update().filter(pk__in=ids).order_by('pk')`).
- **Esfuerzo:** S

#### VI-15 · Mensajes de excepción internos se muestran al usuario
- **Categoría:** Ventas / Manejo de errores · **Severidad:** Baja · **Estado:** APLICADO (pendiente de prueba manual)
- **Archivos:** todas las vistas `post` (`data['error'] = str(e)`)
- **Solución:** mensajes genéricos al usuario y detalle en el log (junto con VI-07).
- **Esfuerzo:** S

### 3.2 Seguridad

#### SEG-01 · `SaleCreateView` no exige login ni permisos
- **Categoría:** Seguridad / Autorización · **Severidad:** Crítica · **Estado:** APLICADO (pendiente de prueba manual)
- **Archivos:** `app/mf/crud/views/sale/views.py:105`
- **Qué pasa:** `class SaleCreateView(CreateView, LoginRequiredMixin, ValidatePermissionMixin)`. Con `CreateView` primero en el orden de herencia, `View.dispatch` nunca llama a los mixins, así que `LoginRequiredMixin` y `ValidatePermissionMixin` no se ejecutan. Cualquier persona sin sesión podría hacer `POST` a `/panel/ventas/registrar/` (crear ventas, descontar stock, registrar movimientos de caja, crear clientes y productos). Los demás permisos de esa vista (`action=addProduct`, etc.) dependen de `request.user`, que sería anónimo.
- **Solución:** poner los mixins antes de `CreateView`: `class SaleCreateView(LoginRequiredMixin, ValidatePermissionMixin, CreateView)`; añadir test de acceso anónimo. Hay que confirmarlo contra el sitio desplegado.
- **Esfuerzo:** S

#### SEG-02 · Gestión de usuarios sin comprobación de permisos (escalada de privilegios)
- **Categoría:** Seguridad / Autorización · **Severidad:** Crítica · **Estado:** APLICADO (pendiente de prueba manual)
- **Archivos:** `app/mf/user/views.py:19-90`
- **Qué pasa:** `UserListView` solo usa `LoginRequiredMixin` (`permission_required` se declara pero nadie lo usa). Las acciones `edit` y `delete` no comprueban permisos: cualquier usuario autenticado puede cambiar la contraseña de otro, asignarle el grupo 1 (superusuario) o borrar usuarios. `edit` además cambia la contraseña siempre.
- **Solución:** `ValidatePermissionMixin` y comprobación explícita por acción; no permitir autoasignación de grupo; `edit` sin contraseña vacía.
- **Esfuerzo:** S

#### SEG-03 · Varias acciones de escritura sin comprobación de permisos
- **Categoría:** Seguridad / Autorización · **Severidad:** Alta · **Estado:** APLICADO (pendiente de prueba manual)
- **Archivos:** `crud/views/brand|category|method|type|budget/views.py` (cero `ValidatePermissions`, incluidos `add`, `edit` y `delete`); `ValidatePermissionMixin` solo exige el permiso `view_*` al entrar
- **Qué pasa:** cualquier usuario con permiso de lectura de esa pantalla puede crear, editar o borrar (por ejemplo, borrar presupuestos o métodos de pago, y `Method_pay`, que alimenta los reportes de caja).
- **Solución:** comprobar `add_`, `change_`, `delete_` por acción. Idealmente centralizarlo (ver BP-01).
- **Esfuerzo:** M

#### SEG-04 · Credenciales y `SECRET_KEY` por defecto en el repositorio
- **Categoría:** Seguridad / Secretos · **Severidad:** Alta · **Estado:** APLICADO (requiere configurar Heroku antes de desplegar)
- **Archivos:** `app/config/settings.py:28, 77-86`; `app/config/settings_production.py:28`
- **Qué pasa:** `SECRET_KEY` con valor por defecto en el código (también en el historial de git), `DEBUG=True` por defecto y base de datos `master/master` fija. Si falta `DJANGO_PRODUCTION_ENV`, la aplicación arranca en modo inseguro sin avisar.
- **Solución:** sin valores por defecto para `SECRET_KEY` ni para la clave de base de datos; `DEBUG=False` por defecto; rotar la `SECRET_KEY` actual (invalida sesiones); unificar `settings` con variables de entorno.
- **Esfuerzo:** S

#### SEG-05 · `ALLOWED_HOSTS = ["*"]` y sin endurecimiento de cookies/HTTPS
- **Categoría:** Seguridad / Configuración · **Severidad:** Media · **Estado:** APLICADO (pendiente de prueba manual)
- **Archivos:** `app/config/settings.py:35`, `settings_production.py:34`
- **Qué pasa:** no se definen `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, `SECURE_SSL_REDIRECT`, HSTS ni `SESSION_COOKIE_AGE`.
- **Solución:** lista de hosts explícita y los ajustes de seguridad estándar de `manage.py check --deploy`.
- **Esfuerzo:** S

#### SEG-06 · `csrf_exempt` innecesario en 17 vistas
- **Categoría:** Seguridad / CSRF · **Severidad:** Alta · **Estado:** APLICADO (requiere prueba manual de todas las pantallas)
- **Archivos:** `@method_decorator(csrf_exempt)` en todas las vistas con `post` (`grep csrf_exempt` → 17)
- **Qué pasa:** `static/js/ajax.js` ya envía `X-CSRFToken` en cada petición AJAX, así que la exención no hace falta y permite que otra página fuerce acciones (anular ventas, borrar registros) con la sesión de un usuario conectado.
- **Solución:** quitar el decorador y probar cada pantalla. Verificar que los `FormData` envíen la cabecera (el script ya lo hace con `$.ajaxSetup`).
- **Esfuerzo:** M

#### SEG-07 · Sin protección contra fuerza bruta en el login; usuarios sin política de contraseña efectiva
- **Categoría:** Seguridad / Autenticación · **Severidad:** Media · **Estado:** DESCARTADO
- **Archivos:** `app/mf/login/views.py`; `app/mf/user/views.py:40-47`
- **Qué pasa:** sin límite de intentos. Al crear usuarios, `set_password` se usa sin ejecutar los validadores configurados en `AUTH_PASSWORD_VALIDATORS`.
- **Solución:** limitar intentos (por ejemplo con `django-axes` o un contador propio) y llamar a `validate_password`.
- **Esfuerzo:** M

#### SEG-08 · Posible XSS almacenado en tablas y combos
- **Categoría:** Seguridad / XSS · **Severidad:** Media · **Estado:** APLICADO (pendiente de prueba manual)
- **Archivos:** `app/static/sale/js/form.js:159` y renders equivalentes en `app/static/*/js/list.js` (plantillas de cadena con `${row.product}`, `${row.names}` insertadas como HTML)
- **Qué pasa:** nombres de producto, marca o cliente se insertan sin escapar. Un usuario con permiso para crear productos o clientes puede inyectar HTML/JS que se ejecuta en la sesión de un administrador.
- **Solución:** escapar con una función `escapeHtml` o usar `.text()`. En plantillas, `{{ det | safe }}` y `{{ dl.dolar1 | safe }}` (`sale/create.html:407-408`) hoy solo reciben datos propios, pero conviene usar `json_script`.
- **Esfuerzo:** M

#### SEG-09 · Dependencias desactualizadas y vulnerables
- **Categoría:** Seguridad / Dependencias · **Severidad:** Alta · **Estado:** DESCARTADO
- **Archivos:** `requirements.txt`
- **Qué pasa:** Django 3.1.6 está fuera de soporte (hay varias CVE conocidas sin parche, incluidas inyecciones SQL y de directorio); `PyPDF2 1.26` junto a `pypdf`, `flake8 2.3.0`, `pep8`, `autopep8` y `legacy-cgi` están instalados en producción sin necesidad. Python 3.11 no es una versión oficialmente soportada por Django 3.1. No pude ejecutar `pip-audit` (sin instalar nada), así que la lista exacta de CVE queda por verificar.
- **Solución:** subir a Django 4.2 LTS en pasos (3.2 → 4.2), separar `requirements-dev.txt`, quitar paquetes sin uso y ejecutar `pip-audit` en CI.
- **Esfuerzo:** L

#### SEG-10 · Archivos subidos (media) sin almacenamiento persistente; media servida solo con `DEBUG`
- **Categoría:** Seguridad / Configuración · **Severidad:** Media · **Estado:** DESCARTADO
- **Archivos:** `app/config/urls.py:34-35`, `settings.py` (`MEDIA_ROOT`), plantillas PDF con `https://jeantren-86cc3b8c232c.herokuapp.com/media/img/logo/logo.png`
- **Qué pasa:** `static()` no sirve nada con `DEBUG=False`, y el disco de Heroku es efímero, así que el logo y las imágenes de usuario se pierden en cada reinicio. La URL del logo está fija en el código.
- **Solución:** almacenamiento externo (S3 o similar) o servir el logo como estático; URL por configuración. Validar tipo y tamaño de imagen.
- **Esfuerzo:** M

#### SEG-11 · Autorización por número de grupo fijo (`group.id == 1`) y fallos silenciosos
- **Categoría:** Seguridad / Autorización · **Severidad:** Media · **Estado:** APLICADO (pendiente de prueba manual)
- **Archivos:** `cashMovement/views.py:56`, `credit/views.py:147,154`, `dashboard/views.py:42,46`, `crud/mixins.py` (`ValidatePermissionMixin` con `except:` desnudo), `IsSuperuserMixin` (devuelve un `reverse_lazy`, no una respuesta; no se usa)
- **Qué pasa:** se asume que el grupo 1 es administrador. Un usuario sin grupo provoca `AttributeError` capturado como "error". En `ValidatePermissionMixin`, cualquier excepción se convierte en "acceso denegado" y se oculta.
- **Solución:** usar `user.has_perm(...)` o `is_superuser`, y quitar `IsSuperuserMixin` o corregirlo.
- **Esfuerzo:** M

### 3.3 Buenas prácticas

#### BP-01 · Lógica de negocio dentro de vistas gigantes y duplicadas
- **Categoría:** Estructura · **Severidad:** Media · **Estado:** APLICADO PARCIAL (pendiente de prueba manual)
- **Archivos:** `sale/views.py` (964 líneas), `product/views.py`, `forms.py` (786 líneas)
- **Qué pasa:** cada vista mezcla permisos, reglas y respuesta en un `if action == ...`. La función `link_callback` de PDF está copiada en 6 vistas; la validación de permisos se repite 22 veces.
- **Solución:** extraer servicios (`services/sales.py`, `services/inventory.py`) con las reglas de stock en un solo lugar; un decorador de permisos por acción. Es la base para que VI-01 a VI-05 no vuelvan a aparecer.
- **Esfuerzo:** L

#### BP-02 · Defaults de fecha evaluados al arrancar el servidor
- **Categoría:** Modelo de datos · **Severidad:** Media · **Estado:** APLICADO (requiere ejecutar la migración 0329)
- **Archivos:** `app/mf/crud/models.py` (`default=date.today().strftime(...)` en `Sale`, `Credit`, `DetCredit`, `Debt`, `Eventos`, etc.)
- **Qué pasa:** se evalúa una sola vez al importar el módulo: un servidor que lleva días encendido usaría la fecha de arranque en los registros que no la asignan.
- **Solución:** `default=date.today` (sin paréntesis) o `auto_now_add`.
- **Esfuerzo:** S

#### BP-03 · Fechas y montos guardados como texto o `float`
- **Categoría:** Modelo de datos · **Severidad:** Media · **Estado:** APLICADO PARCIAL (pendiente de prueba manual)
- **Archivos:** `models.py` (`datehour` como `CharField`); varias vistas calculan con `float` (`credit`, `product`, `sale` reportes)
- **Qué pasa:** `datehour` no se puede ordenar ni filtrar de forma fiable; los `float` acumulan errores de redondeo en caja y reportes.
- **Solución:** `DateTimeField` y `Decimal` en todo el cálculo monetario.
- **Esfuerzo:** L

#### BP-04 · Métodos `__str__` rotos
- **Categoría:** Modelo de datos · **Severidad:** Baja · **Estado:** APLICADO
- **Archivos:** `models.py` (`Dolar.__str__` devuelve un `Decimal`; `Client.__str__` usa `self.identity.identity`; `DetSale.__str__` y `DetBudget.__str__` usan `prod.name`; `DetCredit.__str__` devuelve un entero; `CashMovement.__str__` devuelve un datetime)
- **Qué pasa:** el admin de Django y cualquier `str(obj)` lanzan excepción.
- **Solución:** devolver siempre `str`.
- **Esfuerzo:** S

#### BP-05 · Excepciones tragadas en reportes y PDFs
- **Categoría:** Manejo de errores · **Severidad:** Media · **Estado:** APLICADO (pendiente de prueba manual)
- **Archivos:** `sale/views.py:527, 706, 733, 855, 961` y otras vistas de PDF (`except: pass`)
- **Qué pasa:** un reporte con error devuelve datos vacíos o redirige sin avisar; los totales de caja podrían estar incompletos sin que nadie lo note. `SalesPdfView.get` imprime variables que pueden no existir (`movements` en `type == 2`).
- **Solución:** capturar excepciones concretas, registrar y mostrar un error claro.
- **Esfuerzo:** M

#### BP-06 · Repositorio con archivos generados y puntos de entrada inconsistentes
- **Categoría:** Estructura / Despliegue · **Severidad:** Media · **Estado:** APLICADO PARCIAL
- **Archivos:** `.gitignore` (solo `env` y `app/manage.py`); 1.246 archivos `__pycache__` versionados; `manage.py` raíz apunta a `app.config.settings` mientras `wsgi.py` usa `config.settings`; `Procfile` duplicado
- **Qué pasa:** `app/manage.py` está ignorado, por lo que no está versionado; el `manage.py` raíz no coincide con la estructura real. Los `.pyc` ensucian el historial.
- **Solución:** `.gitignore` estándar (`__pycache__/`, `.env`, `media/`, `staticfiles/`), `git rm --cached` de los `.pyc`, un solo `manage.py` y un solo `Procfile` documentados.
- **Esfuerzo:** S

#### BP-07 · Migraciones masivas con nombres automáticos
- **Categoría:** Migraciones · **Severidad:** Baja · **Estado:** POSPUESTO
- **Archivos:** `app/mf/crud/migrations/` (más de 230); `app/mf/login/migration/` (carpeta mal llamada)
- **Qué pasa:** arranque de pruebas y despliegues lentos, historial difícil de revisar.
- **Solución:** no tocar en producción; planear un squash controlado cuando haya tests.
- **Esfuerzo:** M

### 3.4 Automatización

#### AUT-01 · Sin tests
- **Categoría:** Automatización · **Severidad:** Alta · **Estado:** DESCARTADO
- **Archivos:** `crud/tests.py`, `user/tests.py`, `login/tests.py` (vacíos)
- **Qué pasa:** ningún caso protege ventas ni inventario. Los hallazgos VI-01 a VI-14 no se detectarían ante una regresión.
- **Solución:** tests de integración para venta (éxito, stock insuficiente, rollback), anulación, concurrencia (`TransactionTestCase`), actualización de tasa, permisos y acceso anónimo. Cada corrección de la Fase 4 llevará su test.
- **Esfuerzo:** L

#### AUT-02 · Sin CI/CD, linters ni verificación de despliegue
- **Categoría:** Automatización · **Severidad:** Media · **Estado:** DESCARTADO
- **Archivos:** no existe `.github/`, ni configuración de linter
- **Solución:** GitHub Actions con `manage.py check --deploy`, `makemigrations --check`, tests y `pip-audit`.
- **Esfuerzo:** M

#### AUT-03 · Sin monitoreo, alertas ni evidencia de respaldos
- **Categoría:** Automatización · **Severidad:** Alta · **Estado:** DESCARTADO
- **Archivos:** ninguno (ausencia)
- **Qué pasa:** no hay Sentry ni equivalente, ni health-check, ni evidencia de respaldos programados de PostgreSQL. No pude verificar la configuración de Heroku (depende del plan).
- **Solución:** confirmar copias automáticas y probar una restauración; añadir Sentry y alerta de errores 5xx; endpoint `/health/`.
- **Esfuerzo:** M

### 3.5 Rendimiento y estabilidad

#### REN-01 · Consultas N+1 y listados sin paginación
- **Categoría:** Rendimiento · **Severidad:** Media · **Estado:** APLICADO PARCIAL (pendiente de prueba manual)
- **Archivos:** `models.py` (`Sale.toJSON`, `Product.toJSON`, `Credit.toJSON`, que consultan relaciones por cada fila); `sale/views.py:44` (listado), `:811-857` (`getByProducts` llama a `toJSON()` dentro de un bucle anidado: consultas en cantidad cuadrática); `product/views.py:41-60`; `dashboard/views.py` (36 consultas por gráfico)
- **Qué pasa:** con miles de ventas, el listado y los reportes tardan segundos o superan los 30 s de Heroku, lo que además alimenta el Escenario C.
- **Solución:** `select_related`/`prefetch_related`, agregaciones en la base de datos y paginación del lado del servidor.
- **Esfuerzo:** L

#### REN-02 · Índices faltantes
- **Categoría:** Rendimiento · **Severidad:** Media · **Estado:** APLICADO (requiere ejecutar la migración 0330)
- **Archivos:** `models.py` (`Sale.datejoined`, `Sale.status`, `DetCredit.last_credit_date`, `CashMovement.date_time`, `Product.status`/`code`)
- **Qué pasa:** los filtros por fecha y estado de reportes y listados no tienen índice (más allá de las claves foráneas).
- **Solución:** `db_index=True` o `Meta.indexes` con migración.
- **Esfuerzo:** S

#### REN-03 · Gunicorn sin configuración y generación de PDF dentro de la petición
- **Categoría:** Estabilidad · **Severidad:** Media · **Estado:** APLICADO (pendiente de prueba manual)
- **Archivos:** `Procfile`, `app/Procfile` (`gunicorn config.wsgi`), vistas PDF con `xhtml2pdf`
- **Qué pasa:** un solo worker síncrono con timeout de 30 s: un PDF pesado bloquea a todos los usuarios y puede matar al worker a mitad de una venta (rollback seguro, pero el vendedor ve un error).
- **Solución:** `--workers`, `--timeout` y `--max-requests` explícitos (o variable `WEB_CONCURRENCY`) y pasar los reportes pesados a consultas más eficientes.
- **Esfuerzo:** S

#### REN-04 · Punto único de falla en la tasa del dólar
- **Categoría:** Estabilidad · **Severidad:** Baja · **Estado:** APLICADO (pendiente de prueba manual)
- **Archivos:** `crud/functions.py` (`get_dollar`), `sale/views.py` (`Dolar.objects.get(pk=1)`)
- **Qué pasa:** si falta la fila `pk=1`, `get_dollar` crea una con valor 0 (`except:` desnudo) y las ventas se registrarían con tasa 0.
- **Solución:** rechazar ventas si la tasa es 0 o está vacía.
- **Esfuerzo:** S

---

## 4. Plan de trabajo sugerido (Fase 4, modo wizard)

Orden propuesto para estabilizar:

1. SEG-01, SEG-02 (acceso sin autenticación o con escalada de privilegios) — ambas son pequeñas y urgentes.
2. VI-01, VI-02, VI-05 (pérdida de stock confirmada en el código).
3. VI-04, VI-03, VI-08 (duplicados y numeración).
4. VI-07, VI-06 (para poder investigar casos reales después).
5. AUT-01 mínimo (tests de venta/anulación) junto a cada paso anterior.
6. Resto por prioridad: VI-09 y VI-10, SEG-03 a SEG-06, SEG-09, y lo demás.

## 5. Registro de decisiones

| ID | Decisión | Fecha | Notas |
|---|---|---|---|
| — | Regla general: no se agregan tests automáticos en ningún punto; las pruebas las hace el usuario manualmente al terminar todos los ajustes. | 2026-10-03 | Aplica a toda la Fase 4. |
| VI-01 | APLICADO | 2026-10-03 | `update_prices` ahora es un único `UPDATE` de `price_bs` con `F()`; la actualización de la tasa y de los precios va en la misma transacción con `select_for_update` sobre `Dolar`. Sin tests. Prueba manual sugerida: cambiar la tasa mientras se registra una venta y verificar que el stock no vuelva atrás; revisar `price_bs` de varios productos. |
| VI-02 | APLICADO (opción B) | 2026-10-03 | `edit` bloquea la fila y solo cambia el stock si el usuario lo modificó y el stock en base de datos sigue igual al que vio; si no, rechaza con mensaje. `list.js` envía `quantity_original`. Sin tests. |
| VI-05 | APLICADO | 2026-10-03 | `IncreaseProduct` suma con `F()` + `Decimal` en un solo UPDATE; `delete` bloquea la fila y guarda solo `code` y `status`. Sin tests. |
| VI-04 | APLICADO | 2026-10-03 | La anulación bloquea la venta con `select_for_update`, revalida `status` dentro de la transacción y devuelve el stock con `F()`. Sin tests. |
| VI-03 | DESCARTADO | 2026-10-03 | Decisión del usuario: la venta duplicada queda en el historial y se puede anular manualmente (la anulación devuelve stock y revierte crédito; las anuladas se excluyen de los reportes). Riesgo aceptado: si nadie nota el duplicado, stock y caja quedan descontados dos veces; la factura anulada consume número. Mitigación operativa: revisar el listado antes de reintentar una venta que dio error. |
| VI-06 | DESCARTADO | 2026-10-03 | Decisión del usuario. Riesgo aceptado: sigue sin haber historial de movimientos de stock; investigar una diferencia dependerá de las ventas (`DetSale`) y de los logs de VI-07. |
| VI-07 | APLICADO | 2026-10-03 | `LOGGING` a consola para el logger `mf` (al final de `settings.py`). `logger.exception` en el `except` de `post` de 16 vistas (incluye contexto de usuario/acción); en `addSale` registra usuario, cliente y payload al fallar, y una línea INFO al guardar la venta; la anulación registra INFO al completarse. Mensajes al usuario sin cambios (VI-15). `user/forms.py` y los `except` internos de reportes/PDF quedan sin tocar. Sin tests. |
| VI-08 | APLICADO | 2026-10-03 | Numeración de facturas y presupuestos serializada con `pg_advisory_xact_lock`; ya no se reinicia en 1 ante un último número no numérico (busca entre los últimos 50 o falla con mensaje). Sin migración. Pendiente (no incluido): restricción `unique` en `invoice_number`, requiere revisar duplicados existentes. Sin tests. |
| VI-09 | DESCARTADO | 2026-10-03 | Decisión del usuario. Riesgo aceptado: el servidor sigue confiando en `total`, `discount` y `received*` del navegador; un cambio de precio entre armar y enviar el carrito puede dejar la cabecera y el detalle con centavos de diferencia. |
| VI-10 | APLICADO PARCIAL | 2026-10-03 | Aplicado: `payment` en `atomic()` con `select_for_update` sobre `Credit` y `Decimal`; "marcar todo como pagado" igual pero con `Decimal`; `deleteItem` bloquea abono y crédito, rechaza filas ya eliminadas y filas que no sean abonos, suma con `Decimal`. Descartado por el usuario: validar monto > 0, validar que el abono no supere la deuda (siguen permitidos sobrepago y montos negativos) y cualquier cambio a `delete` del crédito (`group != 1` sigue siendo siempre verdadero, funciona como candado accidental; ver SEG-11). Sin tests. |
| VI-11 | APLICADO | 2026-10-03 | Validación en servidor: `edit` (si cambia la cantidad) y altas de producto (`product/views.py`, `sale/views.py`) rechazan cantidad < 0; `IncreaseProduct` no permite que el stock resultante sea < 0 (condición en el mismo UPDATE). No incluido: `CheckConstraint` en BD (requiere revisar stocks negativos existentes) ni corrección de stocks negativos actuales. Sin tests. |
| VI-12 | APLICADO | 2026-10-03 | `DetSale.quantity` pasa a 3 decimales (igual que `Product.quantity`); migración `0327_alter_detsale_quantity.py` (solo amplía precisión, sin pérdida de datos) creada a mano, **pendiente de ejecutar al desplegar** (`python manage.py migrate`). `DetSale.toJSON` ya no oculta los decimales. `DetBudget` no se toca. Sin tests. |
| VI-13 | APLICADO | 2026-10-03 | `Sale` gana `cancelled_by`, `cancelled_at`, `cancel_reason`; migración `0328_sale_cancellation_fields.py` creada a mano, **pendiente de ejecutar** (después de la 0327). La anulación exige un motivo (cuadro de texto en `sale/js/list.js`, validado en servidor, máx. 255), guarda usuario y fecha, y el detalle de la venta lo muestra. Sin devoluciones parciales. Sin tests. |
| VI-14 | APLICADO | 2026-10-03 | `addSale` bloquea todos los productos del carrito en una sola consulta ordenada por id antes de procesar las líneas. Sin tests. |
| VI-15 | APLICADO (ampliado) | 2026-10-03 | Nuevo en `crud/functions.py`: `UserError`, `error_message(e)` y `log_error`. Los `raise Exception` con texto para el usuario pasan a `UserError`; el `except` de las 16 vistas usa `error_message(e)`, que traduce errores conocidos a mensajes concretos (registro duplicado con el campo y valor, registro relacionado/protegido, campo obligatorio faltante, registro inexistente, formato numérico o de fecha inválido, tasa en 0, deadlock, pérdida de conexión) y solo usa el mensaje genérico "Ocurrió un error inesperado. Intenta de nuevo o avisa al administrador." cuando no hay uno concreto. El log (VI-07) conserva la traza: `UserError` como warning, el resto como error con traza. Los `str(e)` de `forms.py` (métodos `save()` de formularios) no se tocaron. Sin tests. |
| SEG-01 | APLICADO | 2026-10-03 | `SaleCreateView(LoginRequiredMixin, ValidatePermissionMixin, CreateView)`: ahora exige sesión y el permiso `add_sale`. Los grupos de vendedores deben tener `add_sale`. Prueba manual sugerida: abrir `/panel/ventas/registrar/` sin sesión (debe redirigir al login) y con un vendedor (debe funcionar). Sin tests. |
| SEG-02 | APLICADO | 2026-10-03 | `UserListView` solo permite el acceso a superusuarios (POST devuelve error JSON; página redirige al inicio); `edit` solo cambia la contraseña si se envía una nueva; `delete` impide borrarse a sí mismo; el enlace "Usuarios" del menú se muestra solo a superusuarios. Prueba manual sugerida: entrar con un "Usuario de venta" (no debe ver el menú ni poder abrir `/usuarios/list/`) y editar un usuario dejando la contraseña vacía (debe conservar la anterior). Sin tests. |
| SEG-03 | APLICADO (alcance corregido) | 2026-10-03 | Alcance real: brand/category/method/type NO tenían el problema (su `permission_required` exige view+add+change+delete). Nuevo `require_perm(user, codename)` en `crud/functions.py`. Permisos añadidos: anular venta `change_sale`; movimiento de caja desde ventas `add_cashmovement`; crear cliente desde ventas `add_client`; abonos de crédito `change_credit`; cuentas por pagar `add_debt` / `change_debt` (abono y aumento); borrar cuenta por pagar `delete_debt` (antes `delete_product`); borrar presupuesto `delete_budget`. **Antes de desplegar**: verificar en `/interno/` → Grupos que los grupos que necesitan estas funciones (p. ej. "Usuario de venta") tengan esos permisos. Sin tests. |
| SEG-04 | APLICADO | 2026-10-03 | `DEBUG` por defecto `False` (desarrollo local: `DJANGO_DEBUG=True`); `SECRET_KEY` sin valor por defecto en producción (en `settings.py` solo hay una clave de desarrollo cuando `DEBUG=True`). **Acciones del usuario antes de desplegar**: definir `SECRET_KEY` nueva en Heroku (rotar la anterior, que sigue en el historial de git), confirmar `DJANGO_PRODUCTION_ENV=True` o `DJANGO_DEBUG=False`, y poner `DJANGO_DEBUG=True` en el entorno local. Las credenciales `master/master` de la base de datos local no se tocaron. Sin tests. |
| SEG-05 | APLICADO | 2026-10-03 | `ALLOWED_HOSTS` desde la variable de entorno `ALLOWED_HOSTS` (por defecto: localhost, 127.0.0.1 y `jeantren-86cc3b8c232c.herokuapp.com`); `django_heroku.settings(..., allowed_hosts=False)` para que no lo pise. Con `DEBUG` apagado: `SECURE_PROXY_SSL_HEADER`, `SECURE_SSL_REDIRECT`, cookies de sesión y CSRF seguras y HSTS de 1 día. Si se usa un dominio propio, hay que definir `ALLOWED_HOSTS` en Heroku o la web responderá 400. `SESSION_COOKIE_AGE` sin cambios. Sin tests. |
| SEG-06 | APLICADO (alcance corregido) | 2026-10-03 | Hallazgo corregido: `static/js/ajax.js` NO estaba incluido en ninguna plantilla, por lo que ninguna petición AJAX enviaba token CSRF y la exención era lo único que las hacía funcionar. Ahora `templates/home.html` (base de todas las pantallas) define `<meta name="csrf-token">` y un `$.ajaxSetup` que envía `X-CSRFToken` en toda petición no segura; se quitaron los 17 `@method_decorator(csrf_exempt)`. Riesgo: cualquier petición sin token fallará con 403. Probar una acción de escritura en cada pantalla. Sin tests. |
| SEG-07 | DESCARTADO | 2026-10-03 | Decisión del usuario. Riesgo aceptado: el login no limita intentos y al crear/editar usuarios no se ejecutan los validadores de contraseña (se aceptan contraseñas débiles). |
| SEG-08 | APLICADO | 2026-10-03 | Nueva `escapeHtml()` en `static/js/functions.js`; aplicada a las plantillas JS con texto de usuario (`sale/form.js`, `sale/list.js`, `credit`, `budget`, `user`, `client`, `products`) y `render: $.fn.dataTable.render.text()` en las columnas simples de texto (clientes, productos, marcas, categorías, tipos, métodos, cuentas por pagar, créditos, presupuestos, ventas, usuarios). Prueba manual sugerida: crear un cliente llamado `<b>Prueba</b>` y verificar que se ve como texto. No se tocó el servidor ni las plantillas `{{ ... | safe }}`. Sin tests. |
| SEG-09 | DESCARTADO | 2026-10-03 | Decisión del usuario. Riesgo aceptado: Django 3.1.6 (sin soporte) y demás dependencias sin actualizar; herramientas de desarrollo siguen en `requirements.txt`. Recomendación pendiente: planear una migración a Django con soporte (5.2 LTS) como proyecto aparte y ejecutar `pip-audit`. |
| SEG-10 | DESCARTADO | 2026-10-03 | Decisión del usuario. Riesgos aceptados: el logo se puede subir sin validar tipo/tamaño; con `DEBUG` apagado `/media/` no se sirve (el logo del login puede dejar de verse); los archivos subidos se pierden en cada reinicio/despliegue de Heroku (requiere almacenamiento externo); la URL del logo sigue escrita en las vistas de PDF. |
| SEG-11 | APLICADO | 2026-10-03 | `group.id == 1` / `!= 1` sustituido por `request.user.is_superuser` en borrado de movimientos de caja, eliminación de abonos y gráficas del dashboard. `ValidatePermissionMixin` sin `except:` desnudo: usuario sin grupo = sin permisos explícito; las fallas internas ya no se disfrazan de "Acceso Denegado" (ahora pueden verse como error 500, con traza en el log). `IsSuperuserMixin` devuelve una redirección real. El `delete` del crédito completo (`group != 1`) se dejó intacto a propósito (candado accidental). Sin tests. |
| BP-01 | APLICADO PARCIAL | 2026-10-03 | Aplicada solo la alternativa pequeña: las 8 copias idénticas de `link_callback` (debt, cashMovement, credit, budget, product ×2, sale ×2) delegan en `resolve_pdf_uri()` de `crud/functions.py` (misma lógica). La refactorización a capa de servicios (`services/sales.py`, `inventory.py`) queda pospuesta para otra etapa (no es de estabilización). Prueba manual sugerida: generar una factura, el reporte de ventas y el inventario en PDF. Sin tests. |
| BP-02 | APLICADO | 2026-10-03 | 13 campos de fecha en `models.py` usan `default=date.today` (DateField) o `default=today_str` (CharField con fecha), evaluados en cada guardado. Migración `0329_dynamic_date_defaults.py` creada a mano (solo actualiza el estado de Django, no cambia la base de datos), **pendiente de ejecutar** tras 0327 y 0328. Sin tests. |
| BP-03 | APLICADO PARCIAL | 2026-10-03 | Aplicada solo la Parte 2: cuentas por pagar (`addDebt`, `payment`, `increase` en `debt/views.py`) con `Decimal` y `select_for_update()` en `transaction.atomic()`; la validación "el abono no puede ser mayor que la deuda" se hace dentro de la transacción. Pospuesto: convertir `datehour` (CharField) a `DateTimeField` (requiere migración de datos sobre el historial) y pasar los reportes/gráficas a `Decimal`. Sin tests. |
| BP-04 | APLICADO | 2026-10-03 | `__str__` corregido en `Dolar`, `Client`, `DetSale`, `DetBudget`, `DetCredit` y `CashMovement` (devuelven siempre texto y no usan atributos inexistentes). Sin migración. Sin tests. |
| BP-05 | APLICADO | 2026-10-03 | Bug encontrado y corregido: el reporte de ventas por productos (tipo 2) nunca se generaba (`movements` y `grand_total` solo existían en el tipo 1; el `except: pass` lo ocultaba). Ahora se inicializan. Las 7 vistas de PDF registran el error en el log y muestran "No se pudo generar el PDF..." en lugar de redirigir en silencio. Los auxiliares de reportes que devolvían lista vacía en silencio ahora registran la traza (mismo valor de respaldo). Se eliminaron `print` de depuración (incluida la consulta completa de caja). Los `except: pass` de totales con claves inexistentes (restos de código viejo) se dejaron igual. Sin tests. |
| BP-06 | APLICADO PARCIAL | 2026-10-03 | `.gitignore` ampliado (`__pycache__/`, `*.py[cod]`, `.env`, `env/`, `venv/`, `staticfiles/`; se conservaron `env` y `app/manage.py`; `app/media/` NO se ignora porque el logo está versionado) y los 1.246 `.pyc` salieron del índice de git (`git rm --cached`; los archivos siguen en disco). Sin tocar `manage.py` ni los dos `Procfile`: quedan pendientes de que el usuario confirme cómo se despliega (el `manage.py` de la raíz apunta a `app.config.settings` y no coincide con la estructura; `app/manage.py` está ignorado). Sin tests. |
| BP-07 | POSPUESTO | 2026-10-03 | Decisión del usuario. Hacer un squash de las ~330 migraciones cuando exista un entorno de pruebas con copia de la base de producción. La carpeta `app/mf/login/migration/` (sin "s") es inocua porque `login` no tiene modelos. |
| AUT-01 | DESCARTADO | 2026-10-03 | Decisión del usuario (regla general: sin tests automáticos; las pruebas las hace el usuario manualmente). Riesgo aceptado: ningún cambio en ventas/inventario/permisos está protegido contra regresiones. Casos que convendría automatizar más adelante: venta con stock suficiente/insuficiente y rollback, anulación (una sola vez), cambio de tasa sin afectar el stock, edición de producto con stock cambiado, abonos de crédito/deuda, permisos por acción y acceso anónimo. |
| AUT-02 | DESCARTADO | 2026-10-03 | Decisión del usuario. Riesgo aceptado: sin CI, linter ni verificación automática de migraciones/configuración; los errores se detectan al desplegar o en la prueba manual. |
| AUT-03 | DESCARTADO | 2026-10-03 | Decisión del usuario. Riesgo aceptado y **recomendación fuerte pendiente para el usuario (no es código)**: verificar/programar respaldos de PostgreSQL en Heroku (`heroku pg:backups:schedule DATABASE_URL --at '03:00 America/Caracas' -a <app>`, y probar una restauración), configurar alertas de errores (Sentry o un complemento de logs) y un monitor de disponibilidad. No se agregó el endpoint `/health/`. |
| REN-01 | APLICADO PARCIAL | 2026-10-03 | Precarga de relaciones (`select_related` / `Prefetch`) en los listados de ventas, productos, margen de ganancia, créditos (incluye el detalle de cada crédito) y presupuestos: de miles de consultas a un puñado, mismo resultado. `getByProducts` (reporte de ventas por productos) reescrito en una sola pasada con el mismo resultado y orden; las cantidades ahora conservan decimales reales (antes `toJSON` las redondeaba a entero). No se implementó paginación del lado del servidor ni se tocaron las gráficas del dashboard. Sin migración. Sin tests. |
| REN-02 | APLICADO | 2026-10-03 | `db_index=True` en `Sale.datejoined`, `Sale.status`, `DetCredit.last_credit_date`, `Credit.last_credit_date`, `CashMovement.date_time`, `CashMovement.status` y `Product.status`. Migración `0330_add_indexes.py` creada a mano, **pendiente de ejecutar** (tras 0327, 0328 y 0329; mejor en un horario sin ventas activas). Sin tests. |
| REN-03 | APLICADO | 2026-10-03 | Ambos `Procfile` (raíz y `app/`): `gunicorn config.wsgi --worker-class gthread --threads 4 --max-requests 1000 --max-requests-jitter 100 --log-file -`. Workers con 4 hilos (un PDF lento no bloquea al resto) y reciclaje periódico de workers; `WEB_CONCURRENCY` sigue definiendo el número de workers. Los PDFs se siguen generando dentro de la petición. Sin tests. |
| REN-04 | APLICADO | 2026-10-03 | Nuevo `require_dollar_rate()` en `crud/functions.py`: `addSale`, el movimiento de caja desde ventas y los abonos de crédito rechazan la operación con "La tasa del dólar no está configurada..." si la tasa es 0 o no existe. `get_dollar()` ya no usa `except:` desnudo: solo crea la fila inicial (valor 0) ante `Dolar.DoesNotExist`; otros errores se propagan. No se bloquea el uso de la aplicación. Sin tests. |

---

## 6. Cierre de la Fase 4 y checklist de despliegue

Resultado: 40 hallazgos revisados uno por uno. **30 aplicados** (5 de ellos de forma parcial: VI-10, BP-01, BP-03, BP-06 y REN-01), **9 descartados** (VI-03, VI-06, VI-09, SEG-07, SEG-09, SEG-10, AUT-01, AUT-02, AUT-03) y **1 pospuesto** (BP-07). Nada queda `PENDIENTE`. (En el reporte inicial se mencionaron 38 por error de conteo; son 40.)

### Antes de desplegar
1. **Migraciones**, en este orden, con el despliegue (las pantallas de ventas fallan si el código nuevo corre sin ellas): `0327_alter_detsale_quantity`, `0328_sale_cancellation_fields`, `0329_dynamic_date_defaults`, `0330_add_indexes` (esta última, mejor sin ventas activas). Comando: `python manage.py migrate`. Se crearon a mano; si `makemigrations --check` detecta diferencias, avisar.
2. **Variables de entorno en Heroku** (SEG-04, SEG-05): `SECRET_KEY` nueva (rotar la anterior), `DJANGO_PRODUCTION_ENV=True` o `DJANGO_DEBUG=False`, y `ALLOWED_HOSTS` si se usa un dominio propio. En local: `DJANGO_DEBUG=True`.
3. **Permisos de grupos en `/interno/` → Grupos** (SEG-03): el grupo de vendedores necesita `change_sale` (anular), `add_cashmovement`, `add_client`, `change_credit`, `add_debt`, `change_debt`, `delete_debt`, `delete_budget` según lo que deban hacer; y `add_sale` para vender (SEG-01).
4. **Respaldos** (AUT-03, descartado pero recomendado): verificar/programar respaldos de PostgreSQL y probar una restauración.

### Pruebas manuales sugeridas
- **Ventas:** venta al contado y a crédito (stock descontado, factura consecutiva), anulación con motivo (stock devuelto, una sola vez), venta con stock insuficiente, sin tasa del dólar.
- **Inventario:** cambiar la tasa del dólar con ventas en curso (stock intacto), editar un producto solo cambiando precio, entrada de mercancía, intentar stock negativo.
- **Crédito y cuentas por pagar:** abono, eliminar abono (una sola vez), "marcar todo como pagado".
- **Seguridad:** `/panel/ventas/registrar/` sin sesión (debe ir al login); usuario de ventas sin menú "Usuarios"; **una acción de escritura en cada pantalla** (por CSRF, SEG-06); crear un cliente llamado `<b>Prueba</b>` (se ve como texto).
- **PDFs y reportes:** factura, reporte de ventas, reporte por productos (antes no se generaba), inventario, créditos, cuentas por pagar.

### Pendiente fuera de esta etapa
Migración a una versión de Django con soporte, almacenamiento externo de archivos subidos, idempotencia de ventas, historial de movimientos de stock, tests automáticos, CI, monitoreo, paginación del lado del servidor, `datehour` como `DateTimeField`, squash de migraciones y orden de `manage.py`/`Procfile`.

