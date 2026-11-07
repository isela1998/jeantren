from django.core.files.storage import FileSystemStorage
from crum import get_current_user, get_current_request
from mf.user.models import User
from django.db import models
from datetime import datetime
from django.utils import timezone 
from datetime import date
from django.forms import model_to_dict
from config.settings import MEDIA_URL, STATIC_URL
from mf.models import BaseModel
from django.utils.dateparse import parse_datetime
import pytz

def today_str():
    return date.today().strftime('%Y-%m-%d')

IDENTITY_CHOICES = [
    ('V', 'V'),
    ('J', 'J'),
    ('E', 'E'),
    ('G', 'G'),
    ('FP', 'FP'),
]

SYMBOL_CHOICES = [
    ('Bs', 'Bs'),
    ('$', '$'),
]

STATUS_CHOICES = [
    ('ACTIVO', 'ACTIVO'),
    ('INACTIVO', 'INACTIVO'),
]

TIPO_CHOICES = [
    ('INGRESO', 'INGRESO (Entrada)'),
    ('EGRESO', 'EGRESO (Salida)'),
]

class Permisology(models.Model):
    name = models.CharField(max_length=255, verbose_name='Permiso')
    description = models.CharField(max_length=255, verbose_name='Descripción')
    day = models.DateField(max_length=50, default=date.today, verbose_name='Fecha de pago')
    color = models.CharField(max_length=250, default='#007bff', verbose_name='Color')

    def __str__(self):
        return self.name

    def toJSON(self):
        item = model_to_dict(self)
        return item

    class Meta:
        verbose_name = 'Permisos y Eventos'
        verbose_name_plural = 'Permisos y Eventos'
        ordering = ['id']

class CompanyInfo(models.Model):
    name = models.CharField(max_length=225, verbose_name="Razón Social")
    comercialName = models.CharField(max_length=225, verbose_name="Nombre Comercial")
    nit = models.CharField(max_length=225, verbose_name="NIT")
    address = models.CharField(max_length=225, verbose_name="Dirección Fiscal")
    city = models.CharField(max_length=225, verbose_name="Ciudad")
    phone = models.CharField(max_length=255, verbose_name="Telefono(s)")
    email = models.CharField(max_length=255, verbose_name="Correo")
    services = models.TextField(verbose_name="Servicios")
    logo = models.ImageField(upload_to='img/logo', null=True, blank=True)
    logoInvoice = models.ImageField(upload_to='img/logo', null=True, blank=True)
    wholesale_discount_percentage = models.DecimalField(default=15.00, max_digits=5, decimal_places=2, verbose_name="Porcentaje de descuento para la lista de precios al mayor")
    wholesale_notes = models.TextField(verbose_name="Notas para la lista de precios al mayor", null=True, blank=True)

    def __str__(self):
        return '{}.{}'.format(self.name, self.nit)
    
    def toJSON(self):
        item = model_to_dict(self)
        # Si el archivo subido ya no existe (disco efímero de Heroku) se usa el logo por defecto
        # para no provocar un 404 en cada página (el logo se usa como ícono de la pestaña).
        logo = str(self.logo or '')
        try:
            if not logo or not self.logo.storage.exists(logo):
                logo = 'img/logo/logo.png'
        except Exception:
            logo = 'img/logo/logo.png'
        item['logo'] = logo
        item['logoInvoice'] = str(self.logoInvoice)
        item['wholesale_discount_percentage'] = format(self.wholesale_discount_percentage, '.2f')
        return item
    
    class Meta:
        verbose_name = "Información de la Empresa"
        ordering = ['id']

class Eventos(models.Model):
    name = models.CharField(max_length=255, verbose_name='Evento')
    description = models.CharField(max_length=255, verbose_name='Descripción')
    day = models.DateField(max_length=50, default=date.today, verbose_name='Fecha')
    color = models.CharField(max_length=250, default='#007bff', verbose_name='Color')

    def __str__(self):
        return self.name

    def toJSON(self):
        item = model_to_dict(self)
        return item

    class Meta:
        verbose_name = 'Eventos'
        verbose_name_plural = 'Eventos'
        ordering = ['id']

