"""Celery 骨架：幂等台账、死信、租户上下文、beat 任务体（D30，spec §4.2）。"""
from datetime import timedelta
from unittest.mock import patch

from django.contrib.contenttypes.models import ContentType
from django.test import TestCase
from django.utils import timezone

from scheduling.models import TaskRunLog
from scheduling.tasks import (
    dispatch_tenant_task,
    expire_subscriptions,
    run_scheduled_task,
    task_run,
    workflow_expire_timeouts,
)


class IdempotencyKeyTest(TestCase):
    databases = {'default', 'control'}

    def test_key_is_stable_and_scoped(self):
        base = TaskRunLog.build_key('acme', 'scheduling.ping', 'order', '1', '20261115')
        self.assertEqual(len(base), 64)
        self.assertEqual(base, TaskRunLog.build_key('acme', 'scheduling.ping', 'order', '1', '20261115'))
        for variant in [
            TaskRunLog.build_key('demo', 'scheduling.ping', 'order', '1', '20261115'),
            TaskRunLog.build_key('acme', 'scheduling.other', 'order', '1', '20261115'),
            TaskRunLog.build_key('acme', 'scheduling.ping', 'order', '2', '20261115'),
            TaskRunLog.build_key('acme', 'scheduling.ping', 'order', '1', '20261116'),
        ]:
            self.assertNotEqual(base, variant)


class TaskRunTest(TestCase):
    databases = {'default', 'control'}

    def test_success_records_output_and_duration(self):
        with task_run('t.ok', tenant_code='acme', biz_type='order', biz_id='1', period='p1') as run:
            run.output = '完成 3 条'
        log = TaskRunLog.objects.get(task_name='t.ok')
        self.assertEqual(log.status, TaskRunLog.Status.SUCCESS)
        self.assertEqual(log.output, '完成 3 条')
        self.assertEqual(log.attempt, 1)
        self.assertIsNotNone(log.finished_at)
        self.assertIsNotNone(log.duration_seconds)

    def test_second_run_with_same_key_is_skipped(self):
        with task_run('t.dup', period='p1') as run:
            self.assertIsNotNone(run)
        with task_run('t.dup', period='p1') as run:
            self.assertIsNone(run)
        self.assertEqual(TaskRunLog.objects.filter(task_name='t.dup').count(), 1)

    def test_different_period_runs_again(self):
        with task_run('t.period', period='p1') as run:
            self.assertIsNotNone(run)
        with task_run('t.period', period='p2') as run:
            self.assertIsNotNone(run)
        self.assertEqual(TaskRunLog.objects.filter(task_name='t.period').count(), 2)

    def test_failure_marks_failed_and_reraises(self):
        with self.assertRaises(ValueError):
            with task_run('t.boom', period='p1'):
                raise ValueError('炸了')
        log = TaskRunLog.objects.get(task_name='t.boom')
        self.assertEqual(log.status, TaskRunLog.Status.FAILED)
        self.assertIn('ValueError: 炸了', log.error)

    def test_retry_increments_attempt_then_dead_letters(self):
        for expected_attempt in (1, 2):
            with self.assertRaises(ValueError):
                with task_run('t.retry', period='p1', max_retries=2):
                    raise ValueError('再来')
            self.assertEqual(TaskRunLog.objects.get(task_name='t.retry').attempt, expected_attempt)
        with task_run('t.retry', period='p1', max_retries=2) as run:
            self.assertIsNone(run)
        log = TaskRunLog.objects.get(task_name='t.retry')
        self.assertEqual(log.status, TaskRunLog.Status.DEAD)

    def test_running_log_blocks_concurrent_run(self):
        with task_run('t.running', period='p1'):
            with task_run('t.running', period='p1') as inner:
                self.assertIsNone(inner)


class TenantTaskTest(TestCase):
    databases = {'default', 'control'}

    def setUp(self):
        from tenants.models import Tenant

        self.tenant = Tenant.objects.create(
            code='acme', name='Acme', db_name='db_tenant_acme.sqlite3', status=Tenant.Status.ACTIVE,
        )

    def test_tenant_code_activates_tenant_context(self):
        with patch('tenants.services.tenant_db') as ctx:
            workflow_expire_timeouts(tenant_code='acme', period='2026111500')
        ctx.assert_called_once_with(self.tenant)

    def test_no_tenant_code_runs_on_current_connection(self):
        with patch('tenants.services.tenant_db') as ctx:
            result = workflow_expire_timeouts(period='2026111501')
        ctx.assert_not_called()
        self.assertEqual(result, {'expired': 0})

    def test_dispatch_fans_out_to_active_tenants_only(self):
        from tenants.models import Tenant

        Tenant.objects.create(code='demo', name='Demo', db_name='db_tenant_demo.sqlite3',
                              status=Tenant.Status.ACTIVE)
        Tenant.objects.create(code='off', name='Off', db_name='db_tenant_off.sqlite3',
                              status=Tenant.Status.SUSPENDED)
        with patch('tenants.services.tenant_db'):
            result = dispatch_tenant_task('scheduling.tasks.workflow_expire_timeouts', period='2026111502')
        self.assertEqual(result['dispatched'], 2)
        self.assertEqual(
            TaskRunLog.objects.filter(task_name='scheduling.tasks.workflow_expire_timeouts').count(), 2,
        )

    def test_dispatch_rejects_unregistered_task(self):
        with self.assertRaises(ValueError):
            dispatch_tenant_task('scheduling.not_a_task')


