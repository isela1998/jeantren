# Plan de nuevas funcionalidades (por fases)

Cada fase se desarrolla en una rama nueva desde `master`, se prueba en local y, si todo está bien, se fusiona antes de empezar la siguiente. Sin tests automáticos (decisión del usuario). Las migraciones se escriben a mano.

## Decisiones del usuario
- **Cashea:** portar lo de `betsabeauty_v2` adaptado a Jeantren (sin sedes). La venta con Cashea no se puede anular directamente (igual que allá). Tres permisos: `view_cuentaporcobrarcashea`, `add_conciliacioncashea`, `anular_conciliacion_cashea`.
- **Servicio de taller:** solo una marca (verdadero/falso); no hay texto libre ni mano de obra, el servicio lo indica el producto (categoría "Servicio del Taller").
- **Mecánicos en la venta:** se guarda el porcentaje vigente del empleado en esa venta (copia), para no afectar ventas pasadas si cambia después.
- **Cargos y empleados:** las tablas quedan vacías; el usuario carga los datos. Solo superusuarios. Un cargo tiene la casilla "atiende servicios de taller" (de ahí salen los mecánicos).
- **Vehículos:** placa única en todo el sistema; un mismo vehículo se puede asociar a varios clientes (buscar por placa y asociar). Cliente sin vehículo es válido.
- **Garantía:** días en el producto (0 = sin garantía). Se muestra abreviada "(Gar. 30d)" al buscar productos (Productos, Ventas, Presupuestos) y en la factura/presupuesto PDF solo si es mayor que 0.
- **Presupuesto → factura:** usa los precios actuales; el presupuesto queda libre para reutilizarse.
- **Búsqueda de productos en ventas:** por palabras, en cualquier orden, sobre código, producto, marca, categoría y tipo; hasta 20 resultados. Insensible a acentos: pospuesto.
- **Formulario "Incrementar cantidad":** solo debe mostrar la cantidad.

## Fases
1. **Catálogos:** Cargos, Empleados, Vehículos de clientes, garantía en productos, corrección del formulario de incrementar y buscador por palabras. — *fusionada*
2. **Cashea** (+ campo de garantía junto al producto en el formulario). — *fusionada*
3. **Servicio de taller en ventas** (casilla, vehículo obligatorio, mecánicos con porcentaje). — *fusionada*
4. **Presupuesto → factura** (botón "Facturar / Editar": carga el presupuesto tal como se dio, avisa si cambió un precio y permite actualizarlo; productos eliminados deshabilitados; queda facturado y bloqueado hasta anular la factura). — *fusionada*
5. **Reportes** (ventas por período con filtro de taller y pago a mecánicos; categoría "Es servicio de taller" y marca de servicio por línea de factura). — *fusionada*
6. **Mejoras finales** (PDF de factura/presupuesto compactos; indicador y filtro de taller y reportes en el listado de ventas; campana de créditos por cobrar; inventario conserva la página; presupuestos con filtro de fechas y "Mostrar todo"). — *en pruebas*
7. **Servicios sin inventario** (los productos de categorías de servicio no usan stock: se facturan sin límite, su cantidad es siempre 0 y no entran en ganancias, inventario ni stock bajo). — *en pruebas*