# NEW MODELS
class Dolar(models.Model):
    dolar = models.DecimalField(default=0.00, max_digits=30, decimal_places=2)

    def __str__(self):
        return str(self.dolar)
    
    def toJSON(self):
        item = model_to_dict(self)
        item['dolar'] = format(self.dolar, '.2f')
        return item

class Category(models.Model):
    name = models.CharField(max_length=150, verbose_name='Categoría', unique=True)
    is_workshop_service = models.BooleanField(default=False, verbose_name='Es servicio de taller')

    def __str__(self):
        return self.name

    def toJSON(self):
        item = model_to_dict(self)
        return item

    class Meta:
        verbose_name = 'Categoría'
        verbose_name_plural = 'Categorías'
        ordering = ['id']

class Brand(models.Model):
    name = models.CharField(max_length=150, verbose_name='Marca', unique=True)

    def __str__(self):
        return self.name

    def toJSON(self):
        item = model_to_dict(self)
        return item

    class Meta:
        verbose_name = 'Marca'
        verbose_name_plural = 'Marcas'
        ordering = ['id']

class Type_product(models.Model):
    name = models.CharField(max_length=150, verbose_name='Tipo', unique=True)

    def __str__(self):
        return self.name

    def toJSON(self):
        item = model_to_dict(self)
        return item

    class Meta:
        verbose_name = 'Tipo'
        verbose_name_plural = 'Tipos'
        ordering = ['id']

class Product(models.Model):
    code = models.CharField(max_length=150, verbose_name='Código', unique=True)
    category = models.ForeignKey(Category, on_delete=models.PROTECT, verbose_name="Categoría")
    type_product = models.ForeignKey(Type_product, on_delete=models.PROTECT, verbose_name="Tipo")
    product = models.CharField(max_length=150, verbose_name='Producto')
    brand = models.CharField(max_length=150, verbose_name='Marca')
    description = models.TextField(max_length=9999, verbose_name='Descripción', null=True, blank=True)
    price = models.DecimalField(default=0.00, max_digits=30, decimal_places=2, verbose_name="Precio sin IVA")
    cost = models.DecimalField(default=0.00, max_digits=30, decimal_places=2, verbose_name="Precio costo")
    price_dl = models.DecimalField(default=0.00, max_digits=30, decimal_places=2, verbose_name="Precio venta")
    price_dl_wholesale = models.DecimalField(default=0.00, max_digits=30, decimal_places=2, verbose_name="Precio mayor")
    is_wholesale_enabled = models.BooleanField(default=True, verbose_name="Disponible para venta al mayor")
    price_bs = models.DecimalField(default=0.00, max_digits=30, decimal_places=2, verbose_name="Precio bolivares")
    gain = models.DecimalField(default=0.00, max_digits=30, decimal_places=2, verbose_name="Ganancia")
    quantity = models.DecimalField(default=0, max_digits=30, decimal_places=3, verbose_name="Cantidad")
    warranty_days = models.PositiveIntegerField(default=0, verbose_name="Garantía (días)")
    status = models.IntegerField(default=1, db_index=True)

    def __str__(self):
        return '{}.{}.{}'.format(self.brand, self.product, self.type_product.name)
    
    def toJSON(self):
        item = model_to_dict(self)
        item['category'] = self.category.toJSON()
        item['type_product'] = self.type_product.toJSON()
        # item['quantity'] = format(self.quantity, '.3f')
        item['quantity'] = float(self.quantity) if self.quantity % 1 != 0 else int(self.quantity)
        item['cost'] = format(self.cost, '.2f')
        item['price'] = format(self.price, '.2f')
        item['price_dl'] = format(self.price_dl, '.2f')
        item['price_dl_wholesale'] = format(self.price_dl_wholesale, '.2f')
        item['price_bs'] = format(self.price_bs, '.2f')
        item['gain'] = format(self.gain, '.2f')
        return item
    
    class Meta:
        verbose_name = 'Producto (Ventas)'
        verbose_name_plural = 'Productos (Ventas)'
        ordering = ['id']

class Client(models.Model):
    names = models.CharField(max_length=150, verbose_name='Cliente')
    identity = models.CharField(max_length=3, choices=IDENTITY_CHOICES, default='V', verbose_name="Identificación")
    ci = models.CharField(max_length=50, unique=True, verbose_name='CI/RIF')
    address = models.CharField(max_length=180, verbose_name='Dirección')
    contact = models.CharField(max_length=50, verbose_name='Teléfono')

    def __str__(self):
        return '{} {}-{}'.format(self.names, self.identity, self.ci)

    def toJSON(self):
        item = model_to_dict(self)
        return item

    class Meta:
        verbose_name = 'Cliente'
        verbose_name_plural = 'Clientes'
        ordering = ['id']
    