class WorkflowTimeoutTest(TestCase):
    databases = {'default', 'control'}

    def make_record(self, timeout_days, age_days):
        from orders.models import Order
        from workflow.models import ApprovalFlow, ApprovalNode, ApprovalRecord

        flow = ApprovalFlow.objects.create(name='超时流程')
        node = ApprovalNode.objects.create(
            flow=flow, name='主管审批', order=1, node_type='user', timeout_days=timeout_days,
        )
        record = ApprovalRecord.objects.create(
            flow=flow, content_type=ContentType.objects.get_for_model(Order),
            object_id=1, doc_type='order', status='pending', current_node=node,
        )
        ApprovalRecord.objects.filter(pk=record.pk).update(
            updated_at=timezone.now() - timedelta(days=age_days),
        )
        return record

    def test_expired_record_gets_timeout_log(self):
        from workflow.models import ApprovalLog

        record = self.make_record(timeout_days=1, age_days=3)
        result = workflow_expire_timeouts(period='2026111503')
        self.assertEqual(result, {'expired': 1})
        record.refresh_from_db()
        self.assertEqual(record.status, 'expired')
        self.assertIsNotNone(record.expired_at)
        self.assertTrue(ApprovalLog.objects.filter(record=record, action='timeout').exists())

    def test_zero_timeout_means_no_limit(self):
        record = self.make_record(timeout_days=0, age_days=30)
        self.assertEqual(workflow_expire_timeouts(period='2026111504'), {'expired': 0})
        record.refresh_from_db()
        self.assertEqual(record.status, 'pending')

    def test_within_timeout_not_expired(self):
        record = self.make_record(timeout_days=5, age_days=1)
        self.assertEqual(workflow_expire_timeouts(period='2026111505'), {'expired': 0})
        record.refresh_from_db()
        self.assertEqual(record.status, 'pending')


class SubscriptionExpiryTest(TestCase):
    databases = {'default', 'control'}

    def make_subscription(self, status, end_offset_days):
        from tenants.models import Subscription, Tenant

        tenant, _ = Tenant.objects.get_or_create(
            code='acme', defaults={'name': 'Acme', 'db_name': 'db_tenant_acme.sqlite3'},
        )
        return Subscription.objects.create(
            tenant=tenant, domain='acme.example.com',
            start_date=timezone.localdate() - timedelta(days=365),
            end_date=timezone.localdate() + timedelta(days=end_offset_days),
            status=status,
        )

    def test_past_end_date_expires_active_and_grace(self):
        from tenants.models import Subscription

        active = self.make_subscription(Subscription.Status.ACTIVE, -1)
        grace = self.make_subscription(Subscription.Status.GRACE, -1)
        result = expire_subscriptions(period='20261115')
        self.assertEqual(result, {'expired': 2})
        active.refresh_from_db()
        grace.refresh_from_db()
        self.assertEqual(active.status, Subscription.Status.EXPIRED)
        self.assertEqual(grace.status, Subscription.Status.EXPIRED)

    def test_future_end_date_untouched(self):
        from tenants.models import Subscription

        subscription = self.make_subscription(Subscription.Status.ACTIVE, 10)
        self.assertEqual(expire_subscriptions(period='20261116'), {'expired': 0})
        subscription.refresh_from_db()
        self.assertEqual(subscription.status, Subscription.Status.ACTIVE)

    def test_same_period_is_idempotent(self):
        self.make_subscription('active', -1)
        self.assertEqual(expire_subscriptions(period='20261117'), {'expired': 1})
        self.assertEqual(expire_subscriptions(period='20261117'), {'skipped': True})


class RunScheduledTaskTest(TestCase):
    databases = {'default', 'control'}

    def make_log(self, celery_task):
        from tools.models import ScheduledTask, TaskExecutionLog

        task = ScheduledTask.objects.create(
            name='check_system_health', cron_expression='0 2 * * *', celery_task=celery_task,
        )
        return TaskExecutionLog.objects.create(
            task=task, status='started', start_time=timezone.now(),
        )

    def test_registered_task_writes_success_log(self):
        log = self.make_log('scheduling.tasks.ping')
        result = run_scheduled_task(log_id=log.pk)
        log.refresh_from_db()
        self.assertEqual(result['status'], 'success')
        self.assertEqual(log.status, 'success')
        self.assertIn('pong', log.output)
        self.assertIsNotNone(log.duration_seconds)
        log.task.refresh_from_db()
        self.assertIsNotNone(log.task.last_run)

    def test_unregistered_task_writes_failure_log(self):
        log = self.make_log('scheduling.nope')
        run_scheduled_task(log_id=log.pk)
        log.refresh_from_db()
        self.assertEqual(log.status, 'failed')
        self.assertIn('未注册', log.error_message)

    def test_empty_task_path_writes_failure_log(self):
        log = self.make_log('')
        run_scheduled_task(log_id=log.pk)
        log.refresh_from_db()
        self.assertEqual(log.status, 'failed')
        self.assertIn('未配置', log.error_message)
