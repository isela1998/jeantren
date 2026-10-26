from datetime import date, timedelta

from django.conf import settings

from mf.crud.models import Credit

import logging
logger = logging.getLogger(__name__)

# Días a partir de los cuales una venta a crédito sin pagar aparece en la campana
CREDIT_ALERT_DAYS = getattr(settings, 'CREDIT_ALERT_DAYS', 2)
CREDIT_ALERT_LIMIT = 10


def credit_alerts(request):
    """Clientes con deuda cuya última venta a crédito tiene más de CREDIT_ALERT_DAYS días.
    Alimenta la campana del encabezado."""
    user = getattr(request, 'user', None)
    if user is None or not user.is_authenticated or not user.has_perm('crud.view_credit'):
        return {}
    try:
        today = date.today()
        overdue = (Credit.objects.filter(totalDebt__gt=0, last_credit_date__lt=today - timedelta(days=CREDIT_ALERT_DAYS))
                   .select_related('client').order_by('last_credit_date', 'id'))
        rows = list(overdue)
        return {
            'credit_alerts': [
                {'name': c.client.names, 'date': c.last_credit_date, 'debt': c.totalDebt,
                 'days': (today - c.last_credit_date).days}
                for c in rows[:CREDIT_ALERT_LIMIT]
            ],
            'credit_alerts_count': len(rows),
            'credit_alerts_extra': max(len(rows) - CREDIT_ALERT_LIMIT, 0),
            'credit_alerts_total': sum((c.totalDebt for c in rows), 0),
            'credit_alert_days': CREDIT_ALERT_DAYS,
        }
    except Exception:
        logger.exception('[credit_alerts] error calculando las alertas de crédito')
        return {}
