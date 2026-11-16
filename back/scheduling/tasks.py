"""Celery 任务（D30）。

TenantTask 强制租户上下文激活/复位（spec §13 风险 8：防上下文泄漏）；
task_run 以 (tenant, task, biz_type, biz_id, period) 幂等去重，超限置死信。
"""
import logging
from contextlib import contextmanager
from datetime import timedelta

from celery import Task, current_app, shared_task, signature
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .models import TaskRunLog

logger = logging.getLogger(__name__)

MAX_RETRIES = 3


class TenantTask(Task):
    """带 tenant_code 的任务在租户库上下文内执行，退出时复位连接。

    复用 tenants.services.tenant_db：它恢复到「进入前」的连接配置而非基础库，
    worker 复用进程时不会把上一个租户的库串给下一个任务。
    """

    abstract = True

    def __call__(self, *args, **kwargs):
        tenant_code = kwargs.get('tenant_code')
        if not tenant_code:
            return self.run(*args, **kwargs)

        from tenants.models import Tenant
        from tenants.services import tenant_db

        tenant = Tenant.objects.get(code=tenant_code)
        with tenant_db(tenant):
            return self.run(*args, **kwargs)


def _acquire_run(task_name, tenant_code, biz_type, biz_id, period, max_retries):
    """抢占幂等台账：返回 None 表示本次应跳过（已成功/正在跑/已死信/重试超限）。"""
    key = TaskRunLog.build_key(tenant_code, task_name, biz_type, biz_id, period)
    now = timezone.now()
    with transaction.atomic(using=settings.CONTROL_DB_ALIAS):
        log, created = TaskRunLog.objects.get_or_create(
            idempotency_key=key,
            defaults={
                'tenant_code': tenant_code, 'task_name': task_name,
                'biz_type': biz_type, 'biz_id': biz_id, 'period': period,
                'status': TaskRunLog.Status.RUNNING, 'started_at': now,
            },
        )
        if created:
            return log
        if log.status in (TaskRunLog.Status.SUCCESS, TaskRunLog.Status.RUNNING, TaskRunLog.Status.DEAD):
            return None
        if log.attempt >= max_retries:
            log.status = TaskRunLog.Status.DEAD
            log.finished_at = now
            log.save(update_fields=['status', 'finished_at'])
            logger.error('任务重试超限进入死信 task=%s key=%s attempt=%s', task_name, key, log.attempt)
            return None
        log.attempt += 1
        log.status = TaskRunLog.Status.RUNNING
        log.started_at = now
        log.error = ''
        log.save(update_fields=['attempt', 'status', 'started_at', 'error'])
        return log


def _finish_run(log, error=None):
    now = timezone.now()
    log.status = TaskRunLog.Status.FAILED if error else TaskRunLog.Status.SUCCESS
    log.error = (error or '')[:4000]
    log.finished_at = now
    if log.started_at:
        log.duration_seconds = round((now - log.started_at).total_seconds(), 3)
    log.save(update_fields=['status', 'error', 'finished_at', 'duration_seconds', 'output'])


@contextmanager
def task_run(task_name, tenant_code='', biz_type='', biz_id='', period='', max_retries=MAX_RETRIES):
    """幂等执行上下文：yield 台账记录，yield None 表示应跳过。

    任务体把结果写进 run.output，退出时统一落库；抛异常则记 failed 并向上抛（交给 Celery 重试）。
    """
    log = _acquire_run(task_name, tenant_code, biz_type, biz_id, period, max_retries)
    if log is None:
        yield None
        return
    try:
        yield log
    except Exception as exc:
        _finish_run(log, error=f'{type(exc).__name__}: {exc}')
        raise
    else:
        _finish_run(log)


@shared_task
def ping():
    """broker/worker 连通性探针。"""
    return 'pong'


@shared_task
def dispatch_tenant_task(task_name, **kwargs):
    """把租户平面任务按 active 租户扇出（每租户独立执行、独立重试、独立幂等）。"""
    if task_name not in current_app.tasks:
        raise ValueError(f'未注册的任务：{task_name}')

    from tenants.models import Tenant

    codes = list(
        Tenant.objects.filter(status=Tenant.Status.ACTIVE).values_list('code', flat=True)
    )
    for code in codes:
        signature(task_name, kwargs={'tenant_code': code, **kwargs}).apply_async()
    return {'task': task_name, 'dispatched': len(codes)}


def _expire_workflow_timeouts():
    from workflow.models import ApprovalLog, ApprovalNodeState, ApprovalRecord

    now = timezone.now()
    expired = 0
    records = (
        ApprovalRecord.objects
        .filter(status='pending', current_node__isnull=False)
        .select_related('current_node')
    )
    for record in records:
        days = record.current_node.timeout_days
        if not days:  # 0 = 不限时
            continue
        if record.updated_at + timedelta(days=days) >= now:
            continue
        record.status = 'expired'
        record.expired_at = now
        record.save(update_fields=['status', 'expired_at', 'updated_at'])
        ApprovalNodeState.objects.filter(
            record=record, status=ApprovalNodeState.Status.PENDING,
        ).update(
            status=ApprovalNodeState.Status.EXPIRED, completed_at=now,
        )
        ApprovalLog.objects.create(
            record=record, user=None, action='timeout',
            comment=f'节点「{record.current_node.name}」超时（{days} 天）自动过期',
        )
        expired += 1
    return expired


@shared_task(bind=True, base=TenantTask)
def workflow_remind_timeouts(self, tenant_code='', period=''):
    """审批催办（M4-4）：节点配置 remind_days，超期未处理记催办日志。"""
    from workflow.services import remind_timeouts

    period = period or timezone.localtime().strftime('%Y%m%d%H')
    with task_run(self.name, tenant_code=tenant_code, biz_type='workflow_remind', period=period) as run:
        if run is None:
            return {'skipped': True}
        count = remind_timeouts()
        run.output = f'催办审批 {count} 条'
        return {'reminded': count}