class Position(models.Model):
    name = models.CharField(max_length=150, verbose_name='Cargo', unique=True)
    works_in_workshop = models.BooleanField(default=False, verbose_name='Atiende servicios de taller')

    def __str__(self):
        return self.name

    def toJSON(self):
        item = model_to_dict(self)
        return item

    class Meta:
        verbose_name = 'Cargo'
        verbose_name_plural = 'Cargos'
        ordering = ['id']

class Employee(models.Model):
    names = models.CharField(max_length=150, verbose_name='Nombres y apellidos')
    ci = models.CharField(max_length=50, unique=True, verbose_name='Cédula')
    phone = models.CharField(max_length=50, blank=True, verbose_name='Teléfono')
    position = models.ForeignKey(Position, on_delete=models.PROTECT, verbose_name='Cargo')
    pay_percentage = models.DecimalField(default=0.00, max_digits=5, decimal_places=2, verbose_name='% de pago')
    is_active = models.BooleanField(default=True, verbose_name='Activo')

    def __str__(self):
        return '{} ({})'.format(self.names, self.position.name)

    def toJSON(self):
        item = model_to_dict(self)
        item['position'] = self.position.toJSON()
        item['pay_percentage'] = format(self.pay_percentage, '.2f')
        return item

    class Meta:
        verbose_name = 'Empleado'
        verbose_name_plural = 'Empleados'
        ordering = ['id']

class Vehicle(models.Model):
    plate = models.CharField(max_length=20, unique=True, verbose_name='Placa')
    brand = models.CharField(max_length=100, verbose_name='Marca')
    model = models.CharField(max_length=100, verbose_name='Modelo')
    features = models.TextField(blank=True, verbose_name='Características')
    # Un mismo vehículo puede estar asociado a varios clientes (lo trae uno u otro).
    clients = models.ManyToManyField(Client, related_name='vehicles', blank=True)

    def __str__(self):
        return '{} - {} {}'.format(self.plate, self.brand, self.model)

    def toJSON(self):
        item = model_to_dict(self, exclude=['clients'])
        return item

    class Meta:
        verbose_name = 'Vehículo'
        verbose_name_plural = 'Vehículos'
        ordering = ['id']

class Method_pay(models.Model):
    name = models.CharField(max_length=150, verbose_name='Método de Pago', unique=True)
    type_symbol = models.CharField(max_length=3, choices=SYMBOL_CHOICES, default='$', verbose_name="Moneda")
    es_cashea = models.BooleanField(default=False, verbose_name='Es Cashea')
    cashea_surcharge_percent = models.DecimalField(default=6, max_digits=5, decimal_places=2, verbose_name='Recargo Cashea (%)')

    def __str__(self):
        return self.name

    def toJSON(self):
        item = model_to_dict(self)
        return item

    class Meta:
        verbose_name = 'Método de Pago'
        verbose_name_plural = 'Métodos de pago'
        ordering = ['id']
        constraints = [
            # Como máximo UN método marcado como Cashea a la vez: toda la
            # integración (venta, reportes) asume que existe uno solo.
            models.UniqueConstraint(fields=['es_cashea'], condition=models.Q(es_cashea=True),
                                     name='unique_metodo_cashea'),
        ]

