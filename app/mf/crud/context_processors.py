from datetime import date, timedelta

from django.conf import settings

from mf.crud.models import Credit

import logging
logger = logging.getLogger(__name__)

# Días a partir de los cuales (inclusive) una venta a crédito sin pagar aparece en la campana:
# con 1, aparece desde el día siguiente a la última venta a crédito
CREDIT_ALERT_DAYS = getattr(settings, 'CREDIT_ALERT_DAYS', 1)


def credit_alerts(request):
    """Clientes con deuda cuya última venta a crédito tiene CREDIT_ALERT_DAYS días o más.
    Alimenta la campana del encabezado."""
    user = getattr(request, 'user', None)
    if user is None or not user.is_authenticated or not user.has_perm('crud.view_credit'):
        return {}
    try:
        today = date.today()
        overdue = (Credit.objects.filter(totalDebt__gt=0, last_credit_date__lte=today - timedelta(days=CREDIT_ALERT_DAYS))
                   .select_related('client').order_by('last_credit_date', 'id'))
        rows = list(overdue)
        return {
            'credit_alerts': [
                {'name': c.client.names, 'date': c.last_credit_date, 'debt': c.totalDebt,
                 'days': (today - c.last_credit_date).days}
                for c in rows
            ],
            'credit_alerts_count': len(rows),
        }
    except Exception:
        logger.exception('[credit_alerts] error calculando las alertas de crédito')
        return {}
