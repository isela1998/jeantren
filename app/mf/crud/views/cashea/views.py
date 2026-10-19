## Cuentas por Cobrar Cashea. Una cuenta se crea automáticamente al facturar con
## Cashea (ver sale/views.py addSale / _cashea_payment); acá solo se listan,
## filtran y concilian en lotes (Cashea libera un lote cada 14-15 días).
import logging
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import transaction
from django.db.models import Prefetch, Sum
from django.http import JsonResponse
from django.views.generic import TemplateView

from mf.crud.functions import *
from mf.crud.mixins import ValidatePermissionMixin
from mf.crud.models import ConciliacionCashea, CuentaPorCobrarCashea, DetSale, Dolar, Method_pay

logger = logging.getLogger(__name__)

MAX_AMOUNT = Decimal('999999999999')
NOT_FOUND_MESSAGE = 'La cuenta no existe o no está pendiente.'


def _clean(value):
    return (value or '').strip()


def _to_int(raw, label):
    try:
        return int(raw)
    except (TypeError, ValueError):
        raise UserError(f'{label}: datos incompletos. Recargue la página e intente de nuevo.')


def _to_decimal(raw, label, min_value=Decimal('0'), places=2):
    raw = _clean(str(raw if raw is not None else ''))
    if ',' in raw:
        raise UserError(f'{label}: use punto (.) como separador decimal, no coma (,).')
    try:
        value = Decimal(raw)
    except InvalidOperation:
        raise UserError(f'{label}: debe ser un número válido.')
    if not value.is_finite():
        raise UserError(f'{label}: debe ser un número válido.')
    if value < min_value:
        raise UserError(f'{label}: no puede ser menor que {min_value}.')
    if value > MAX_AMOUNT:
        raise UserError(f'{label}: el valor es demasiado grande.')
    return value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def _get_rate():
    dolar = Dolar.objects.filter(pk=1).first()
    rate = dolar.dolar if dolar else Decimal('0')
    require_dollar_rate(rate)
    return rate


def _accounts_queryset():
    """Cuentas con las relaciones que usa toJSON() precargadas (evita consultas N+1)."""
    return CuentaPorCobrarCashea.objects.select_related(
        'venta__client', 'venta__method_pay', 'venta__method_pay1', 'venta__method_pay2', 'venta__vehicle', 'conciliacion'
    ).prefetch_related(
        Prefetch('venta__detsale_set', queryset=DetSale.objects.select_related('prod__category', 'prod__type_product')),
        'venta__sale_mechanics__employee',
    )