class Sale(models.Model):
    user = models.CharField(max_length=255, default='NA', verbose_name="Vendedor")
    client = models.ForeignKey(Client, on_delete=models.PROTECT)
    datejoined = models.DateField(db_index=True, max_length=10, default=date.today, verbose_name="Fecha")
    datehour = models.CharField(default=today_str, max_length=30, verbose_name="Fecha")
    invoice_number = models.CharField(max_length=255, default='00000000', verbose_name="Nº Factura")
    control_number = models.CharField(max_length=255, default='00000000', verbose_name="Nº de Control")
    subtotal = models.DecimalField(default=0.00, max_digits=30, decimal_places=2, verbose_name="Subtotal $")
    discount = models.DecimalField(default=0.00, max_digits=30, decimal_places=2, verbose_name="Descuento $")
    iva = models.DecimalField(default=0.00, max_digits=30, decimal_places=2, verbose_name="IVA 16%")
    total = models.DecimalField(default=0.00, max_digits=30, decimal_places=2, verbose_name="Total $")
    totalBs = models.DecimalField(default=0.00, max_digits=30, decimal_places=2, verbose_name="Total Bs")
    type_sale = models.CharField(max_length=25, verbose_name='Método')
    method_pay = models.ForeignKey(Method_pay, on_delete=models.PROTECT, blank=True, null=True, related_name='method_pays', verbose_name="Método de pago (1)")
    method_pay1 = models.ForeignKey(Method_pay, on_delete=models.PROTECT, blank=True, null=True, related_name='method_pays1', verbose_name="Método de pago (2)")
    method_pay2 = models.ForeignKey(Method_pay, on_delete=models.PROTECT, blank=True, null=True, related_name='method_pays2', verbose_name="Método de pago (3)")
    received = models.DecimalField(default=0, max_digits=100, decimal_places=2, verbose_name='Entrada (1)')
    received1 = models.DecimalField(default=0, max_digits=100, decimal_places=2, verbose_name='Entrada (2)')
    received2 = models.DecimalField(default=0, max_digits=100, decimal_places=2, verbose_name='Entrada (3)')
    description = models.CharField(max_length=255, verbose_name='Notas')
    rate = models.DecimalField(default=0.00, max_digits=30, decimal_places=2)
    status = models.IntegerField(default=0, db_index=True)
    cancelled_by = models.CharField(max_length=255, null=True, blank=True, verbose_name='Anulada por')
    cancelled_at = models.DateTimeField(null=True, blank=True, verbose_name='Fecha de anulación')
    cancel_reason = models.CharField(max_length=255, null=True, blank=True, verbose_name='Motivo de anulación')
    includes_workshop = models.BooleanField(default=False, verbose_name='Incluye servicio de taller')
    vehicle = models.ForeignKey(Vehicle, on_delete=models.PROTECT, null=True, blank=True, related_name='sales', verbose_name='Vehículo')
    budget = models.ForeignKey('Budget', on_delete=models.SET_NULL, null=True, blank=True, related_name='sales', verbose_name='Presupuesto de origen')
    cashea_percent = models.DecimalField(null=True, blank=True, max_digits=5, decimal_places=2, verbose_name='Recargo Cashea aplicado a los precios (%)')

    def __str__(self):
        return '{}.{}'.format(self.client.names, self.client.ci)

    def toJSON(self):
        item = model_to_dict(self)
        item['client'] = self.client.toJSON()
        item['subtotal'] = format(self.subtotal, '.2f')
        item['discount'] = format(self.discount, '.2f')
        item['iva'] = format(self.iva, '.2f')
        item['total'] = format(self.total, '.2f')
        item['totalBs'] = format(self.totalBs, '.2f')
        item['method_pay'] = self.method_pay.toJSON()
        item['method_pay1'] = self.method_pay1.toJSON()
        item['method_pay2'] = self.method_pay2.toJSON()
        item['received'] = format(self.received, '.2f')
        item['received1'] = format(self.received1, '.2f')
        item['received2'] = format(self.received2, '.2f')
        item['rate'] = format(self.rate, '.2f')
        item['det'] = [i.toJSON() for i in self.detsale_set.all()]
        item['cancelled_at'] = timezone.localtime(self.cancelled_at).strftime('%d/%m/%Y %I:%M %p') if self.cancelled_at else ''
        item['vehicle'] = self.vehicle.toJSON() if self.vehicle_id else None
        item['budget_number'] = self.budget.budget_number if self.budget_id else None
        item['cashea_percent'] = format(self.cashea_percent, '.2f') if self.cashea_percent is not None else None
        item['mechanics'] = [
            {'names': m.employee.names, 'pay_percentage': format(m.pay_percentage, '.2f')}
            for m in self.sale_mechanics.all()
        ]
        return item
    
    class Meta:
        verbose_name = 'Venta'
        verbose_name_plural = 'Ventas'
        ordering = ['id']