@shared_task(bind=True, base=TenantTask)
def workflow_expire_timeouts(self, tenant_code='', period=''):
    """审批超时过期（对标 Compiere WorkflowProcessor 超时催办）。"""
    period = period or timezone.localtime().strftime('%Y%m%d%H')
    with task_run(self.name, tenant_code=tenant_code, biz_type='workflow_timeout', period=period) as run:
        if run is None:
            return {'skipped': True}
        count = _expire_workflow_timeouts()
        run.output = f'过期审批 {count} 条'
        return {'expired': count}


@shared_task(bind=True, base=TenantTask)
def run_scheduled_task(self, log_id, tenant_code=''):
    """执行 tools.ScheduledTask 的一次手动触发，结果写回 TaskExecutionLog。

    目标任务用 signature.apply() 就地执行：手动触发要的是「这一次的结果」，
    再套一层异步只会让日志状态无从回填。
    """
    from tools.models import TaskExecutionLog

    log = TaskExecutionLog.objects.select_related('task').get(pk=log_id)
    task_path = log.task.celery_task
    finished = timezone.now()
    if task_path not in current_app.tasks:
        log.status = 'failed'
        log.error_message = f'未注册的 Celery 任务：{task_path or "（未配置）"}'
        log.end_time = finished
        log.save(update_fields=['status', 'error_message', 'end_time'])
        return {'error': log.error_message}

    result = signature(task_path).apply()
    log.end_time = timezone.now()
    log.duration_seconds = (log.end_time - log.start_time).total_seconds()
    if result.successful():
        log.status = 'success'
        log.output = f'{task_path} → {result.result}'
    else:
        log.status = 'failed'
        log.error_message = f'{task_path} → {result.result}'
    log.save(update_fields=['status', 'output', 'error_message', 'end_time', 'duration_seconds'])
    log.task.last_run = log.end_time
    log.task.save(update_fields=['last_run', 'updated_at'])
    return {'log_id': log.id, 'status': log.status}


@shared_task(bind=True)
def expire_subscriptions(self, period=''):
    """订阅到期（控制平面数据，无需租户上下文）。

    宽限期天数尚未拍板，当前口径：end_date 已过即置 expired，grace 状态留给人工置位。
    """
    from tenants.models import Subscription

    period = period or timezone.localdate().strftime('%Y%m%d')
    with task_run(self.name, biz_type='subscription_expiry', period=period) as run:
        if run is None:
            return {'skipped': True}
        count = Subscription.objects.filter(
            status__in=[Subscription.Status.ACTIVE, Subscription.Status.GRACE],
            end_date__lt=timezone.localdate(),
        ).update(status=Subscription.Status.EXPIRED)
        run.output = f'到期订阅 {count} 条'
        return {'expired': count}


@shared_task(bind=True, base=TenantTask)
def run_replenish(self, tenant_code='', period='', warehouse_id=None):
    """M2-5 补货计算：按 Replenish 规则计算净需求并刷新待处理建议。

    period 默认按日幂等；同一租户同一日只成功执行一次（重跑需换 period）。
    """
    from warehouse.services_docs import run_replenish as compute_replenish

    period = period or timezone.localdate().strftime('%Y%m%d')
    with task_run(
        self.name, tenant_code=tenant_code, biz_type='replenish', period=period,
    ) as run:
        if run is None:
            return {'skipped': True}
        warehouse = None
        if warehouse_id:
            from warehouse.models import Warehouse

            warehouse = Warehouse.objects.filter(pk=warehouse_id).first()
        suggestions = compute_replenish(warehouse=warehouse)
        run.output = f'补货建议 {len(suggestions)} 条'
        return {
            'count': len(suggestions),
            'suggestion_ids': [row.id for row in suggestions],
        }


@shared_task(bind=True, base=TenantTask)
def run_alerts(self, tenant_code='', period=''):
    """M4-13 告警巡检：执行全部启用规则，命中即生成/累加告警。

    period 取当前 10 分钟槽位，保证同一槽位重复投递只跑一次。
    """
    from alerting import services as alert_services

    now = timezone.localtime()
    period = period or now.strftime('%Y%m%d%H') + f'{now.minute // 10}'
    with task_run(
        self.name, tenant_code=tenant_code, biz_type='alert', period=period,
    ) as run:
        if run is None:
            return {'skipped': True}
        count = alert_services.run_all_rules()
        run.output = f'命中告警 {count} 条'
        return {'triggered': count}


@shared_task(bind=True, base=TenantTask)
def run_asset_depreciation(self, tenant_code='', period='', units_by_asset=None):
    """M4-3 月度资产折旧：生成并完成计提单（幂等：同期间已完成直接返回）。

    period 缺省取当前自然月（YYYYMM）；同一租户同一期间只成功执行一次。
    """
    from asset.services import run_monthly_depreciation

    period = period or timezone.localdate().strftime('%Y%m')
    with task_run(
        self.name, tenant_code=tenant_code, biz_type='asset_depreciation', period=period,
    ) as run:
        if run is None:
            return {'skipped': True}
        depreciation = run_monthly_depreciation(
            period, units_by_asset=units_by_asset or {},
        )
        run.output = f'计提单 {depreciation.code}：{depreciation.line_count} 项资产'
        return {
            'run_id': depreciation.id,
            'code': depreciation.code,
            'lines': depreciation.line_count,
            'total': str(depreciation.total_amount),
        }
