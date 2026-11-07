from django.http import JsonResponse, HttpResponse, HttpResponseRedirect, HttpRequest
from django.views.generic import ListView, CreateView, UpdateView, DeleteView, View
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from django.urls import reverse_lazy
from django.shortcuts import redirect
from django.db import connections, transaction
from datetime import date, datetime, timedelta
import json
from django.utils import timezone
from decimal import Decimal

from mf.crud.mixins import IsSuperuserMixin, ValidatePermissionMixin
from django.contrib.auth.mixins import LoginRequiredMixin

from mf.crud.models import Category, Product, Sale, Credit, DetCredit, Budget, DetSale, DetBudget, Client, Method_pay, Dolar, CashMovement, CuentaPorCobrarCashea, Employee, SaleMechanic, Vehicle
from mf.crud.forms import SaleForm, ClientForm, MethodPayForm, ProductForm, CashMovementForm, VehicleForm
from mf.crud.functions import *
from django.db.models import Case, F, IntegerField, Prefetch, Q, Sum, Value, When

import os
from django.conf import settings
from django.template.loader import get_template
from xhtml2pdf import pisa
# from django_xhtml2pdf.utils import pdf_decorator
from django.contrib.staticfiles import finders

from django.contrib import messages
import logging
logger = logging.getLogger(__name__)

# Claves de pg_advisory_xact_lock para la numeración de facturas y presupuestos
INVOICE_LOCK_KEY = 80010001
BUDGET_LOCK_KEY = 80010002

class SaleListView(LoginRequiredMixin, ValidatePermissionMixin, ListView):
    model = Sale
    template_name = 'sale/list.html'
    permission_required = 'view_sale'

    def dispatch(self, request, *args, **kwargs):
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        data = {}
        db = 'default'
        try:
            sede = request.POST['sede']
            action = request.POST['action']
            if action == 'searchdata':
                data = []
                sales_qs = Sale.objects.using(db).filter(
                    datejoined__gte=request.POST['start'], datejoined__lte=request.POST['end']
                ).select_related('client', 'method_pay', 'method_pay1', 'method_pay2', 'vehicle', 'budget').prefetch_related(
                    Prefetch('detsale_set', queryset=DetSale.objects.select_related('prod__category', 'prod__type_product')),
                    'sale_mechanics__employee',
                )
                # Tipo de venta: contado (pagada), crédito o anulada; combinable con las demás opciones
                sale_type = request.POST.get('sale_type', 'all')
                if sale_type == 'cash':
                    sales_qs = sales_qs.filter(status=0)
                elif sale_type == 'credit':
                    sales_qs = sales_qs.filter(status=1)
                elif sale_type == 'cancelled':
                    sales_qs = sales_qs.filter(status=2)
                workshop = request.POST.get('workshop', 'all')
                if workshop == 'yes':
                    sales_qs = sales_qs.filter(includes_workshop=True)
                elif workshop == 'no':
                    sales_qs = sales_qs.filter(includes_workshop=False)
                elif workshop == 'cashea':
                    # Ventas con Cashea: con pago Cashea (cuenta por cobrar) o con precios con recargo Cashea
                    sales_qs = sales_qs.filter(Q(cashea_percent__isnull=False) | Q(cuentaporcobrarcashea__isnull=False))
                sales_list = list(sales_qs)
                cashea_ids = cashea_sale_ids(sales_list)
                for i in sales_list:
                    item = i.toJSON()
                    item['has_cashea'] = i.id in cashea_ids
                    if(i.status == 0):
                        css = 'badge badge-success text-dark pointer-1'
                        status = 'Pagada'
                    elif(i.status == 1):
                        css = 'badge badge-warning text-dark pointer-1'
                        status = 'Crédito'
                    elif(i.status == 2):
                        css = 'badge badge-danger text-dark pointer-1'
                        status = 'Anulada'
                    item['statusName'] = status
                    item['css'] = css
                    data.append(item)
            elif action == 'return':
                require_perm(request.user, 'change_sale')
                reason = (request.POST.get('reason') or '').strip()
                if not reason:
                    raise UserError('Debe indicar el motivo de la anulación')
                if len(reason) > 255:
                    raise UserError('El motivo de la anulación no puede superar los 255 caracteres')
                with transaction.atomic(using=db):
                    sale = Sale.objects.using(db).select_for_update().get(pk=request.POST['id'])
                    if sale.status == 2:
                        raise UserError('Ya esta venta fue anulada anteriormente')
                    # Venta con Cashea: se puede anular mientras su cuenta por cobrar no esté conciliada
                    cuenta = CuentaPorCobrarCashea.objects.using(db).select_for_update().filter(venta=sale).first()
                    if cuenta is not None and cuenta.estatus == 'conciliado':
                        raise UserError(
                            'Esta venta con Cashea ya fue conciliada con un depósito de Cashea. '
                            'Para poder anularla, anule primero esa conciliación en el módulo Cashea.'
                        )

                    for i in DetSale.objects.using(db).filter(sale_id=sale.id).select_related('prod__category'):
                        # Los servicios de taller no usan inventario: no hay stock que devolver
                        if i.is_service or i.prod.category.is_workshop_service:
                            continue
                        Product.objects.using(db).filter(pk=i.prod_id).update(
                            quantity=F('quantity') + i.quantity
                        )

                    if sale.type_sale == 'Crédito':
                        det_credits = DetCredit.objects.using(db).filter(sale=sale)

                        for dc in det_credits:
                            credit_header = dc.credit
                            credit_header.totalDebt -= dc.quantity
                            credit_header.save(using=db)

                            dc.delete(using=db)

                    if cuenta is not None:
                        # La cuenta por cobrar queda anulada y libera el ID de transacción (único), para
                        # poder volver a registrarlo si la venta se factura de nuevo
                        cuenta.estatus = 'anulado'
                        cuenta.id_transaccion_cashea = '{}-ANUL-{}'.format(cuenta.id_transaccion_cashea, sale.id)[:100]
                        cuenta.save(using=db)

                    sale.status = 2
                    sale.cancelled_by = request.user.username
                    sale.cancelled_at = timezone.now()
                    sale.cancel_reason = reason
                    sale.save(using=db)
                logger.info('[sale.return] OK venta=%s factura=%s usuario=%s motivo=%s',
                            sale.id, sale.invoice_number, request.user, reason)
            else:
                data['error'] = 'Ha ocurrido un error'
        except Exception as e:
            log_error(logger, e, '[%s] error en acción=%s usuario=%s', __name__, request.POST.get('action'), request.user)
            data = {'error': error_message(e)}
        return JsonResponse(data, safe=False)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['title'] = 'Listado de Ventas'
        context['mechanics'] = Employee.objects.filter(position__works_in_workshop=True).order_by('names')
        context['create_url'] = reverse_lazy('crud:sale_create')
        context['dl'] = get_dollar()
        context['list_url'] = reverse_lazy('crud:sale_list')
        context['month'] = date.today().month
        context['monthName'] = getMonthName(int(date.today().month))
        context['year'] = date.today().year
        context['data'] = getCompanyData()
        context['today'] = date.today()
        context['events'] = get_events_today()
        context['q_events'] = get_q_events_today()
        return context