class DetSale(models.Model):
    sale = models.ForeignKey(Sale, on_delete=models.CASCADE)
    prod = models.ForeignKey(Product, on_delete=models.PROTECT)
    price = models.DecimalField(default=0.00, max_digits=30, decimal_places=2, verbose_name='Precio Producto $')
    quantity = models.DecimalField(default=0.00, max_digits=30, decimal_places=3, verbose_name='Cantidad')
    total = models.DecimalField(default=0.00, max_digits=30, decimal_places=2, verbose_name='Total')
    rate = models.DecimalField(default=0.00, max_digits=30, decimal_places=2, verbose_name='Tasa $')
    list_price = models.DecimalField(null=True, blank=True, max_digits=30, decimal_places=2, verbose_name='Precio de lista $ (al momento de la venta)')
    is_service = models.BooleanField(default=False, verbose_name='Servicio de taller (al momento de la venta)')

    def __str__(self):
        return str(self.prod)
    
    def toJSON(self):
        item = model_to_dict(self, exclude=['sale'])
        item['prod'] = self.prod.toJSON()
        item['price'] = format(self.price, '.2f')
        item['list_price'] = format(self.list_price, '.2f') if self.list_price is not None else None
        item['quantity'] = format(self.quantity, '.0f') if self.quantity % 1 == 0 else format(self.quantity.normalize(), 'f')
        item['total'] = format(self.total, '.2f')
        item['rate'] = format(self.rate, '.2f')
        return item

    class Meta:
        verbose_name = 'Detalle de Venta'
        verbose_name_plural = 'Detalle de Ventas'
        ordering = ['id']

class SaleMechanic(models.Model):
    """
    Mecánico que atendió el servicio de taller de una venta. pay_percentage es una
    COPIA del porcentaje del empleado al momento de la venta: si luego se cambia el
    porcentaje del empleado, las ventas pasadas no se alteran.
    """
    sale = models.ForeignKey(Sale, on_delete=models.CASCADE, related_name='sale_mechanics')
    employee = models.ForeignKey(Employee, on_delete=models.PROTECT, related_name='sale_mechanics', verbose_name='Mecánico')
    pay_percentage = models.DecimalField(default=0.00, max_digits=5, decimal_places=2, verbose_name='% de pago (al momento de la venta)')

    def __str__(self):
        return '{} - Venta #{}'.format(self.employee.names, self.sale_id)

    class Meta:
        verbose_name = 'Mecánico de la venta'
        verbose_name_plural = 'Mecánicos de la venta'
        ordering = ['id']
        constraints = [
            models.UniqueConstraint(fields=['sale', 'employee'], name='unique_mecanico_por_venta'),
        ]

class Credit(models.Model):
    client = models.ForeignKey(Client, on_delete=models.PROTECT)
    last_credit_date = models.DateField(db_index=True, max_length=10, default=date.today, verbose_name="Fecha")
    datehour = models.CharField(default=today_str, max_length=30, verbose_name="Fecha")
    totalDebt = models.DecimalField(default=0.00, max_digits=30, decimal_places=2)

    def __str__(self):
        return self.client.names

    def toJSON(self):
        item = model_to_dict(self)
        item['client'] = self.client.toJSON()
        item['totalDebt'] = format(self.totalDebt, '.2f')
        item['det'] = [i.toJSON() for i in self.detcredit_set.all()]
        return item

    class Meta:
        verbose_name = 'Venta a Crédito'
        verbose_name_plural = 'Ventas a Crédito'
        ordering = ['id']

class DetCredit(models.Model):
    credit = models.ForeignKey(Credit, on_delete=models.CASCADE)
    sale = models.ForeignKey(Sale, on_delete=models.PROTECT, null=True, blank=True)
    last_credit_date = models.DateField(db_index=True, max_length=10, default=date.today, verbose_name="Fecha")
    datehour = models.CharField(default=today_str, max_length=30, verbose_name="Fecha y Hora")
    operation = models.CharField(max_length=2, default="+", verbose_name='Operación')
    method_pay = models.ForeignKey(Method_pay, on_delete=models.PROTECT, verbose_name="Método de pago")
    quantity = models.DecimalField(default=0.00, max_digits=30, decimal_places=2, verbose_name='Cantidad')
    quantitybs = models.DecimalField(default=0.00, max_digits=30, decimal_places=2, verbose_name='CantidadBs')
    description = models.CharField(max_length=255, verbose_name='Descripción')
    status = models.IntegerField(default=1)

    def __str__(self):
        return 'Crédito {}'.format(self.credit_id)
    
    def toJSON(self):
        item = model_to_dict(self, exclude=['credit'])
        if self.sale:
            item['sale'] = self.sale.toJSON()
        if self.method_pay:
            item['method_pay'] = self.method_pay.toJSON()
        item['quantity'] = format(self.quantity, '.2f')
        return item

    class Meta:
        verbose_name = 'Detalle del Crédito'
        verbose_name_plural = 'Detalle de Créditos'
        ordering = ['id']

