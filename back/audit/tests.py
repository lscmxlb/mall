"""审计信号测试：字段级 diff（M0-6）与控制/租户双平面落点。"""
from datetime import datetime, timezone as dt_timezone
from decimal import Decimal
from types import SimpleNamespace

from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.test import TestCase

from console.models import ControlOperationLog
from roles.models import Department, Org

from audit.middleware import _local_storage
from audit.models import OperationLog
from audit.signals import (
    _json_safe,
    audit_on_control_plane,
    audit_plane,
    diff_snapshots,
    snapshot_instance,
    suspend_audit,
)

User = get_user_model()


class JsonSafeTest(TestCase):
    """快照值 JSON 安全化：JSONField 不能存 Decimal/日期对象。"""

    def test_decimal_and_datetime_are_stringified(self):
        self.assertEqual(_json_safe(Decimal('12.3456')), '12.3456')
        self.assertEqual(
            _json_safe(datetime(2026, 11, 15, 8, 30, tzinfo=dt_timezone.utc)),
            '2026-11-15T08:30:00+00:00',
        )

    def test_unknown_type_falls_back_to_str(self):
        value = _json_safe(object())
        self.assertIsInstance(value, str)
        self.assertTrue(value.startswith('<object object at '))


class DiffSnapshotsTest(TestCase):
    def test_only_changed_fields_returned(self):
        old = {'name': 'A', 'status': True}
        new = {'name': 'B', 'status': True}
        self.assertEqual(diff_snapshots(old, new), {'name': {'old': 'A', 'new': 'B'}})

    def test_missing_old_key_reports_none(self):
        self.assertEqual(
            diff_snapshots({}, {'name': 'A'}), {'name': {'old': None, 'new': 'A'}},
        )

    def test_auto_now_field_is_excluded_from_snapshot(self):
        org = Org(code='AUDIT-SNAP', name='快照组织')
        snap = snapshot_instance(org)
        self.assertIn('name', snap)
        self.assertNotIn('updated_at', snap)


class AuditSignalTestBase(TestCase):
    databases = {'default', 'control'}

    def setUp(self):
        self.user = User.objects.create_user(username='audit_actor', password='x')
        _local_storage.request = SimpleNamespace(
            user=self.user,
            META={'REMOTE_ADDR': '203.0.113.9', 'HTTP_USER_AGENT': 'audit-test-agent'},
        )

    def tearDown(self):
        if hasattr(_local_storage, 'request'):
            del _local_storage.request

    def org_logs(self, org):
        return OperationLog.objects.filter(
            content_type=ContentType.objects.get_for_model(Org),
            object_id=org.pk,
        )


class TenantPlaneAuditTest(AuditSignalTestBase):
    def test_create_logs_create_action_without_changes(self):
        org = Org.objects.create(code='AUDIT-C', name='创建组织')
        log = self.org_logs(org).get()
        self.assertEqual(log.action, 'CREATE')
        self.assertIsNone(log.changes)
        self.assertEqual(log.user, self.user)
        self.assertEqual(log.ip_address, '203.0.113.9')
        self.assertEqual(log.user_agent, 'audit-test-agent')

    def test_update_records_field_level_diff(self):
        org = Org.objects.create(code='AUDIT-U', name='原名')
        self.org_logs(org).delete()

        org.name = '新名称'
        org.save()

        log = self.org_logs(org).get()
        self.assertEqual(log.action, 'UPDATE')
        self.assertEqual(log.changes, {'name': {'old': '原名', 'new': '新名称'}})

    def test_update_without_changes_logs_none(self):
        org = Org.objects.create(code='AUDIT-N', name='不变')
        self.org_logs(org).delete()

        org.save()

        log = self.org_logs(org).get()
        self.assertEqual(log.action, 'UPDATE')
        self.assertIsNone(log.changes)

    def test_foreign_key_change_is_recorded(self):
        org_a = Org.objects.create(code='AUDIT-FKA', name='组织A')
        org_b = Org.objects.create(code='AUDIT-FKB', name='组织B')
        dept = Department.objects.create(org=org_a, name='部门')
        ct = ContentType.objects.get_for_model(Department)
        OperationLog.objects.filter(content_type=ct, object_id=dept.pk).delete()

        dept.org = org_b
        dept.save()

        log = OperationLog.objects.filter(content_type=ct, object_id=dept.pk).get()
        self.assertEqual(log.changes, {'org': {'old': org_a.pk, 'new': org_b.pk}})

    def test_delete_logs_full_snapshot(self):
        org = Org.objects.create(code='AUDIT-D', name='删除组织')
        pk = org.pk
        self.org_logs(org).delete()

        org.delete()

        log = OperationLog.objects.filter(
            content_type=ContentType.objects.get_for_model(Org), object_id=pk,
        ).get()
        self.assertEqual(log.action, 'DELETE')
        self.assertEqual(log.changes['deleted']['name'], '删除组织')
        self.assertEqual(log.changes['deleted']['code'], 'AUDIT-D')

    def test_suspended_audit_writes_nothing(self):
        with suspend_audit():
            org = Org.objects.create(code='AUDIT-S', name='静默组织')
        self.assertFalse(self.org_logs(org).exists())

    def test_without_request_writes_nothing(self):
        del _local_storage.request
        org = Org.objects.create(code='AUDIT-NR', name='无请求组织')
        self.assertFalse(self.org_logs(org).exists())


class ControlPlaneAuditTest(AuditSignalTestBase):
    def setUp(self):
        super().setUp()
        # 生产 /console/ 请求的登录账号来自控制库；测试里同样在 control 库建一份，
        # 否则 ControlOperationLog.user 外键会指向不存在于控制库的账号。
        self.control_user = User.objects.db_manager('control').create_user(
            username='platform_actor', password='x',
        )
        _local_storage.request.user = self.control_user

    def test_control_plane_writes_control_log_only(self):
        with audit_on_control_plane():
            org = Org.objects.create(code='AUDIT-CTL', name='平台组织')

        ct = ContentType.objects.db_manager('control').get_for_model(Org)
        log = ControlOperationLog.objects.get(content_type=ct, object_id=org.pk)
        self.assertEqual(log.action, 'CREATE')
        self.assertEqual(log.user_id, self.control_user.pk)
        self.assertEqual(OperationLog.objects.count(), 0)
        self.assertEqual(audit_plane(), 'tenant')

    def test_control_plane_update_records_diff(self):
        with audit_on_control_plane():
            org = Org.objects.create(code='AUDIT-CTLU', name='原名')
            org.name = '新名'
            org.save()

        ct = ContentType.objects.db_manager('control').get_for_model(Org)
        logs = ControlOperationLog.objects.filter(
            content_type=ct, object_id=org.pk,
        ).order_by('id')
        self.assertEqual([log.action for log in logs], ['CREATE', 'UPDATE'])
        self.assertEqual(logs.last().changes, {'name': {'old': '原名', 'new': '新名'}})
        self.assertEqual(OperationLog.objects.count(), 0)

    def test_plane_restored_after_exception(self):
        with self.assertRaises(RuntimeError):
            with audit_on_control_plane():
                raise RuntimeError('boom')
        self.assertEqual(audit_plane(), 'tenant')