class SaleCreateView(LoginRequiredMixin, ValidatePermissionMixin, CreateView):
    model = Sale
    form_class = SaleForm
    template_name = 'sale/create.html'
    permission_required = 'add_sale'

    def dispatch(self, request, *args, **kwargs):
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        data = {}
        db = 'default'
        try:
            sede = request.POST['sede']
            action = request.POST['action']
            if action == 'search_products':
                data = []

                term = request.POST.get('term', '').strip()
                if not term:
                    return JsonResponse(data, safe=False)

                # Búsqueda por palabras: cada palabra debe aparecer en el código, producto,
                # marca, categoría o tipo, sin importar el orden en que se escriban.
                products = (Product.objects.using(db)
                            .select_related('category', 'type_product')
                            .filter(Q(quantity__gt=0) | Q(category__is_workshop_service=True)).exclude(status=0))
                for word in term.split()[:8]:
                    products = products.filter(
                        Q(code__icontains=word) | Q(product__icontains=word) | Q(brand__icontains=word)
                        | Q(category__name__icontains=word) | Q(type_product__name__icontains=word)
                    )
                # Primero el producto cuyo código coincide exactamente con lo escrito
                products = products.annotate(
                    exact_code=Case(When(code__iexact=term, then=Value(0)), default=Value(1), output_field=IntegerField())
                ).order_by('exact_code', 'id')[:20]
                # Venta con Cashea: el precio mostrado lleva el recargo configurado en el método Cashea
                cashea_pct = self._cashea_percent() if request.POST.get('cashea') == '1' else None
                rate = Dolar.objects.using(db).filter(pk=1).first()
                for i in products:
                    item = i.toJSON()
                    item['base_price_dl'] = item['price_dl']
                    if cashea_pct is not None:
                        shown = cashea_price(i.price_dl, cashea_pct)
                        item['price_dl'] = format(shown, '.2f')
                        item['price_bs'] = format((shown * Decimal(str(rate.dolar if rate else 0))).quantize(Decimal('0.01')), '.2f')
                    item['text'] = ('||' + i.code + '|| - ' + i.brand + ' ' + i.product
                                    + ' (' + i.type_product.name + ')'
                                    + (' (Gar. {}d)'.format(i.warranty_days) if i.warranty_days > 0 else '')
                                    + ' - $: ' + item['price_dl'] + ' / Bs: ' + item['price_bs'])
                    item['initial'] = i.quantity
                    data.append(item)
            elif action == 'search_client':
                data = []
                term = request.POST['term']
                client = Client.objects.using(db).filter(names__icontains=term)[0:10]
                ci = Client.objects.using(db).filter(ci__icontains=term)[0:10]
                for i in client:
                    exist = 0
                    item = i.toJSON()
                    item['text'] = i.names + ' ' + i.identity + '-' + i.ci
                    for d in data:
                        if d['id'] == i.id:
                            exist = 1
                    if exist == 0:
                        data.append(item)
                for i in ci:
                    exist = 0
                    item = i.toJSON()
                    item['text'] = i.names + ' ' + i.identity + '-' + i.ci
                    for d in data:
                        if d['id'] == i.id:
                            exist = 1
                    if exist == 0:
                        data.append(item)
            elif action == 'client_vehicles':
                client = Client.objects.get(pk=request.POST['client_id'])
                data = [v.toJSON() for v in client.vehicles.all().order_by('id')]
            elif action == 'findvehicle':
                data = find_vehicle_info(request.POST['client_id'], request.POST.get('plate'))
            elif action == 'addvehicle':
                with transaction.atomic():
                    client = Client.objects.get(pk=request.POST['client_id'])
                    vehicle, created = associate_vehicle(client, request.POST)
                data = {'id': vehicle.id, 'created': created}
            elif action == 'add':
                data = self.addSale(db, request.POST, request.user)
            elif action == 'cashMovement':
                require_perm(request.user, 'add_cashmovement')
                dolar = Dolar.objects.using(db).filter(pk=1).first()
                dl = Decimal(str(dolar.dolar)) if dolar else Decimal('0')
                require_dollar_rate(dl)

                tipo = request.POST.get('tipo', '')
                if tipo not in ('INGRESO', 'EGRESO'):
                    raise UserError('Seleccione si el movimiento es un ingreso o un egreso')
                method = (Method_pay.objects.filter(pk=request.POST.get('method_pay') or 0)
                          .exclude(pk=1).exclude(es_cashea=True).first())
                if method is None:
                    raise UserError('Seleccione el método de pago del movimiento')
                amount = parse_amount(request.POST.get('amount_bs'), 'La cantidad')
                description = request.POST.get('description', '').strip()
                if not description:
                    raise UserError('Indique el detalle del movimiento')

                c = CashMovement()
                c.user_id = request.user.id
                c.tipo = tipo
                c.method_pay_id = method.id
                # El campo del formulario se llama amount_bs pero viene en la moneda del método elegido
                if method.type_symbol == 'Bs':
                    c.amount_bs = amount
                    c.amount_dl = (amount / dl).quantize(Decimal('0.01'))
                else:
                    c.amount_dl = amount
                    c.amount_bs = (amount * dl).quantize(Decimal('0.01'))
                c.description = description[:255]
                c.save()
            elif action in ('addBudget', 'updateBudget'):
                try:
                    data = {'id': self._save_budget(db, request.POST, request.user, update=(action == 'updateBudget'))}
                except Exception as e:
                    log_error(logger, e, '[sale.%s] usuario=%s', action, request.user)
                    data = {
                        'error': error_message(e)
                    }
            elif action == 'addClient':
                require_perm(request.user, 'add_client')
                cli = Client()
                cli.names = request.POST['names']
                cli.identity = request.POST['identity']
                cli.ci = request.POST['ci']
                cli.address = request.POST['address']
                cli.contact = request.POST['contact']
                cli.save(using='default')
                data = {
                    'id': cli.pk,
                    'names': cli.names,
                    'ci': cli.identity + '-' + cli.ci
                }
            elif action == 'addProduct':
                perms = ['add_product']
                group = request.user.groups.first()
                authorized = ValidatePermissions(perms, group)
                if(authorized == False):
                    data['error'] = 'Disculpe, usted no tiene permisos para ejecutar esta acción'
                elif(authorized == True):
                    dolar = Dolar.objects.using(db).get(pk=1)
                    iva = float(1.16)

                    # cost = float(request.POST['cost'])
                    # gain_margin = price_dl - cost

                    # Los servicios de taller no usan inventario ni tienen costo
                    service = Category.objects.filter(pk=request.POST['category'], is_workshop_service=True).exists()

                    price_dl = float(request.POST['price_dl'])
                    price_bs = price_dl * float(dolar.dolar)
                    cost = 0 if service else float(request.POST['cost'])
                    price = price_bs / iva
                    
                    quantity = 0 if service else float(request.POST['quantity'])
                    if quantity < 0:
                        raise UserError('La cantidad no puede ser negativa')

                    with transaction.atomic():
                        p = Product()
                        p.category_id = request.POST['category']
                        p.type_product_id = request.POST['type_product']
                        p.product = request.POST['product']
                        p.code = request.POST['code']
                        p.brand = request.POST['brand']
                        p.description = request.POST['description']
                        p.quantity = quantity
                        p.warranty_days = parse_warranty_days(request.POST.get('warranty_days'))
                        p.cost = cost
                        p.price_dl = price_dl
                        p.price = price
                        p.price_bs = price_bs
                        p.save()     
            else:
                data['error'] = 'No ha ingresado a ninguna opción'
        except Exception as e:
            data = {'error': error_message(e)}
        return JsonResponse(data, safe=False)

    def _workshop_data(self, post, client_id, product_ids):
        """
        La venta incluye servicio de taller cuando alguno de sus productos es de una
        categoría de servicio de taller. En ese caso exige un vehículo del cliente y al
        menos un mecánico activo (cargo que atiende taller). Devuelve
        (vehículo, [empleados]); (None, []) si no incluye servicio de taller.
        """
        if not Product.objects.filter(pk__in=product_ids, category__is_workshop_service=True).exists():
            return None, []

        try:
            vehicle_id = int(post.get('workshop_vehicle'))
        except (TypeError, ValueError):
            raise UserError('Debe seleccionar el vehículo al que se le hizo el servicio de taller.')
        vehicle = Vehicle.objects.filter(pk=vehicle_id, clients__id=client_id).first()
        if vehicle is None:
            raise UserError('El vehículo seleccionado no está asociado a este cliente.')

        try:
            employee_ids = {int(i) for i in post.getlist('workshop_mechanics')}
        except ValueError:
            raise UserError('Mecánico inválido.')
        if not employee_ids:
            raise UserError('Debe seleccionar al menos un mecánico que atendió el servicio de taller.')
        employees = list(Employee.objects.filter(
            pk__in=employee_ids, is_active=True, position__works_in_workshop=True
        ))
        if len(employees) != len(employee_ids):
            raise UserError('Alguno de los mecánicos seleccionados no es válido o está inactivo.')
        return vehicle, employees

    def _cashea_payment(self, post, methods, receiveds, rate):
        """
        Detecta si alguno de los 3 pagos de la venta es Cashea (compra ahora, paga
        después): si es así, exige y valida el ID de transacción y devuelve
        (id_transaccion, monto_financiado_usd). Si ninguno lo es devuelve
        (None, None) y no se crea ninguna cuenta por cobrar.

        monto_financiado siempre queda en $ (si el método usado cobra en Bs se
        convierte con la tasa de la venta) para que sume directo contra
        'Ventas a crédito' en el reporte, sin lógica de moneda aparte.
        """
        cashea_method = Method_pay.objects.filter(es_cashea=True).first()
        if cashea_method is None:
            return None, None

        cashea_slots = [
            (method_id, amount) for method_id, amount in zip(methods, receiveds)
            if int(method_id) == cashea_method.id
        ]
        if not cashea_slots:
            return None, None
        if len(cashea_slots) > 1:
            raise UserError('Solo puede haber un pago con Cashea por venta.')

        _, amount = cashea_slots[0]
        if amount <= 0:
            raise UserError('El monto financiado por Cashea debe ser mayor que 0.')

        transaction_id = (post.get('cashea_transaction_id') or '').strip()
        if not transaction_id:
            raise UserError('Debe ingresar el ID de transacción de Cashea.')
        if CuentaPorCobrarCashea.objects.filter(id_transaccion_cashea=transaction_id).exists():
            raise UserError('Ese ID de transacción de Cashea ya fue registrado en otra venta.')

        monto_financiado = amount if cashea_method.type_symbol == '$' else (amount / rate).quantize(Decimal('0.01'))
        return transaction_id, monto_financiado

    def addSale(self, db, requestPOST, requestUser):
        data = {}
        datejoined = date.today().strftime('%Y-%m-%d')
        
        dolar_obj = Dolar.objects.using(db).filter(pk=1).first()
        dl = Decimal(str(dolar_obj.dolar)) if dolar_obj else Decimal('0')
        require_dollar_rate(dl)

        clientId = int(requestPOST['searchClient'])
        sales = json.loads(requestPOST['sales'])

        # Venta con Cashea: los precios llevan el recargo configurado en el método Cashea
        cashea_pct = None
        if requestPOST.get('cashea_sale') in ('on', 'true', '1'):
            cashea_pct = self._cashea_percent()
            if cashea_pct is None:
                raise UserError('No hay un método de pago Cashea configurado.')

        saveCreditDetail = False
        
        try:
            with transaction.atomic(using=db):
                sale = Sale()
                dateHour = timezone.localtime(timezone.now())

                budget, budget_prices = self._budget_origin(db, requestPOST)
                sale.budget = budget
                sale.cashea_percent = cashea_pct

                discount = Decimal(str(sales['discount']))
                if cashea_pct is not None:
                    # Los precios con recargo los calcula el servidor: el total sale de las líneas
                    products = {p.pk: p for p in Product.objects.using(db).filter(pk__in=[int(i['id']) for i in sales['products']])}
                    subtotal = sum((self._unit_price(products[int(i['id'])], i, budget_prices, cashea_pct) * Decimal(str(i['quantity']))
                                    for i in sales['products']), Decimal('0'))
                else:
                    subtotal = Decimal(str(sales['total'])) + discount
                total = subtotal - discount
                
                sale.user = requestUser.username
                sale.datejoined = datejoined
                sale.datehour = dateHour.strftime('%Y-%m-%d %I:%M %p')
                sale.client_id = clientId
                sale.subtotal = subtotal
                sale.discount = discount
                sale.total = total
                sale.totalBs = total * dl
                sale.rate = dl
                sale.description = requestPOST.get('description', '')
                sale.invoice_number = self.get_lastet_invoice(db)
                
                type_sale = requestPOST['inlineRadioOptions']
                
                if type_sale == 'option1':
                    sale.type_sale = 'Al Contado'
                    sale.method_pay_id = requestPOST['method_pay']
                    sale.received = Decimal(str(requestPOST.get('received', '0.00')))
                    sale.method_pay1_id = requestPOST['method_pay1']
                    sale.received1 = Decimal(str(requestPOST.get('received1', '0.00')))
                    sale.method_pay2_id = requestPOST['method_pay2']
                    sale.received2 = Decimal(str(requestPOST.get('received2', '0.00')))
                elif type_sale == 'option2':
                    saveCreditDetail = True
                    sale.type_sale = 'Crédito'
                    sale.method_pay_id = 1
                    sale.received = Decimal('0.00')
                    sale.exchange = Decimal('0.00')
                    sale.method_pay1_id = 1
                    sale.received1 = Decimal('0.00')
                    sale.exchange1 = Decimal('0.00')
                    sale.method_pay2_id = 1
                    sale.received2 = Decimal('0.00')
                    sale.exchange2 = Decimal('0.00')
                    sale.status = 1

                workshop_vehicle, workshop_mechanics = self._workshop_data(
                    requestPOST, clientId, [int(i['id']) for i in sales['products']])
                if workshop_vehicle is not None:
                    sale.includes_workshop = True
                    sale.vehicle = workshop_vehicle

                cashea_transaction_id, cashea_monto = (None, None)
                if type_sale == 'option1':
                    cashea_transaction_id, cashea_monto = self._cashea_payment(
                        requestPOST,
                        (sale.method_pay_id, sale.method_pay1_id, sale.method_pay2_id),
                        (sale.received, sale.received1, sale.received2),
                        dl,
                    )
                # La casilla "Venta con Cashea" y el pago con Cashea deben ir juntos
                if cashea_pct is not None and cashea_transaction_id is None:
                    raise UserError('Una venta con Cashea debe tener Cashea como método de pago (y solo aplica a ventas al contado).')
                if cashea_pct is None and cashea_transaction_id is not None:
                    raise UserError('El pago es con Cashea: marque la casilla "Venta con Cashea" para aplicar el recargo a los precios.')

                sale.save(using=db)

                for employee in workshop_mechanics:
                    SaleMechanic.objects.using(db).create(
                        sale=sale, employee=employee, pay_percentage=employee.pay_percentage,
                    )

                if cashea_transaction_id is not None:
                    CuentaPorCobrarCashea.objects.using(db).create(
                        venta=sale, id_transaccion_cashea=cashea_transaction_id,
                        monto_financiado=cashea_monto, fecha_venta=sale.datejoined,
                    )

                if saveCreditDetail:
                    try:
                        updateCredit = Credit.objects.using(db).get(client__id=clientId)
                        updateCredit.last_credit_date = datejoined
                        updateCredit.datehour = sale.datehour
                        updateCredit.totalDebt = Decimal(str(updateCredit.totalDebt)) + total
                        updateCredit.save(using=db)
                        credit_id = updateCredit.id
                    except Credit.DoesNotExist:
                        newCredit = Credit()
                        newCredit.client_id = clientId
                        newCredit.last_credit_date = datejoined
                        newCredit.datehour = sale.datehour
                        newCredit.totalDebt = total
                        newCredit.save(using=db)
                        credit_id = newCredit.id

                    newDet = DetCredit()
                    newDet.last_credit_date = datejoined
                    newDet.datehour = sale.datehour
                    newDet.credit_id = credit_id
                    newDet.method_pay_id = 1
                    newDet.sale_id = sale.id
                    newDet.operation = '+'
                    newDet.quantity = total
                    newDet.quantitybs = total * dl
                    newDet.description = f"Factura # {sale.invoice_number}"
                    newDet.save(using=db)

                # Bloquear todos los productos del carrito en orden fijo (por id) evita
                # deadlocks entre ventas simultáneas con los mismos productos.
                ids = sorted({int(i['id']) for i in sales['products']})
                list(Product.objects.using(db).select_for_update().filter(pk__in=ids).order_by('pk'))

                for i in sales['products']:
                    pw = Product.objects.using(db).select_for_update().get(pk=i['id'])
                    cantidad_vendida = Decimal(str(i['quantity']))

                    if cantidad_vendida <= 0:
                        raise UserError(f"Se detectó una cantidad inválida ({cantidad_vendida}) para el producto '{pw.category.name} - {pw.product} ({pw.type_product.name})'. Por favor, verifique e intente de nuevo.")

                    # Los servicios de taller no usan inventario: no se valida ni se descuenta stock
                    if pw.category.is_workshop_service:
                        stock_actual = None
                    else:
                        stock_actual = Decimal(str(pw.quantity))

                    if stock_actual is not None and stock_actual < cantidad_vendida:
                        stock_formateado = int(stock_actual) if stock_actual % 1 == 0 else float(stock_actual)
                        cant_formateada = int(cantidad_vendida) if cantidad_vendida % 1 == 0 else float(cantidad_vendida)        
                        raise UserError(f"Stock insuficiente para '{pw.category.name} - {pw.product} ({pw.type_product.name})'. Disponible: {stock_formateado}, Solicitado: {cant_formateada}")
                    
                    if stock_actual is not None:
                        pw.quantity = stock_actual - cantidad_vendida
                        pw.save(using=db)

                    det = DetSale()
                    det.sale_id = sale.id
                    det.prod_id = i['id']
                    det.quantity = cantidad_vendida
                    # Precio del presupuesto solo si el vendedor decidió mantenerlo (y recargo si es con Cashea)
                    price = self._unit_price(pw, i, budget_prices, cashea_pct)
                    det.price = price
                    det.list_price = Decimal(str(pw.price_dl))
                    det.is_service = pw.category.is_workshop_service
                    det.total = price * cantidad_vendida
                    det.rate = dl
                    det.save(using=db)
                    
            data = { 'id': sale.id }
            logger.info('[sale.add] OK venta=%s factura=%s usuario=%s productos=%s',
                        sale.id, sale.invoice_number, requestUser.username, len(sales['products']))

        except Exception as e:
            log_error(logger, e, '[sale.add] FALLÓ usuario=%s cliente=%s payload=%s',
                             requestUser.username, clientId, str(sales)[:1000])
            data = {
                'error': error_message(e)
            }

        return data

    def _save_budget(self, db, post, user, update=False):
        """Crea un presupuesto nuevo o, con update=True, reemplaza los datos del presupuesto
        indicado en budget_id (conserva su número, fecha y vendedor original)."""
        dolar = Dolar.objects.using(db).get(pk=1)
        dl = float(dolar.dolar)
        with transaction.atomic(using=db):
            sales = json.loads(post['sales'])
            if update:
                budget_id = post.get('budget_id', '')
                budget = Budget.objects.using(db).select_for_update().filter(pk=budget_id).first() if budget_id.isdigit() else None
                if budget is None:
                    raise UserError('El presupuesto que intenta modificar ya no existe')
                invoiced = budget.active_sale()
                if invoiced is not None:
                    raise UserError('El presupuesto {} ya fue facturado (factura {}) y no se puede modificar.'.format(budget.budget_number, invoiced.invoice_number))
                budget.detbudget_set.all().delete()
            else:
                budget = Budget()
                budget.user = user.username
                budget.datejoined = date.today().strftime('%Y-%m-%d')
                budget.budget_number = self.get_lastet_budget()
            # Con la casilla "Venta con Cashea" los precios del presupuesto ya llevan el recargo
            budget.cashea_percent = self._cashea_percent() if post.get('cashea_sale') in ('on', 'true', '1') else None
            budget.client_id = int(post['searchClient'])
            budget.subtotal = float(post['quantity_dolars']) + float(sales['discount'])
            budget.discount = float(sales['discount'])
            budget.total = float(post['quantity_dolars'])
            budget.description = post['description']
            budget.rate = float(dl)
            budget.save(using=db)

            for i in sales['products']:
                det = DetBudget()
                det.budget_id = budget.id
                det.prod_id = i['id']
                det.quantity = float(i['quantity'])
                det.price = float(i['price_dl'])
                det.total = float(i['quantity']) * float(i['price_dl'])
                det.rate = float(dl)
                det.save(using=db)
        return budget.id

    @staticmethod
    def _cashea_percent():
        """Recargo (%) del método Cashea, o None si no hay un método Cashea configurado."""
        method = Method_pay.objects.filter(es_cashea=True).first()
        return method.cashea_surcharge_percent if method else None

    @staticmethod
    def _unit_price(pw, item, budget_prices, cashea_pct):
        """Precio de venta de una línea: el del presupuesto si el vendedor decidió mantenerlo, si no el
        actual del producto; con el recargo Cashea cuando la venta es con Cashea."""
        price = Decimal(str(pw.price_dl))
        if item.get('price_source') == 'budget' and pw.pk in budget_prices:
            price = budget_prices[pw.pk]
        if cashea_pct is not None:
            price = cashea_price(price, cashea_pct)
        return price

    def _budget_origin(self, db, post):
        """Presupuesto del que viene la venta (opcional): debe existir y no estar ya facturado.
        Devuelve (presupuesto, {producto_id: precio del presupuesto})."""
        budget_id = post.get('budget_id', '')
        if not budget_id:
            return None, {}
        if not budget_id.isdigit():
            raise UserError('Presupuesto de origen inválido')
        budget = Budget.objects.using(db).select_for_update().filter(pk=budget_id).first()
        if budget is None:
            raise UserError('El presupuesto de origen ya no existe')
        invoiced = budget.active_sale()
        if invoiced is not None:
            raise UserError('El presupuesto {} ya fue facturado (factura {}).'.format(budget.budget_number, invoiced.invoice_number))
        prices = {}
        for d in budget.detbudget_set.all():
            # Un presupuesto hecho con Cashea guarda precios con recargo: se parte del precio sin recargo
            base = remove_cashea(d.price, budget.cashea_percent) if budget.cashea_percent is not None else d.price
            prices.setdefault(d.prod_id, base)
        return budget, prices

    def get_methods_pay(self):
        data = []
        for i in Method_pay.objects.all():
            data.append(i.toJSON())
        return data

    def _next_number(self, queryset, field, db, lock_key):
        # Candado de PostgreSQL que dura lo que dura la transacción: serializa la
        # generación del número entre ventas simultáneas (se libera al confirmar).
        with connections[db].cursor() as cursor:
            cursor.execute('SELECT pg_advisory_xact_lock(%s)', [lock_key])

        recent = list(queryset.order_by('-id').values_list(field, flat=True)[:50])
        if not recent:
            return f"{1:0>8}"
        for value in recent:
            if str(value).strip().isdigit():
                return f"{int(value) + 1:0>8}"
        raise UserError('No se pudo determinar el siguiente número: los últimos registros no tienen numeración numérica.')

    def get_lastet_invoice(self, db):
        return self._next_number(Sale.objects.using(db), 'invoice_number', db, INVOICE_LOCK_KEY)

    def get_lastet_budget(self):
        return self._next_number(Budget.objects.using('default'), 'budget_number', 'default', BUDGET_LOCK_KEY)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['title'] = 'MÓDULO DE FACTURACIÓN - NUEVA VENTA'
        context['formClient'] = ClientForm()
        context['formMethod'] = MethodPayForm()
        context['formProduct'] = ProductForm()
        context['service_category_ids'] = json.dumps(list(Category.objects.filter(is_workshop_service=True).values_list('id', flat=True)))
        context['formCashMovement'] = CashMovementForm()
        context['methods'] = self.get_methods_pay()
        cashea_method = Method_pay.objects.filter(es_cashea=True).first()
        context['cashea_method_id'] = cashea_method.id if cashea_method else None
        context['mechanics'] = Employee.objects.filter(is_active=True, position__works_in_workshop=True).order_by('names')
        context['formVehicle'] = VehicleForm(auto_id='vehicle_%s')
        context['action'] = 'add'
        context['dl'] = get_dollar()
        det, cli, budget = self.load_budget()
        context['det'] = json.dumps(det).replace('<', '\\u003c')
        context['cli'] = cli
        context['budget'] = budget
        context['budget_cashea'] = bool(budget is not None and budget.cashea_percent is not None)
        percent = self._cashea_percent()
        context['cashea_percent'] = json.dumps(float(percent) if percent is not None else None)
        context['data'] = getCompanyData()
        context['today'] = date.today()
        context['events'] = get_events_today()
        context['q_events'] = get_q_events_today()
        return context

    def get(self, request, *args, **kwargs):
        budget_id = request.GET.get('budget')
        if budget_id is not None:
            budget = Budget.objects.filter(pk=budget_id).first() if budget_id.isdigit() else None
            if budget is None:
                messages.warning(request, 'El presupuesto indicado no existe.')
                return redirect('crud:budget_list')
            invoiced = budget.active_sale()
            if invoiced is not None:
                messages.warning(
                    request,
                    'El presupuesto {} ya fue facturado (factura {}). Para editarlo de nuevo, anule esa factura.'.format(
                        budget.budget_number, invoiced.invoice_number))
                return redirect('crud:budget_list')
        return super().get(request, *args, **kwargs)

    def load_budget(self):
        """Carga cliente y productos de un presupuesto (?budget=<id>) tal como se dio: con sus
        precios y cantidades. Cada producto trae también el precio actual para que el vendedor
        decida si lo actualiza. El presupuesto no se modifica."""
        budget_id = self.request.GET.get('budget', '')
        if not budget_id.isdigit():
            return [], [], None
        budget = Budget.objects.select_related('client').filter(pk=budget_id).first()
        if budget is None:
            return [], [], None
        dolar = Dolar.objects.filter(pk=1).first()
        rate = Decimal(str(dolar.dolar)) if dolar else Decimal('0')
        det = []
        for d in budget.detbudget_set.select_related('prod__category', 'prod__type_product'):
            prod = d.prod
            item = prod.toJSON()
            deleted = prod.status == 0
            item['initial'] = item['quantity']
            item['current_price_dl'] = item['price_dl']
            item['current_price_bs'] = item['price_bs']
            item['text'] = ('||' + prod.code + '|| - ' + prod.brand + ' ' + prod.product
                            + ' (' + prod.type_product.name + ')')
            # Presupuesto hecho con Cashea: el precio guardado lleva el recargo; el precio base es sin recargo
            base_price = remove_cashea(d.price, budget.cashea_percent) if budget.cashea_percent is not None else d.price
            item['budget_price_dl'] = format(base_price, '.2f')
            item['price_dl'] = format(d.price, '.2f')
            item['price_bs'] = format(d.price * rate, '.2f')
            item['price_source'] = 'budget'
            item['deleted'] = deleted
            qty = float(d.quantity)
            item['quantity'] = 0 if deleted else (int(qty) if qty % 1 == 0 else qty)
            item['budget_quantity'] = int(qty) if qty % 1 == 0 else qty
            det.append(item)
        return det, budget.client, budget