class CasheaListView(LoginRequiredMixin, ValidatePermissionMixin, TemplateView):
    template_name = 'cashea/list.html'
    permission_required = 'view_cuentaporcobrarcashea'

    ACTIONS = {
        'searchdata': ('_search_data', None),
        'resumen': ('_resumen', None),
        'searchconciliaciones': ('_search_conciliaciones', None),
        'detalleconciliacion': ('_detalle_conciliacion', None),
        'pendientesconciliar': ('_pendientes_conciliar', 'add_conciliacioncashea'),
        'conciliar': ('_conciliar', 'add_conciliacioncashea'),
        'anular': ('_anular_conciliacion', 'anular_conciliacion_cashea'),
    }

    def post(self, request, *args, **kwargs):
        data = {}
        try:
            action = request.POST.get('action', '')
            if action not in self.ACTIONS:
                raise UserError('Acción no válida.')
            method_name, perm = self.ACTIONS[action]
            if perm:
                require_perm(request.user, perm)
            data = getattr(self, method_name)(request)
        except Exception as e:
            log_error(logger, e, '[%s] error en acción=%s usuario=%s', __name__, request.POST.get('action'), request.user)
            data = {'error': error_message(e)}
        return JsonResponse(data, safe=False)

    # ------------------------------------------------------------------
    def _search_data(self, request):
        # La búsqueda por ID de transacción/factura la hace el buscador nativo
        # de DataTables sobre lo ya cargado (mismo patrón que el resto de
        # listados: fecha/estatus se filtran en el servidor, el texto libre no).
        p = request.POST
        estatus = _clean(p.get('estatus')) or 'pendiente'
        queryset = _accounts_queryset()
        if estatus != 'todos':
            queryset = queryset.filter(estatus=estatus)
        start = p.get('start')
        end = p.get('end')
        if start:
            queryset = queryset.filter(fecha_venta__gte=start)
        if end:
            queryset = queryset.filter(fecha_venta__lte=end)
        return [c.toJSON() for c in queryset.order_by('-id')]

    def _resumen(self, request):
        pendientes = CuentaPorCobrarCashea.objects.filter(estatus='pendiente')
        total_pendiente = pendientes.aggregate(total=Sum('monto_financiado'))['total'] or 0

        p = request.POST
        conciliados = CuentaPorCobrarCashea.objects.filter(estatus='conciliado')
        start, end = p.get('start'), p.get('end')
        if start:
            conciliados = conciliados.filter(conciliacion__fecha_deposito__gte=start)
        if end:
            conciliados = conciliados.filter(conciliacion__fecha_deposito__lte=end)
        total_conciliado = conciliados.aggregate(total=Sum('monto_financiado'))['total'] or 0

        return {
            'total_pendiente': float(total_pendiente),
            'cantidad_pendiente': pendientes.count(),
            'total_conciliado_periodo': float(total_conciliado),
        }

    def _search_conciliaciones(self, request):
        queryset = ConciliacionCashea.objects.select_related('metodo_pago', 'usuario')
        return [c.toJSON() for c in queryset.order_by('-id')]

    def _detalle_conciliacion(self, request):
        conciliacion_id = _to_int(request.POST.get('id'), 'Conciliación')
        cuentas = _accounts_queryset().filter(conciliacion_id=conciliacion_id)
        if not cuentas.exists():
            raise UserError(NOT_FOUND_MESSAGE)
        return [c.toJSON() for c in cuentas]

    def _pendientes_conciliar(self, request):
        queryset = _accounts_queryset().filter(estatus='pendiente')
        return [c.toJSON() for c in queryset.order_by('-id')]

    def _lock_pendientes(self, ids):
        """
        Bloquea las cuentas seleccionadas (SELECT FOR UPDATE) y NO usa
        'select_related' hacia 'conciliacion': un JOIN hacia el lado nullable de
        una FK (LEFT JOIN) no se puede combinar con SELECT FOR UPDATE en PostgreSQL.
        """
        cuentas = list(CuentaPorCobrarCashea.objects.select_for_update().filter(pk__in=ids, estatus='pendiente'))
        if len(cuentas) != len(set(ids)):
            raise UserError(
                'Alguna de las cuentas seleccionadas ya no está pendiente o no existe. '
                'Actualice la lista e intente de nuevo.'
            )
        return cuentas

    def _conciliar(self, request):
        p = request.POST
        ids = [_to_int(i, 'Cuenta') for i in (p.getlist('cuentas') or p.getlist('cuentas[]'))]
        if not ids:
            raise UserError('Debe seleccionar al menos una cuenta.')

        fecha_deposito = _clean(p.get('fecha_deposito'))
        if not fecha_deposito:
            raise UserError('Debe indicar la fecha de depósito.')
        try:
            method = Method_pay.objects.get(pk=_to_int(p.get('metodo_pago'), 'Método de pago'))
        except Method_pay.DoesNotExist:
            raise UserError('Método de pago inválido.')
        if method.es_cashea:
            raise UserError('El método de pago de la liquidación no puede ser el propio Cashea.')

        moneda = _clean(p.get('moneda')) or '$'
        if moneda not in ('$', 'Bs'):
            raise UserError('Moneda inválida.')
        monto_recibido = _to_decimal(p.get('monto_recibido'), 'Monto recibido', min_value=Decimal('0.01'))
        confirm_exceso = _clean(p.get('confirm_exceso')) == '1'

        if moneda == 'Bs':
            tasa = _to_decimal(p.get('tasa_cambio'), 'Tasa de cambio', min_value=Decimal('0.01'))
            monto_recibido_usd = (monto_recibido / tasa).quantize(Decimal('0.01'))
            monto_recibido_bs = monto_recibido
        else:
            tasa = _get_rate()
            monto_recibido_usd = monto_recibido
            monto_recibido_bs = (monto_recibido * tasa).quantize(Decimal('0.01'))

        with transaction.atomic():
            cuentas = self._lock_pendientes(ids)
            # Recalculado en el servidor: nunca se confía en el total que ya
            # sumó el JS en el navegador.
            total_seleccionado = sum((c.monto_financiado for c in cuentas), Decimal('0'))

            if monto_recibido_usd > total_seleccionado and not confirm_exceso:
                raise UserError(
                    f'El monto recibido ({monto_recibido_usd:.2f} $) es MAYOR que el total seleccionado '
                    f'({total_seleccionado:.2f} $). Si esto es correcto, confirme para continuar.'
                )

            comision = (total_seleccionado - monto_recibido_usd).quantize(Decimal('0.01'))
            porcentaje = ((comision / total_seleccionado) * 100).quantize(Decimal('0.01')) \
                if total_seleccionado > 0 else Decimal('0.00')

            conciliacion = ConciliacionCashea.objects.create(
                fecha_deposito=fecha_deposito,
                monto_total_seleccionado=total_seleccionado,
                moneda=moneda,
                tasa_cambio=tasa,
                monto_recibido=monto_recibido,
                monto_recibido_usd=monto_recibido_usd,
                monto_recibido_bs=monto_recibido_bs,
                comision=comision,
                porcentaje_comision=porcentaje,
                metodo_pago=method,
                referencia=_clean(p.get('referencia')),
                observaciones=_clean(p.get('observaciones')),
                usuario=request.user,
            )
            for cuenta in cuentas:
                cuenta.estatus = 'conciliado'
                cuenta.conciliacion = conciliacion
                cuenta.save(update_fields=['estatus', 'conciliacion'])

        logger.info('[cashea.conciliar] OK conciliacion=%s cuentas=%s usuario=%s', conciliacion.id, len(cuentas), request.user)
        return {'id': conciliacion.id}

    def _anular_conciliacion(self, request):
        conciliacion_id = _to_int(request.POST.get('id'), 'Conciliación')
        with transaction.atomic():
            try:
                conciliacion = ConciliacionCashea.objects.select_for_update().get(pk=conciliacion_id)
            except ConciliacionCashea.DoesNotExist:
                raise UserError('La conciliación no existe.')
            if conciliacion.estatus == 'anulada':
                raise UserError('Esta conciliación ya fue anulada.')
            conciliacion.estatus = 'anulada'
            conciliacion.save(update_fields=['estatus'])
            (CuentaPorCobrarCashea.objects
             .filter(conciliacion=conciliacion)
             .update(estatus='pendiente', conciliacion=None))
        logger.info('[cashea.anular] OK conciliacion=%s usuario=%s', conciliacion_id, request.user)
        return {}

    # ------------------------------------------------------------------
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['title'] = 'Cuentas por Cobrar Cashea'
        # El método de liquidación no puede ser el propio Cashea.
        context['methods'] = [m.toJSON() for m in Method_pay.objects.exclude(pk=1).exclude(es_cashea=True)]
        context['data'] = getCompanyData()
        context['today'] = date.today()
        context['dl'] = get_dollar()
        context['events'] = get_events_today()
        context['q_events'] = get_q_events_today()
        return context
