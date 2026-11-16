"""工单 Celery 任务（M4-8）：SLA 超时扫描升级。"""
from celery import shared_task

from scheduling.tasks import TenantTask


@shared_task(base=TenantTask, name='request.tasks.process_escalation')
def process_escalation(**kwargs):
    from .services import process_escalations

    return process_escalations()