class ConciliacionCashea(models.Model):
    """
    Un registro por cada lote que Cashea libera (cada 14-15 días). Agrupa
    varias CuentaPorCobrarCashea, que quedan enlazadas a ESTE registro y
    pasan de 'pendiente' a 'conciliado'.

    monto_recibido se ingresa en la moneda que Cashea depositó (moneda);
    monto_recibido_usd/monto_recibido_bs son SIEMPRE ambos, calculados al
    guardar con la tasa (propia o la general, ver get_rate()) — igual que
    DetCredit.quantity/quantitybs, para que los reportes no necesiten lógica
    aparte según la moneda de cada conciliación.
    """
    ESTATUS_CHOICES = [
        ('procesada', 'Procesada'),
        ('anulada', 'Anulada'),
    ]

    fecha_conciliacion = models.DateField(default=date.today, verbose_name='Fecha de conciliación')
    fecha_deposito = models.DateField(verbose_name='Fecha de depósito')
    monto_total_seleccionado = models.DecimalField(default=0.00, max_digits=30, decimal_places=2,
                                                     verbose_name='Total seleccionado $')
    moneda = models.CharField(max_length=3, choices=SYMBOL_CHOICES, default='$', verbose_name='Moneda recibida')
    tasa_cambio = models.DecimalField(default=0.00, max_digits=30, decimal_places=2, verbose_name='Tasa $ usada')
    monto_recibido = models.DecimalField(default=0.00, max_digits=30, decimal_places=2,
                                          verbose_name='Monto recibido (moneda)')
    monto_recibido_usd = models.DecimalField(default=0.00, max_digits=30, decimal_places=2,
                                              verbose_name='Monto recibido $')
    monto_recibido_bs = models.DecimalField(default=0.00, max_digits=30, decimal_places=2,
                                             verbose_name='Monto recibido Bs')
    comision = models.DecimalField(default=0.00, max_digits=30, decimal_places=2, verbose_name='Comisión $')
    porcentaje_comision = models.DecimalField(default=0.00, max_digits=10, decimal_places=2,
                                               verbose_name='% Comisión')
    # Método por el que Cashea depositó la liquidación (ej. una transferencia
    # a la cuenta bancaria de la empresa, ya registrada como Method_pay).
    metodo_pago = models.ForeignKey(Method_pay, on_delete=models.PROTECT, verbose_name='Método de pago (liquidación)')
    referencia = models.CharField(max_length=255, blank=True, verbose_name='Referencia del depósito')
    observaciones = models.CharField(max_length=500, blank=True, verbose_name='Observaciones')
    usuario = models.ForeignKey(User, on_delete=models.PROTECT, verbose_name='Conciliado por')
    estatus = models.CharField(max_length=10, choices=ESTATUS_CHOICES, default='procesada')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f'Conciliación Cashea #{self.pk} ({self.fecha_deposito})'

    def toJSON(self):
        item = model_to_dict(self, exclude=['usuario'])
        item['metodo_pago'] = self.metodo_pago.toJSON()
        item['usuario'] = self.usuario.username
        item['monto_total_seleccionado'] = format(self.monto_total_seleccionado, '.2f')
        item['monto_recibido'] = format(self.monto_recibido, '.2f')
        item['monto_recibido_usd'] = format(self.monto_recibido_usd, '.2f')
        item['monto_recibido_bs'] = format(self.monto_recibido_bs, '.2f')
        item['comision'] = format(self.comision, '.2f')
        item['porcentaje_comision'] = format(self.porcentaje_comision, '.2f')
        item['tasa_cambio'] = format(self.tasa_cambio, '.2f')
        item['cantidad_cuentas'] = self.cuentas.count()
        return item

    class Meta:
        verbose_name = 'Conciliación Cashea'
        verbose_name_plural = 'Conciliaciones Cashea'
        ordering = ['-id']
        permissions = [('anular_conciliacion_cashea', 'Puede anular conciliaciones Cashea')]

