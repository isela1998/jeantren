from django.http import JsonResponse
from django.urls import reverse_lazy
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt
from django.views.generic import TemplateView
from django.db import transaction

from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from mf.crud.mixins import IsSuperuserMixin, ValidatePermissionMixin

from mf.crud.models import Client, Vehicle
from mf.crud.forms import ClientForm, VehicleForm
from mf.crud.functions import *

import logging
logger = logging.getLogger(__name__)

class ClientView(LoginRequiredMixin, ValidatePermissionMixin, TemplateView):
    template_name = 'client/list.html'
    permission_required = 'view_client'

    def dispatch(self, request, *args, **kwargs):
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        data = {}
        db = 'default'
        try:
            # sede = request.POST['sede']
            action = request.POST['action']
            if action == 'searchdata':
                data = []
                for i in Client.objects.using(db).all():
                    data.append(i.toJSON())
            elif action == 'add':
                perms = ['add_client',]
                group = request.user.groups.first()
                authorized = ValidatePermissions(perms, group)
                if(authorized == False):
                    data['error'] = 'Disculpe, usted no tiene permisos para ejecutar esta acción'
                elif(authorized == True):
                    with transaction.atomic():
                        cli = Client()
                        cli.names = request.POST['names']
                        cli.identity = request.POST['identity']
                        cli.ci = request.POST['ci']
                        cli.address = request.POST['address']
                        cli.contact = request.POST['contact']
                        cli.save()
            elif action == 'edit':
                perms = ['change_client',]
                group = request.user.groups.first()
                authorized = ValidatePermissions(perms, group)
                if(authorized == False):
                    data['error'] = 'Disculpe, usted no tiene permisos para ejecutar esta acción'
                elif(authorized == True):
                    with transaction.atomic():
                        client = Client.objects.get(pk=request.POST['id'])
                        client.names = request.POST['names']
                        client.identity = request.POST['identity']
                        client.ci = request.POST['ci']
                        client.address = request.POST['address']
                        client.contact = request.POST['contact']
                        client.save()
            elif action == 'vehicles':
                client = Client.objects.get(pk=request.POST['client_id'])
                data = [v.toJSON() for v in client.vehicles.all().order_by('id')]
            elif action == 'findvehicle':
                plate = normalize_plate(request.POST.get('plate'))
                vehicle = Vehicle.objects.filter(plate=plate).first() if plate else None
                data = {'found': vehicle is not None}
                if vehicle is not None:
                    data['vehicle'] = vehicle.toJSON()
                    data['associated'] = vehicle.clients.filter(pk=request.POST['client_id']).exists()
            elif action == 'addvehicle':
                require_perm(request.user, 'change_client')
                with transaction.atomic():
                    client = Client.objects.get(pk=request.POST['client_id'])
                    vehicle, created = associate_vehicle(client, request.POST)
                data = {'id': vehicle.id, 'created': created}
            elif action == 'editvehicle':
                require_perm(request.user, 'change_client')
                with transaction.atomic():
                    vehicle = Vehicle.objects.select_for_update().get(pk=request.POST['vehicle_id'])
                    plate = normalize_plate(request.POST.get('plate'))
                    brand = (request.POST.get('brand') or '').strip()
                    model = (request.POST.get('model') or '').strip()
                    if not plate or not brand or not model:
                        raise UserError('Debe indicar la placa, la marca y el modelo del vehículo.')
                    if Vehicle.objects.filter(plate=plate).exclude(pk=vehicle.pk).exists():
                        raise UserError('Ya existe otro vehículo con esa placa.')
                    vehicle.plate = plate
                    vehicle.brand = brand
                    vehicle.model = model
                    vehicle.features = (request.POST.get('features') or '').strip()
                    vehicle.save()
            elif action == 'removevehicle':
                require_perm(request.user, 'change_client')
                client = Client.objects.get(pk=request.POST['client_id'])
                client.vehicles.remove(Vehicle.objects.get(pk=request.POST['vehicle_id']))
            elif action == 'delete':
                perms = ['delete_client',]
                group = request.user.groups.first()
                authorized = ValidatePermissions(perms, group)
                if(authorized == False):
                    data['error'] = 'Disculpe, usted no tiene permisos para ejecutar esta acción'
                elif(authorized == True):
                    Client.objects.using('default').get(pk=request.POST['id']).delete()
            else:
                data['error'] = 'Ha ocurrido un error'
        except Exception as e:
            log_error(logger, e, '[%s] error en acción=%s usuario=%s', __name__, request.POST.get('action'), request.user)
            data['error'] = error_message(e)
        return JsonResponse(data, safe=False)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['title'] = 'Listado de Clientes'
        context['list_url'] = reverse_lazy('crud:client')
        context['dl'] = get_dollar()
        context['form'] = ClientForm()
        context['formVehicle'] = VehicleForm()
        context['data'] = getCompanyData()
        context['today'] = date.today()
        context['events'] = get_events_today()
        context['q_events'] = get_q_events_today()
        return context
