"""Celery 应用实例（D30）。

worker 启动：celery -A scheduling worker -l info
beat  启动：celery -A scheduling beat -l info
"""
import os

from celery import Celery
from celery.schedules import crontab

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'django_project.settings')

app = Celery('mall')
app.config_from_object('django.conf:settings', namespace='CELERY')
app.autodiscover_tasks()

# 只登记已落地的任务。spec §4.2 其余 beat 项随所属里程碑接入：
# run_dunning（M1）、warehouse.run_replenish（M2）、request.process_escalation /
# performance.calc_sla / production.run_mrp（M4）、scheduling.run_alerts（M4 告警域）。
app.conf.beat_schedule = {
    'workflow-expire-timeouts': {
        'task': 'scheduling.tasks.dispatch_tenant_task',
        'schedule': crontab(minute=0),
        'args': ('scheduling.tasks.workflow_expire_timeouts',),
    },
    'workflow-remind-timeouts': {
        'task': 'scheduling.tasks.dispatch_tenant_task',
        'schedule': crontab(hour=9, minute=0),
        'args': ('scheduling.tasks.workflow_remind_timeouts',),
    },
    'asset-monthly-depreciation': {
        'task': 'scheduling.tasks.dispatch_tenant_task',
        'schedule': crontab(day_of_month='1', hour=1, minute=0),
        'args': ('scheduling.tasks.run_asset_depreciation',),
    },
    'accounting-post-pending': {
        'task': 'scheduling.tasks.dispatch_tenant_task',
        'schedule': crontab(minute='*/10'),
        'args': ('accounting.tasks.post_pending',),
    },
    'finance-order-post-pending': {
        'task': 'scheduling.tasks.dispatch_tenant_task',
        'schedule': crontab(minute='*/10'),
        'args': ('finance.tasks.post_pending_orders',),
    },
    'warehouse-run-replenish': {
        'task': 'scheduling.tasks.dispatch_tenant_task',
        'schedule': crontab(hour=3, minute=30),
        'args': ('scheduling.tasks.run_replenish',),
    },
    'tenants-expire-subscriptions': {
        'task': 'scheduling.tasks.expire_subscriptions',
        'schedule': crontab(hour=2, minute=0),
    },
    'sales-subscription-billing': {
        'task': 'scheduling.tasks.dispatch_tenant_task',
        'schedule': crontab(hour=6, minute=15),
        'args': ('sales.tasks.run_subscription_billing',),
    },
    'sales-subscription-reminders': {
        'task': 'scheduling.tasks.dispatch_tenant_task',
        'schedule': crontab(hour=8, minute=0),
        'args': ('sales.tasks.run_subscription_reminders',),
    },
    'sales-subscription-expire': {
        'task': 'scheduling.tasks.dispatch_tenant_task',
        'schedule': crontab(hour=2, minute=30),
        'args': ('sales.tasks.run_subscription_expire',),
    },
    'sales-invoice-schedule-due': {
        'task': 'scheduling.tasks.dispatch_tenant_task',
        'schedule': crontab(hour=7, minute=0),
        'args': ('sales.tasks.run_invoice_schedules',),
    },
    'request-process-escalation': {
        'task': 'scheduling.tasks.dispatch_tenant_task',
        'schedule': crontab(minute='*/30'),
        'args': ('request.tasks.process_escalation',),
    },
    'performance-monthly': {
        'task': 'scheduling.tasks.dispatch_tenant_task',
        'schedule': crontab(hour=1, minute=10, day_of_month='1'),
        'args': ('performance.tasks.calc_performance',),
    },
    'scheduling-run-alerts': {
        'task': 'scheduling.tasks.dispatch_tenant_task',
        'schedule': crontab(minute='*/10'),
        'args': ('scheduling.tasks.run_alerts',),
    },
}