class CuentaPorCobrarCashea(models.Model):
    """
    Una por cada venta que tuvo un pago Cashea (OneToOne: como máximo un pago
    Cashea por venta, ver _add_sale). monto_financiado siempre en $ (si el
    slot de pago usado era en Bs, se convierte con la tasa de la venta al
    crearla), para que sume directo contra 'Ventas a crédito' en el reporte.
    """
    ESTATUS_CHOICES = [
        ('pendiente', 'Pendiente'),
        ('conciliado', 'Conciliado'),
        ('anulado', 'Anulado'),
    ]

    venta = models.OneToOneField(Sale, on_delete=models.PROTECT, verbose_name='Venta')
    id_transaccion_cashea = models.CharField(max_length=100, unique=True, verbose_name='ID de transacción Cashea')
    monto_financiado = models.DecimalField(default=0.00, max_digits=30, decimal_places=2,
                                            verbose_name='Monto financiado $')
    fecha_venta = models.DateField(verbose_name='Fecha de venta')
    estatus = models.CharField(max_length=12, choices=ESTATUS_CHOICES, default='pendiente')
    conciliacion = models.ForeignKey(ConciliacionCashea, on_delete=models.PROTECT, null=True, blank=True,
                                      related_name='cuentas', verbose_name='Conciliación')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f'Cashea {self.id_transaccion_cashea} - Venta #{self.venta_id}'

    def toJSON(self):
        # model_to_dict ya deja 'conciliacion' como su pk (o None); no hace
        # falta duplicarlo.
        item = model_to_dict(self, exclude=['venta'])
        item['venta'] = self.venta.toJSON()
        item['monto_financiado'] = format(self.monto_financiado, '.2f')
        return item

    class Meta:
        verbose_name = 'Cuenta por Cobrar Cashea'
        verbose_name_plural = 'Cuentas por Cobrar Cashea'
        ordering = ['-id']

class Budget(models.Model):
    user = models.CharField(max_length=255, default='NA', verbose_name="Vendedor")
    budget_number = models.CharField(max_length=255, default='00000000', verbose_name="Presupuesto Nº")
    client = models.ForeignKey(Client, on_delete=models.PROTECT)
    datejoined = models.DateField(max_length=10, default=date.today, verbose_name="Fecha")
    subtotal = models.DecimalField(default=0.00, max_digits=30, decimal_places=2, verbose_name="Subtotal $")
    discount = models.DecimalField(default=0.00, max_digits=30, decimal_places=2, verbose_name="Descuento $")
    iva = models.DecimalField(default=0.00, max_digits=30, decimal_places=2, verbose_name="IVA 16%")
    total = models.DecimalField(default=0.00, max_digits=30, decimal_places=2, verbose_name="Total $")
    type_sale = models.CharField(max_length=25, verbose_name='Presupuesto')
    description = models.CharField(max_length=250, verbose_name='Nota')
    rate = models.DecimalField(default=0.00, max_digits=30, decimal_places=2)
    cashea_percent = models.DecimalField(null=True, blank=True, max_digits=5, decimal_places=2, verbose_name='Recargo Cashea incluido en los precios (%)')

    def __str__(self):
        return self.budget_number

    def active_sale(self):
        """Factura vigente (no anulada) generada desde este presupuesto, si existe."""
        return self.sales.exclude(status=2).first()

    def toJSON(self):
        item = model_to_dict(self)
        item['client'] = self.client.toJSON()
        item['subtotal'] = format(self.subtotal, '.2f')
        item['discount'] = format(self.discount, '.2f')
        item['iva'] = format(self.iva, '.2f')
        item['total'] = format(self.total, '.2f')
        item['rate'] = format(self.rate, '.2f')
        item['det'] = [i.toJSON() for i in self.detbudget_set.all()]
        return item
    
    class Meta:
        verbose_name = 'Presupuesto'
        verbose_name_plural = 'Presupuestos'
        ordering = ['id']

