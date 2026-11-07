from datetime import date, datetime, timedelta
from decimal import Decimal
from django.db.models import Q

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import HttpResponse, HttpResponseRedirect
from django.template.loader import get_template
from django.urls import reverse_lazy
from django.views.generic import TemplateView, View
from xhtml2pdf import pisa

from mf.crud.functions import *
from mf.crud.mixins import ValidatePermissionMixin
from mf.crud.models import Employee, Sale, SaleMechanic

import logging
logger = logging.getLogger(__name__)

ICON = 'https://jeantren-86cc3b8c232c.herokuapp.com/media/img/logo/logo.png'
CENT = Decimal('0.01')


def parse_period(request):
    """Lee ?start=AAAA-MM-DD&end=AAAA-MM-DD. Lanza UserError si faltan o son inválidas."""
    try:
        start = datetime.strptime(request.GET.get('start', ''), '%Y-%m-%d').date()
        end = datetime.strptime(request.GET.get('end', ''), '%Y-%m-%d').date()
    except ValueError:
        raise UserError('Indique un rango de fechas válido')
    if start > end:
        raise UserError('La fecha inicial no puede ser mayor que la final')
    return start, end


def service_base(sale):
    """Monto de las líneas de la venta marcadas como servicio de taller, a precio facturado."""
    return sum((d.total for d in sale.detsale_set.all() if d.is_service), Decimal('0'))


def service_pay_base(sale):
    """Base del pago a mecánicos: las líneas de servicio a precio normal. En las ventas con Cashea se
    descuenta el recargo, para que no cambie lo que le corresponde al mecánico."""
    total = Decimal('0')
    for d in sale.detsale_set.all():
        if not d.is_service:
            continue
        if sale.cashea_percent is not None:
            total += remove_cashea(d.price, sale.cashea_percent) * d.quantity
        else:
            total += d.total
    return total


class ReportsView(LoginRequiredMixin, ValidatePermissionMixin, TemplateView):
    template_name = 'report/list.html'
    permission_required = 'view_sale'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['title'] = 'Reportes'
        context['mechanics'] = Employee.objects.filter(position__works_in_workshop=True).order_by('names')
        today = date.today()
        # Por defecto: la semana en curso, de lunes a domingo
        context['week_start'] = today - timedelta(days=today.weekday())
        context['week_end'] = context['week_start'] + timedelta(days=6)
        context['dl'] = get_dollar()
        context['data'] = getCompanyData()
        context['events'] = get_events_today()
        context['q_events'] = get_q_events_today()
        return context


class BasePdfReport(LoginRequiredMixin, ValidatePermissionMixin, View):
    template_name = ''

    def link_callback(self, uri, rel):
        return resolve_pdf_uri(uri)

    def build_context(self, request, start, end):
        raise NotImplementedError

    def get(self, request, *args, **kwargs):
        try:
            start, end = parse_period(request)
            context = self.build_context(request, start, end)
            context.update({
                'comp': getCompanyData(), 'icon': ICON, 'url': getStaticUrl(),
                'start': start, 'end': end,
            })
            html = get_template(self.template_name).render(context)
            response = HttpResponse(content_type='application/pdf')
            pisa.CreatePDF(html, dest=response, link_callback=self.link_callback)
            return response
        except Exception as e:
            log_error(logger, e, '[%s] error generando reporte usuario=%s', __name__, request.user)
            messages.error(request, error_message(e))
        return HttpResponseRedirect(reverse_lazy('crud:reports'))


