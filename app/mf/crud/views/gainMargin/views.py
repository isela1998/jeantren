from django.http import JsonResponse, HttpResponse, HttpResponseRedirect, HttpRequest
from django.views.generic import TemplateView, ListView
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.db import transaction
import json
from decimal import Decimal

from mf.crud.mixins import IsSuperuserMixin, ValidatePermissionMixin
from django.contrib.auth.mixins import LoginRequiredMixin

from mf.crud.models import Product
from mf.crud.functions import *

import os
from django.template.loader import get_template
from django.contrib.staticfiles import finders
from django.conf import settings
from xhtml2pdf import pisa
from datetime import date

import logging
logger = logging.getLogger(__name__)

class GainMaginListView(LoginRequiredMixin, ValidatePermissionMixin, TemplateView):
    template_name = 'gainMargin/list.html'
    permission_required = 'view_product', 'add_product', 'change_product', 'delete_product'

    def dispatch(self, request, *args, **kwargs):
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        data = {}
        try:
            action = request.POST['action']
            if action == 'searchdata':
                data = []
                # Los servicios de taller no usan inventario: no entran en el margen de ganancias
                for i in (Product.objects.select_related('category', 'type_product').exclude(cost__lte=0.00)
                          .exclude(status=0).exclude(category__is_workshop_service=True)):
                    item = i.toJSON()
                    item['gainU'] = float(item['price_dl']) - float(item['cost'])
                    item['gain'] = (float(item['price_dl']) - float(item['cost'])) * float(item['quantity'])
                    if(i.quantity < 5):
                        css = 'badge badge-danger fill-available pointer-1'
                    else:
                        css = 'badge badge-success fill-available pointer-1'
                    item['css'] = css
                    data.append(item)
            else:
                data['error'] = "Ha ocurrido un error"
        except Exception as e:
            log_error(logger, e, '[%s] error en acción=%s usuario=%s', __name__, request.POST.get('action'), request.user)
            data = {'error': error_message(e)}
        return JsonResponse(data, safe=False)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['title'] = 'Margen de Ganancias'
        context['dl'] = get_dollar()
        context['data'] = getCompanyData()
        context['today'] = date.today()
        context['events'] = get_events_today()
        context['q_events'] = get_q_events_today()
        return context