class DetBudget(models.Model):
    budget = models.ForeignKey(Budget, on_delete=models.CASCADE)
    prod = models.ForeignKey(Product, on_delete=models.PROTECT)
    price = models.DecimalField(default=0.00, max_digits=30, decimal_places=2, verbose_name='Precio Producto $')
    quantity = models.DecimalField(default=0.00, max_digits=30, decimal_places=2, verbose_name='Cantidad')
    total = models.DecimalField(default=0.00, max_digits=30, decimal_places=2, verbose_name='Total')
    rate = models.DecimalField(default=0.00, max_digits=30, decimal_places=22, verbose_name='Tasa $ Calculada')

    def __str__(self):
        return str(self.prod)
    
    def toJSON(self):
        item = model_to_dict(self, exclude=['budget'])
        item['prod'] = self.prod.toJSON()
        item['price'] = format(self.price, '.2f')
        item['quantity'] = format(self.quantity, '.0f')
        item['total'] = format(self.total, '.2f')
        item['rate'] = format(self.rate, '.2f')
        return item

    class Meta:
        verbose_name = 'Detalle de Presupuesto'
        verbose_name_plural = 'Detalle de Presupuestos'
        ordering = ['id']

class Debt(models.Model):
    name = models.CharField(max_length=255, verbose_name="Nombre/Razón Social")
    description = models.CharField(max_length=255, verbose_name='Descripción')
    last_credit_date = models.DateField(max_length=10, default=date.today, verbose_name="Fecha")
    datehour = models.CharField(default=today_str, max_length=30, verbose_name="Fecha")
    totalDebt = models.DecimalField(default=0.00, max_digits=30, decimal_places=2, verbose_name="Total $")

    def __str__(self):
        return self.name

    def toJSON(self):
        item = model_to_dict(self)
        item['totalDebt'] = format(self.totalDebt, '.2f')
        item['det'] = [i.toJSON() for i in self.detdebt_set.all()]
        return item

    class Meta:
        verbose_name = 'Cuenta por pagar'
        verbose_name_plural = 'Cuentas por pagar'
        ordering = ['id']

class DetDebt(models.Model):
    debt = models.ForeignKey(Debt, on_delete=models.CASCADE)
    last_debt_date = models.DateField(max_length=10, default=date.today, verbose_name="Fecha")
    datehour = models.CharField(default=today_str, max_length=30, verbose_name="Fecha y Hora")
    operation = models.CharField(max_length=2, default="+", verbose_name='Operación')
    quantity = models.DecimalField(default=0.00, max_digits=30, decimal_places=2, verbose_name='Cantidad')
    description = models.CharField(max_length=255, verbose_name='Descripción')

    def __str__(self):
        return self.debt.name
    
    def toJSON(self):
        item = model_to_dict(self, exclude=['debt'])
        item['quantity'] = format(self.quantity, '.2f')
        return item

    class Meta:
        verbose_name = 'Detalle de cuenta por pagar'
        verbose_name_plural = 'Detalle de cuentas por pagar'
        ordering = ['id']

class CashMovement(models.Model):
    user = models.ForeignKey(User, on_delete=models.PROTECT, verbose_name="Registrado por")
    date_time = models.DateTimeField(auto_now_add=True, db_index=True)
    tipo = models.CharField(max_length=10, choices=TIPO_CHOICES)
    method_pay = models.ForeignKey(Method_pay, on_delete=models.PROTECT, verbose_name="Método de pago")
    amount_bs = models.DecimalField(default=0.00, max_digits=30, decimal_places=2, verbose_name="Cantidad")
    amount_dl = models.DecimalField(default=0.00, max_digits=30, decimal_places=2, verbose_name="Cantidad dólares")
    description = models.CharField(max_length=255, verbose_name='Descripción')
    status = models.IntegerField(default=1, db_index=True)
    
    def __str__(self):
        return str(self.date_time)
    
    def toJSON(self):
        item = model_to_dict(self)
        item['amount_bs'] = format(self.amount_bs, '.2f')
        item['amount_dl'] = format(self.amount_dl, '.2f')
        item['method_pay'] = self.method_pay.toJSON()
        return item

    class Meta:
        verbose_name = 'Movimiento de Caja'
        verbose_name_plural = 'Movimientos de Caja'
        ordering = ['id']