class SalesPeriodPdfView(BasePdfReport):
    """A. Ventas por período, con filtro de taller y desglose servicios / productos."""
    permission_required = 'view_sale'
    template_name = 'report/sales_period.html'

    def build_context(self, request, start, end):
        workshop = request.GET.get('workshop', 'all')
        # Tipo de venta: por defecto contado y crédito (sin anuladas); también solo contado, solo crédito o anuladas
        sale_type = request.GET.get('sale_type', 'all')
        sales = (Sale.objects.filter(datejoined__gte=start, datejoined__lte=end)
                 .select_related('client').prefetch_related('detsale_set').order_by('datejoined', 'id'))
        if sale_type == 'cash':
            sales = sales.filter(status=0)
        elif sale_type == 'credit':
            sales = sales.filter(status=1)
        elif sale_type == 'cancelled':
            sales = sales.filter(status=2)
        else:
            sale_type = 'all'
            sales = sales.exclude(status=2)
        if workshop == 'yes':
            sales = sales.filter(includes_workshop=True)
        elif workshop == 'no':
            sales = sales.filter(includes_workshop=False)
        elif workshop == 'cashea':
            sales = sales.filter(Q(cashea_percent__isnull=False) | Q(cuentaporcobrarcashea__isnull=False))
        else:
            workshop = 'all'

        sales = list(sales)
        cashea_ids = cashea_sale_ids(sales)
        zero = lambda: {'count': 0, 'services': Decimal('0'), 'products': Decimal('0'), 'discount': Decimal('0'), 'total': Decimal('0')}
        cashea_group = zero()
        rows = []
        groups = {True: {'count': 0, 'services': Decimal('0'), 'products': Decimal('0'), 'discount': Decimal('0'), 'total': Decimal('0')},
                  False: {'count': 0, 'services': Decimal('0'), 'products': Decimal('0'), 'discount': Decimal('0'), 'total': Decimal('0')}}
        totals = {'services': Decimal('0'), 'products': Decimal('0'), 'discount': Decimal('0'), 'total': Decimal('0')}
        for sale in sales:
            services = service_base(sale)
            lines = sum((d.total for d in sale.detsale_set.all()), Decimal('0'))
            products = lines - services
            is_cashea = sale.pk in cashea_ids
            rows.append({'sale': sale, 'services': services, 'products': products, 'cashea': is_cashea})
            g = groups[sale.includes_workshop]
            g['count'] += 1
            if is_cashea:
                cashea_group['count'] += 1
            for key, value in (('services', services), ('products', products), ('discount', sale.discount), ('total', sale.total)):
                g[key] += value
                totals[key] += value
                if is_cashea:
                    cashea_group[key] += value
        return {
            'rows': rows, 'totals': totals, 'count': len(rows), 'workshop': workshop, 'sale_type': sale_type,
            'with_workshop': groups[True], 'without_workshop': groups[False], 'with_cashea': cashea_group,
        }


class MechanicPayPdfView(BasePdfReport):
    """B. Pago a mecánicos: facturas donde trabajó cada uno y su % sobre los servicios de taller."""
    permission_required = 'view_sale'
    template_name = 'report/mechanic_pay.html'

    def dispatch(self, request, *args, **kwargs):
        # Los porcentajes de pago son datos de superusuario, igual que los empleados
        if not request.user.is_superuser:
            return HttpResponseRedirect(reverse_lazy('crud:dashboard'))
        return super().dispatch(request, *args, **kwargs)

    def build_context(self, request, start, end):
        links = (SaleMechanic.objects
                 .filter(sale__datejoined__gte=start, sale__datejoined__lte=end)
                 .exclude(sale__status=2)
                 .select_related('employee', 'sale__client', 'sale__vehicle')
                 .prefetch_related('sale__detsale_set')
                 .order_by('employee__names', 'sale__datejoined', 'sale__id'))
        employee_id = request.GET.get('employee', 'all')
        if employee_id != 'all':
            if not employee_id.isdigit():
                raise UserError('Mecánico inválido')
            links = links.filter(employee_id=employee_id)

        by_mechanic = {}
        flat = []
        for link in links:
            base = service_pay_base(link.sale)
            # Facturas de taller sin ningún producto de servicio no generan pago: no se listan
            if base == 0:
                continue
            entry = by_mechanic.setdefault(link.employee_id, {
                'employee': link.employee, 'rows': [], 'base': Decimal('0'), 'pay': Decimal('0'),
            })
            pay = (base * link.pay_percentage / Decimal('100')).quantize(CENT)
            row = {'employee': link.employee, 'sale': link.sale, 'base': base, 'percentage': link.pay_percentage, 'pay': pay}
            entry['rows'].append(row)
            flat.append(row)
            entry['base'] += base
            entry['pay'] += pay
        mechanics = list(by_mechanic.values())
        flat.sort(key=lambda r: (r['sale'].datejoined, r['sale'].id, r['employee'].names))
        return {
            'single': employee_id != 'all',
            'flat_rows': flat,
            'mechanics': mechanics,
            'total_base': sum((m['base'] for m in mechanics), Decimal('0')),
            'total_pay': sum((m['pay'] for m in mechanics), Decimal('0')),
        }