class SaleInvoicePdfView(LoginRequiredMixin, ValidatePermissionMixin, ListView):
    permission_required = 'add_sale'

    def link_callback(self, uri, rel):
        return resolve_pdf_uri(uri)

    # @pdf_decorator(pdfname='new_filename.pdf')
    def get(self, request, *args, **kwargs):
        try:
            db = 'default'
            template = get_template('sale/invoice.html')
            direction = []
            
            sale = Sale.objects.using(db).get(pk=self.kwargs['s'])

            dataCompany = getCompanyData()
            context = {
                'sale': sale,
                'document': sale,
                'client': sale.client,
                # Forma de pago: solo en las ventas al contado
                'payments': sale_payment_details(sale) if sale.type_sale == 'Al Contado' else [],
                'comp': dataCompany,
                'url': getStaticUrl(),
                'icon': 'https://jeantren-86cc3b8c232c.herokuapp.com/media/img/logo/logo.png',
            }
            html = template.render(context)
            response = HttpResponse(content_type='application/pdf')
            # response['Content-Disposition'] = 'attachment; filename="/Users/Isela/Desktop/'+n_order+'.pdf"'
             
            pisa_status = pisa.CreatePDF(
                html, dest=response,
                link_callback=self.link_callback    
            )
            return response
        except Exception as e:
            log_error(logger, e, '[%s] error generando PDF usuario=%s', __name__, request.user)
            messages.error(request, 'No se pudo generar el PDF. Intenta de nuevo o avisa al administrador.')
        return HttpResponseRedirect(reverse_lazy('crud:sale_list'))

