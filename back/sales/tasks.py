"""M3-7 订阅定时任务：到期计费、临期提醒、结束到期。

按租户扇出（`scheduling.tasks.dispatch_tenant_task`），每租户独立幂等；
与 `scheduling.tasks.expire_subscriptions`（SaaS 租户订阅）任务名/台账均独立。
"""
from celery import shared_task
from django.utils import timezone

from scheduling.tasks import TenantTask, task_run


@shared_task(bind=True, base=TenantTask)
def run_subscription_billing(self, tenant_code='', period=''):
    """自动续费订阅逐期开票（含停机期间的补计费）。"""
    from .subscription_services import bill_due_subscriptions

    period = period or timezone.localdate().strftime('%Y%m%d')
    with task_run(
        self.name, tenant_code=tenant_code,
        biz_type='sales_subscription_billing', period=period,
    ) as run:
        if run is None:
            return {'skipped': True}
        result = bill_due_subscriptions()
        run.output = f"订阅计费 {result['billed']} 期，失败 {len(result['errors'])} 条"
        return result


@shared_task(bind=True, base=TenantTask)
def run_subscription_reminders(self, tenant_code='', period=''):
    """下次计费日 7 天内且当日未提醒的订阅打标记。"""
    from .subscription_services import send_due_reminders

    period = period or timezone.localdate().strftime('%Y%m%d')
    with task_run(
        self.name, tenant_code=tenant_code,
        biz_type='sales_subscription_reminder', period=period,
    ) as run:
        if run is None:
            return {'skipped': True}
        reminded = send_due_reminders()
        run.output = f'订阅计费提醒 {len(reminded)} 条'
        return {'reminded': len(reminded), 'subscription_ids': reminded}


@shared_task(bind=True, base=TenantTask)
def run_subscription_expire(self, tenant_code='', period=''):
    """结束日期已过的生效订阅置为已到期。"""
    from .subscription_services import expire_subscriptions

    period = period or timezone.localdate().strftime('%Y%m%d')
    with task_run(
        self.name, tenant_code=tenant_code,
        biz_type='sales_subscription_expiry', period=period,
    ) as run:
        if run is None:
            return {'skipped': True}
        count = expire_subscriptions()
        run.output = f'订阅到期 {count} 条'
        return {'expired': count}

@shared_task(bind=True, base=TenantTask)
def run_invoice_schedules(self, tenant_code='', period=''):
    """分期开票计划到期自动开票（M3 遗留第 4 项补强）。"""
    from .services import generate_due_scheduled_invoices

    period = period or timezone.localdate().strftime('%Y%m%d')
    with task_run(
        self.name, tenant_code=tenant_code,
        biz_type='sales_invoice_schedule', period=period,
    ) as run:
        if run is None:
            return {'skipped': True}
        result = generate_due_scheduled_invoices()
        run.output = (
            f"开票计划：出票 {result['generated']} 张，"
            f"待交付 {result['blocked']} 期，失败 {result['failed']} 期"
        )
        return result
