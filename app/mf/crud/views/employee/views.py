from decimal import Decimal, InvalidOperation

from django.views.generic import TemplateView
from django.http import JsonResponse
from django.urls import reverse_lazy
from django.db import transaction
from django.db.models import ProtectedError

from django.contrib.auth.mixins import LoginRequiredMixin
from mf.crud.mixins import IsSuperuserMixin

from mf.crud.models import Employee, Position
from mf.crud.forms import EmployeeForm
from mf.crud.functions import *

import logging
logger = logging.getLogger(__name__)

def _fill_employee(e, post):
    """Valida los datos del formulario y los copia al empleado."""
    names = post.get('names', '').strip()
    ci = post.get('ci', '').strip()
    if not names:
        raise UserError('Debe indicar el nombre del empleado.')
    if not ci:
        raise UserError('Debe indicar la cédula del empleado.')
    try:
        position = Position.objects.get(pk=post['position'])
    except (Position.DoesNotExist, ValueError, KeyError):
        raise UserError('Debe seleccionar un cargo válido.')
    try:
        percentage = Decimal(post.get('pay_percentage') or '0')
    except InvalidOperation:
        raise UserError('El porcentaje de pago debe ser un número válido.')
    if not percentage.is_finite() or percentage < 0 or percentage > 100:
        raise UserError('El porcentaje de pago debe estar entre 0 y 100.')
    e.names = names
    e.ci = ci
    e.phone = post.get('phone', '').strip()
    e.position = position
    e.pay_percentage = percentage.quantize(Decimal('0.01'))
    e.is_active = post.get('is_active') in ('on', 'true', '1')

class EmployeeListView(LoginRequiredMixin, IsSuperuserMixin, TemplateView):
    template_name = 'employee/list.html'

    def post(self, request, *args, **kwargs):
        data = {}
        db = 'default'
        try:
            action = request.POST['action']
            if action == 'searchdata':
                data = []
                for i in Employee.objects.using(db).select_related('position').all():
                    data.append(i.toJSON())
            elif action == 'add':
                with transaction.atomic():
                    e = Employee()
                    _fill_employee(e, request.POST)
                    e.save()
            elif action == 'edit':
                with transaction.atomic():
                    e = Employee.objects.using(db).select_for_update().get(pk=request.POST['id'])
                    _fill_employee(e, request.POST)
                    e.save()
            elif action == 'delete':
                try:
                    with transaction.atomic():
                        Employee.objects.using(db).get(pk=request.POST['id']).delete()
                except ProtectedError:
                    raise UserError('No se puede eliminar el empleado porque tiene registros asociados. Desactívelo en su lugar.')
            else:
                data['error'] = 'Ha ocurrido un error'
        except Exception as e:
            log_error(logger, e, '[%s] error en acción=%s usuario=%s', __name__, request.POST.get('action'), request.user)
            data = {'error': error_message(e)}
        return JsonResponse(data, safe=False)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['data'] = getCompanyData()
        context['list_url'] = reverse_lazy('crud:employee_list')
        context['title'] = 'Listado de Empleados'
        context['dl'] = get_dollar()
        context['today'] = date.today()
        context['events'] = get_events_today()
        context['q_events'] = get_q_events_today()
        context['form'] = EmployeeForm()
        return context
