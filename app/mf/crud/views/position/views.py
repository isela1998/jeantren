from django.views.generic import TemplateView
from django.http import JsonResponse
from django.urls import reverse_lazy
from django.db import transaction
from django.db.models import ProtectedError

from django.contrib.auth.mixins import LoginRequiredMixin
from mf.crud.mixins import IsSuperuserMixin

from mf.crud.models import Position
from mf.crud.forms import PositionForm
from mf.crud.functions import *

import logging
logger = logging.getLogger(__name__)

class PositionListView(LoginRequiredMixin, IsSuperuserMixin, TemplateView):
    template_name = 'position/list.html'

    def post(self, request, *args, **kwargs):
        data = {}
        db = 'default'
        try:
            action = request.POST['action']
            if action == 'searchdata':
                data = []
                for i in Position.objects.using(db).all():
                    data.append(i.toJSON())
            elif action == 'add':
                name = request.POST.get('name', '').strip()
                if not name:
                    raise UserError('Debe indicar el nombre del cargo.')
                with transaction.atomic():
                    p = Position()
                    p.name = name
                    p.works_in_workshop = request.POST.get('works_in_workshop') in ('on', 'true', '1')
                    p.save()
            elif action == 'edit':
                name = request.POST.get('name', '').strip()
                if not name:
                    raise UserError('Debe indicar el nombre del cargo.')
                with transaction.atomic():
                    p = Position.objects.using(db).select_for_update().get(pk=request.POST['id'])
                    p.name = name
                    p.works_in_workshop = request.POST.get('works_in_workshop') in ('on', 'true', '1')
                    p.save()
            elif action == 'delete':
                try:
                    with transaction.atomic():
                        Position.objects.using(db).get(pk=request.POST['id']).delete()
                except ProtectedError:
                    raise UserError('No se puede eliminar el cargo porque tiene empleados asignados.')
            else:
                data['error'] = 'Ha ocurrido un error'
        except Exception as e:
            log_error(logger, e, '[%s] error en acción=%s usuario=%s', __name__, request.POST.get('action'), request.user)
            data = {'error': error_message(e)}
        return JsonResponse(data, safe=False)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['data'] = getCompanyData()
        context['list_url'] = reverse_lazy('crud:position_list')
        context['title'] = 'Listado de Cargos'
        context['dl'] = get_dollar()
        context['today'] = date.today()
        context['events'] = get_events_today()
        context['q_events'] = get_q_events_today()
        context['form'] = PositionForm()
        return context
