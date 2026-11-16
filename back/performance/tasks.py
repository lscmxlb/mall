"""绩效 Celery 任务（M4-9）：每月计算指标达成与 SLA 符合率。"""
from celery import shared_task

from scheduling.tasks import TenantTask


@shared_task(base=TenantTask, name='performance.tasks.calc_performance')
def calc_performance(period=None, **kwargs):
    from .services import calc_sla_measures, compute_achievements, period_range

    import datetime as _dt

    if not period:
        period = _dt.date.today().strftime('%Y%m')
    period_range(period)
    achievements = compute_achievements(period)
    sla_count = calc_sla_measures(period)
    return {'period': period, 'achievements': achievements, 'sla_measures': sla_count}