class SalesPdfView(LoginRequiredMixin, ValidatePermissionMixin, ListView):
    permission_required = 'add_sale'

    def link_callback(self, uri, rel):
        return resolve_pdf_uri(uri)

    @staticmethod
    def sale_rate(sale, fallback):
        """Tasa del dólar de la venta (la que se registró al facturar). Si no se guardó (ventas muy
        antiguas con tasa 0) se usa la tasa de respaldo recibida."""
        rate = float(sale.rate or 0)
        return rate if rate > 0 else float(fallback)

    def getByPayMethod(self, start, end, exchange_rate=1.0):
        data = []
        grand_total_usd = 0.0 
        
        try:
            # Traemos las consultas nativas (filtramos una sola vez para velocidad)
            sales = Sale.objects.filter(datejoined__gte=start, datejoined__lte=end).exclude(status=2)
            credits = DetCredit.objects.filter(last_credit_date__gte=start, last_credit_date__lte=end).exclude(operation='+').exclude(status=0).exclude(status=2)
            
            for m in Method_pay.objects.all().exclude(pk=1):
                idMethodPay = m.id
                name = m.name
                type_total = m.type_symbol  # '$' or 'Bs'
                
                sales_amount = 0.0
                payments_amount = 0.0
                cash_in = 0.0
                cash_out = 0.0
                quantity = 0 
                # Equivalente en dólares de lo cobrado en bolívares, a la tasa de cada operación
                # (la de la venta, la del abono o la del movimiento) y no a la tasa de hoy
                usd_net = 0.0

                for s in sales:
                    for method_id, received in ((s.method_pay_id, s.received), (s.method_pay1_id, s.received1), (s.method_pay2_id, s.received2)):
                        if method_id == idMethodPay and float(received) > 0:
                            sales_amount += float(received)
                            quantity += 1  # Suma operación
                            usd_net += float(received) / self.sale_rate(s, exchange_rate) if type_total == 'Bs' else 0.0

                for c in credits:
                    if c.method_pay_id == idMethodPay:
                        quantity += 1  # Suma operación abono
                        usd_net += float(c.quantity)  # dólares equivalentes guardados al registrar el abono
                        if type_total == '$':
                            payments_amount += float(c.quantity)
                        elif type_total == 'Bs':
                            payments_amount += float(c.quantitybs)

                movements = CashMovement.objects.filter(
                    date_time__date__gte=start, 
                    date_time__date__lte=end,
                    method_pay_id=idMethodPay, 
                    status=1
                )
                for mov in movements:
                    quantity += 1
                    if mov.tipo == 'INGRESO':
                        usd_net += float(mov.amount_dl)  # dólares guardados al registrar el movimiento
                        if type_total == '$': cash_in += float(mov.amount_dl)
                        elif type_total == 'Bs': cash_in += float(mov.amount_bs)
                    elif mov.tipo == 'EGRESO':
                        usd_net -= float(mov.amount_dl)
                        if type_total == '$': cash_out += float(mov.amount_dl)
                        elif type_total == 'Bs': cash_out += float(mov.amount_bs)

                net_final = (sales_amount + payments_amount + cash_in) - cash_out
                net_final = round(net_final, 2)
                
                if type_total == '$':
                    grand_total_usd += net_final
                elif type_total == 'Bs':
                    grand_total_usd += round(usd_net, 2)

                result = {
                    'id': idMethodPay,
                    'method': name,
                    'currency': type_total,
                    'quantity': quantity,
                    'sales_amount': round(sales_amount, 2),
                    'payments_amount': round(payments_amount, 2),
                    'cash_in': round(cash_in, 2),
                    'cash_out': round(cash_out, 2),
                    'net_final': round(net_final, 2),
                }
                data.append(result)
                
        except Exception as e:
            logger.exception('[%s] error generando reporte por método de pago', __name__)

        return data, round(grand_total_usd, 2)

    def getByTypeSales(self, start, end, exchange_rate):
        data = {}
        cash = credit = payments = 0
        acumulado_usd = acumulado_bs_usd = totalCredit = totalPayments = totalCashea = 0.0

        try:
            allPayments = DetCredit.objects.filter(last_credit_date__gte=start, last_credit_date__lte=end).exclude(operation='+').exclude(status=0).exclude(status=2)
            allSales = Sale.objects.filter(datejoined__gte=start, datejoined__lte=end).exclude(status=2)
            
            for a in allSales:
                if a.type_sale == 'Al Contado':
                    cash += 1
                    # La porción pagada con Cashea no es caja: es una cuenta por cobrar (se reporta aparte)
                    if a.method_pay and a.received > 0 and not a.method_pay.es_cashea:
                        if str(a.method_pay.type_symbol).strip() == 'Bs': acumulado_bs_usd += float(a.received) / self.sale_rate(a, exchange_rate)
                        else: acumulado_usd += float(a.received)
                    
                    if a.method_pay1 and a.received1 > 0 and not a.method_pay1.es_cashea:
                        if str(a.method_pay1.type_symbol).strip() == 'Bs': acumulado_bs_usd += float(a.received1) / self.sale_rate(a, exchange_rate)
                        else: acumulado_usd += float(a.received1)
                            
                    if a.method_pay2 and a.received2 > 0 and not a.method_pay2.es_cashea:
                        if str(a.method_pay2.type_symbol).strip() == 'Bs': acumulado_bs_usd += float(a.received2) / self.sale_rate(a, exchange_rate)
                        else: acumulado_usd += float(a.received2)
                    
                elif a.type_sale == 'Crédito':
                    credit += 1
                    totalCredit += float(a.total)
                    
            for a in allPayments:
                payments += 1
                totalPayments += float(a.quantity)

            totalCashea = float(
                CuentaPorCobrarCashea.objects.filter(venta__in=allSales)
                .exclude(estatus='anulado')
                .aggregate(total=Sum('monto_financiado'))['total'] or 0
            )

            # Cuando Cashea liquida un lote (ConciliacionCashea) ese ingreso SÍ es caja real:
            # se suma a los abonos igual que un abono de crédito.
            cuentas_conciliadas = CuentaPorCobrarCashea.objects.filter(
                estatus='conciliado',
                conciliacion__fecha_deposito__gte=start, conciliacion__fecha_deposito__lte=end,
            )
            payments += cuentas_conciliadas.count()
            totalPayments += float(cuentas_conciliadas.aggregate(total=Sum('monto_financiado'))['total'] or 0)

            # Los bolívares se convirtieron a la tasa de cada venta, no a la de hoy
            totalCash = acumulado_usd + round(acumulado_bs_usd, 2)
                
            data = {
                'cash': cash, 'credit': credit, 'payments': payments,
                'totalCash': round(totalCash, 2),
                'totalCredit': round(totalCredit, 2),
                'totalCashea': round(totalCashea, 2),
                'totalPayments': round(totalPayments, 2),
            }
        except Exception as e:
            logger.exception('[%s] error generando reporte por tipo de venta', __name__)
            
        return data

    def getDiscountSales(self, start, end):
        data = []
        try:
            sales = Sale.objects.filter(datejoined__gte=start, datejoined__lte=end, discount__gt=0).exclude(status=2)
            for s in sales:
                info = {
                    'date': s.datejoined.strftime('%d/%m/%Y'),
                    'client': s.client.names + ' ' + s.client.ci,
                    'invoice': '#' + s.invoice_number,
                    'discount': float(s.discount)
                }
                data.append(info)
        except Exception:
            logger.exception('[%s] error armando datos del reporte', __name__)
        return data

    def getPayments(self, start, end):
        data = []
        try:
            allPayment = DetCredit.objects.filter(last_credit_date__gte=start, last_credit_date__lte=end, operation='-').exclude(status=0).exclude(status=2)
            for p in allPayment:
                quantity = 0
                quantityBs = 0
                item = p.toJSON()
                typeSimbol = p.method_pay.type_symbol
                credit = Credit.objects.get(pk=p.credit.id)
                client = credit.client.names + ' ' + ' ' + credit.client.identity + '' + credit.client.ci
                if typeSimbol == '$':
                    quantity += float(item['quantity'])
                elif typeSimbol == 'Bs':
                    quantityBs += float(item['quantitybs'])
                detail = {
                    'date': item['last_credit_date'].strftime('%d/%m/%Y'),
                    'client': client,
                    'method': p.method_pay.name,
                    'quantity': quantity,
                    'quantityBs': quantityBs
                }
                data.append(detail)

            # Una fila por cuenta Cashea conciliada en el rango (liquidaciones recibidas)
            cuentas_conciliadas = (CuentaPorCobrarCashea.objects
                                   .filter(estatus='conciliado',
                                           conciliacion__fecha_deposito__gte=start,
                                           conciliacion__fecha_deposito__lte=end)
                                   .select_related('venta', 'conciliacion__metodo_pago'))
            for c in cuentas_conciliadas:
                data.append({
                    'date': c.conciliacion.fecha_deposito.strftime('%d/%m/%Y'),
                    'client': f'Cashea - Factura #{c.venta.invoice_number}',
                    'method': c.conciliacion.metodo_pago.name,
                    'quantity': float(c.monto_financiado),
                    'quantityBs': 0,
                })
        except Exception:
            logger.exception('[%s] error armando datos del reporte', __name__)
        return data
    
    def getCashMovements(self, start, end, exchange_rate):
        data = []
        try:
            allMovements = CashMovement.objects.filter(
                date_time__date__gte=start, 
                date_time__date__lte=end, 
                status=1
            ).order_by('-date_time')
            
            total_ingresos = 0
            total_egresos = 0
            total_ingresos_dl = 0
            total_egresos_dl = 0
            
            for m in allMovements:
                item = m.toJSON()
                
                amount = 0
                amount_bs = float(item['amount_bs'])
                amount_dl = float(item['amount_dl'])

                method = Method_pay.objects.get(pk=m.method_pay.id)

                # Se muestra en la moneda del método; el total en dólares usa los dólares
                # guardados al registrar el movimiento (a la tasa de ese día)
                amount = amount_bs if method.type_symbol == 'Bs' else amount_dl
                if m.tipo == 'INGRESO':
                    total_ingresos_dl += amount_dl
                else:
                    total_egresos_dl += amount_dl

                hora_local = timezone.localtime(m.date_time)
                date_formatted = hora_local.strftime('%d/%m/%Y %I:%M %p')
                
                detail = {
                    'date': date_formatted,
                    'user': m.user.username,
                    'tipo': m.tipo,
                    'method': m.method_pay.name,
                    'description': m.description.capitalize(),
                    'amount': amount,
                    'symbol': method.type_symbol
                }
                data.append(detail)

            total_neto_global_usd = total_ingresos_dl - total_egresos_dl
                
            return {
                'movements': data,
                'total_mov_caja': round(total_neto_global_usd, 2)
            }
            
        except Exception as e:
            logger.exception('[%s] error generando reporte de movimientos de caja', __name__)
            return {'movements': [], 'totals': {}}
    
    def getByProducts(self, start, end):
        data = []
        try:
            allSales = DetSale.objects.filter(
                sale__datejoined__gte=start, sale__datejoined__lte=end
            ).exclude(sale__status=2).select_related('prod__type_product')

            # Una sola pasada: acumula por código de producto (en orden de aparición)
            acc = {}
            for d in allSales:
                p = d.prod
                qty = float(d.quantity)
                price = float(p.price_dl)
                row = acc.setdefault(p.code, {'quantity': 0.0, 'total': 0.0})
                row['quantity'] += qty
                row['prod'] = p.product + ' ' + p.type_product.name
                row['price'] = price
                row['cost'] = float(p.cost)
                row['total'] += price * qty

            for code, row in acc.items():
                data.append({
                    'code': code,
                    'quantity': row['quantity'],
                    'prod': row['prod'],
                    'cost': row['cost'],
                    'price': row['price'],
                    'total_dl': row['price'] * row['quantity'],
                    'gain': (row['price'] - row['cost']) * row['quantity'],
                    'total': row['total'],
                })
        except Exception:
            logger.exception('[%s] error armando datos del reporte', __name__)
        return data

    # @pdf_decorator(pdfname='new_filename.pdf')
    def get(self, request, *args, **kwargs):
        try:
            payMethod = []
            typeSales = []
            byProducts = []
            discountSales = []
            payments = []
            movements = []
            grand_total = 0

            dolar = Dolar.objects.get(pk=1)
            dl = float(dolar.dolar)

            if self.kwargs['type'] == 1: 
                template = get_template('sale/reportSales.html')
                payMethod, grand_total = self.getByPayMethod(self.kwargs['start'], self.kwargs['end'], exchange_rate=dl)
                typeSales = self.getByTypeSales(self.kwargs['start'], self.kwargs['end'], exchange_rate=dl)
                discountSales = self.getDiscountSales(self.kwargs['start'], self.kwargs['end'])
                payments = self.getPayments(self.kwargs['start'], self.kwargs['end'])
                movements = self.getCashMovements(self.kwargs['start'], self.kwargs['end'], exchange_rate=dl)
            elif self.kwargs['type'] == 2:
                template = get_template('sale/reportProducts.html')
                byProducts = self.getByProducts(self.kwargs['start'], self.kwargs['end'])

            totals = 0
            totalsBs = 0
            try:
                for i in payMethod:
                    totals = float(totals) + float(i['total'])
                    totalsBs = float(totalsBs) + float(i['total_bs'])
            except:
                pass

            totalDiscounts = 0
            try:
                for i in discountSales:
                    totalDiscounts += float(i['discount'])
            except:
                pass

            totalPayments = 0
            totalPaymentsBs = 0
            try:
                for i in payments:
                    totalPayments += float(i['quantity'])
                    totalPaymentsBs += float(i['quantityBs'])
            except:
                pass

            totalsByProducts = 0
            totalProducts = 0
            totalPSales = 0
            try:
                for i in byProducts:
                    totalsByProducts += float(i['total'])
                    totalProducts += float(i['gain'])
                    totalPSales += float(i['total_dl'])
            except:
                pass

            totalIncome = 0
            totalTypeSales = 0
            try:
                totalIncome = float(typeSales['totalCash']) + float(typeSales['totalPayments'])
                totalTypeSales = float(typeSales['totalCash']) + float(typeSales['totalCredit']) + float(typeSales.get('totalCashea', 0)) + float(typeSales['totalPayments'])
            except:
                pass

            server_url = request.build_absolute_uri('/')
            dataCompany = getCompanyData()
            context = {
                'day': self.kwargs['start'] + ' - ' + self.kwargs['end'],
                'detTypeSales': typeSales,
                'payMethod': payMethod,
                'grand_total_usd': grand_total,
                'totalTypeSales': totalTypeSales,
                'totalIncome': totalIncome,
                'discountSales': discountSales,
                'totalDiscounts': totalDiscounts,
                'totalPayments': totalPayments,
                'totalPaymentsBs': totalPaymentsBs,
                'payments': payments,
                'movements': movements,
                'totals': round(totals, 2),
                'totalsBs': round(totalsBs, 2),
                'byProducts': byProducts,
                'totalsByProducts': totalsByProducts,
                'totalProducts': totalProducts,
                'totalPSales': totalPSales,
                'comp': dataCompany,
                'url': getStaticUrl(),
                'icon': 'https://jeantren-86cc3b8c232c.herokuapp.com/media/img/logo/logo.png',
            }
            html = template.render(context)
            response = HttpResponse(content_type='application/pdf')
            
            pisa_status = pisa.CreatePDF(
                html, dest=response,
                link_callback=self.link_callback    
            )
            return response
        except Exception as e:
            log_error(logger, e, '[%s] error generando PDF usuario=%s', __name__, request.user)
            messages.error(request, 'No se pudo generar el PDF. Intenta de nuevo o avisa al administrador.')
        return HttpResponseRedirect(reverse_lazy('crud:sale_list'))

