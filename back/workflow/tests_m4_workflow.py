"""M4-4 工作流增强：会签（单人/任一/全部/比例）、并行分支、加签/转办/退回、催办。"""
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from partners.models import BusinessPartner
from roles.models import Role

from . import services
from .models import (
    ApprovalAssignment,
    ApprovalFlow,
    ApprovalLog,
    ApprovalNode,
    ApprovalPolicy,
    ApprovalRecord,
    ApprovalVote,
)

User = get_user_model()


class WorkflowBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.u1 = User.objects.create_user('wf_u1', 'wf1@test.com', 'pwd12345')
        cls.u2 = User.objects.create_user('wf_u2', 'wf2@test.com', 'pwd12345')
        cls.u3 = User.objects.create_user('wf_u3', 'wf3@test.com', 'pwd12345')
        cls.admin = User.objects.create_superuser('wf_admin', 'wfa@test.com', 'pwd12345')
        cls.admin_token = Token.objects.create(user=cls.admin)
        cls.role = Role.objects.create(role_code='wf_test', name='审批测试角色')
        cls.partner = BusinessPartner.objects.create(
            name='审批测试', type=BusinessPartner.Type.CUSTOMER)
        cls.flow = ApprovalFlow.objects.create(name='测试流程')
        ApprovalPolicy.objects.create(
            name='测试策略', doc_type='test_doc', flow=cls.flow, priority=1)

    def node(self, order, users, mode='single', ratio=1, **extra):
        if isinstance(users, (list, tuple)):
            return [
                ApprovalNode.objects.create(
                    flow=self.flow, name=f'节点{order}-{u.username}', order=order,
                    node_type='user', user_id=u.id, approval_mode=mode,
                    approval_ratio=Decimal(str(ratio)), **extra,
                )
                for u in users
            ]
        return ApprovalNode.objects.create(
            flow=self.flow, name=f'节点{order}', order=order, node_type='user',
            user_id=users.id, approval_mode=mode,
            approval_ratio=Decimal(str(ratio)), **extra,
        )

    def start(self):
        return services.request_approval('test_doc', self.partner, operator=self.admin)

    def api(self):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f'Token {self.admin_token.key}')
        return client


class SequentialApprovalTests(WorkflowBase):
    def test_single_approver_flow(self):
        self.node(1, self.u1)
        self.node(2, self.u2)
        record = self.start()
        self.assertEqual(record.status, 'pending')
        self.assertEqual(record.current_node.user_id, self.u1.id)
        self.assertEqual(record.node_states.count(), 1)

        with self.assertRaisesMessage(ValueError, '未分配给该用户'):
            services.approve_record(record, self.u2)
        services.approve_record(record, self.u1)
        record.refresh_from_db()
        self.assertEqual(record.status, 'pending')
        self.assertEqual(record.current_node.user_id, self.u2.id)
        self.assertEqual(
            record.node_states.get(node__user_id=self.u1.id).status, 'approved')

        services.approve_record(record, self.u2)
        record.refresh_from_db()
        self.assertEqual(record.status, 'approved')
        self.assertIsNone(record.current_node)

    def test_non_assignee_cannot_vote(self):
        self.node(1, self.u1)
        self.node(2, self.u2)
        record = self.start()
        services.approve_record(record, self.u1)
        record.refresh_from_db()
        with self.assertRaisesMessage(ValueError, '未分配给该用户'):
            services.approve_record(record, self.u1)

    def test_reject_ends_flow(self):
        self.node(1, self.u1)
        self.node(2, self.u2)
        record = self.start()
        services.reject_record(record, self.u1, comment='金额不符')
        record.refresh_from_db()
        self.assertEqual(record.status, 'rejected')
        self.assertIsNone(record.current_node)
        self.assertEqual(
            record.node_states.get(node__user_id=self.u1.id).status, 'rejected')
        self.assertTrue(ApprovalLog.objects.filter(
            record=record, action='reject', comment='金额不符').exists())

    def test_return_to_previous_node(self):
        self.node(1, self.u1)
        self.node(2, self.u2)
        record = self.start()
        services.approve_record(record, self.u1)
        record.refresh_from_db()
        self.assertEqual(record.current_node.user_id, self.u2.id)
        first_node = record.flow.nodes.get(order=1)
        services.return_to_node(record, first_node, self.u2, comment='重新确认')
        record.refresh_from_db()
        self.assertEqual(record.status, 'pending')
        self.assertEqual(record.current_node_id, first_node.id)
        self.assertEqual(record.node_states.filter(status='pending').count(), 1)
        self.assertFalse(ApprovalVote.objects.filter(record=record).exists())
        self.assertTrue(ApprovalLog.objects.filter(
            record=record, action='return').exists())
        services.approve_record(record, self.u1)
        record.refresh_from_db()
        self.assertEqual(record.current_node.user_id, self.u2.id)
        services.approve_record(record, self.u2)
        record.refresh_from_db()
        self.assertEqual(record.status, 'approved')


class CounterSignTests(WorkflowBase):
    def test_parallel_stage_completes_after_all_nodes(self):
        """同一 order 的多个节点并行推进，全部通过后流转。"""
        self.node(1, [self.u1, self.u2, self.u3])
        record = self.start()
        self.assertEqual(record.node_states.count(), 3)
        services.approve_record(record, self.u1)
        record.refresh_from_db()
        self.assertEqual(record.status, 'pending')
        services.approve_record(record, self.u2)
        record.refresh_from_db()
        self.assertEqual(record.status, 'pending')
        services.approve_record(record, self.u3)
        record.refresh_from_db()
        self.assertEqual(record.status, 'approved')
        self.assertEqual(record.node_states.filter(status='approved').count(), 3)

    def test_parallel_approval_not_limited_to_current_node(self):
        self.node(1, [self.u1, self.u2])
        record = self.start()
        services.approve_record(record, self.u2)
        record.refresh_from_db()
        self.assertEqual(record.status, 'pending')
        self.assertEqual(
            record.node_states.get(node__user_id=self.u2.id).status, 'approved')
        services.approve_record(record, self.u1)
        record.refresh_from_db()
        self.assertEqual(record.status, 'approved')

    def test_all_mode_with_multi_assignee_node(self):
        node = self.node(1, self.u1, mode='all')
        record = self.start()
        services.add_assignee(record, self.u2, self.admin, node=node)
        services.add_assignee(record, self.u3, self.admin, node=node)
        record.refresh_from_db()
        self.assertEqual(
            ApprovalAssignment.objects.filter(
                record=record, node=node, status='pending').count(), 3)
        services.approve_record(record, self.u1)
        record.refresh_from_db()
        self.assertEqual(record.status, 'pending')
        services.approve_record(record, self.u2)
        record.refresh_from_db()
        self.assertEqual(record.status, 'pending')
        services.approve_record(record, self.u3)
        record.refresh_from_db()
        self.assertEqual(record.status, 'approved')

    def test_any_mode(self):
        node = self.node(1, self.u1, mode='any')
        record = self.start()
        services.add_assignee(record, self.u2, self.admin, node=node)
        services.approve_record(record, self.u2)
        record.refresh_from_db()
        self.assertEqual(record.status, 'approved')
        self.assertEqual(
            ApprovalAssignment.objects.filter(
                record=record, node=node, status='completed').count(), 2)

    def test_ratio_mode(self):
        node = self.node(1, self.u1, mode='ratio', ratio=Decimal('0.6'))
        record = self.start()
        services.add_assignee(record, self.u2, self.admin, node=node)
        services.add_assignee(record, self.u3, self.admin, node=node)
        services.approve_record(record, self.u1)
        record.refresh_from_db()
        self.assertEqual(record.status, 'pending')
        services.approve_record(record, self.u2)
        record.refresh_from_db()
        self.assertEqual(record.status, 'approved')

    def test_add_sign(self):
        node = self.node(1, self.u1)
        record = self.start()
        services.add_assignee(record, self.u2, self.admin, node=node)
        record.refresh_from_db()
        self.assertEqual(
            ApprovalAssignment.objects.filter(
                record=record, node=node, status='pending').count(), 2)
        self.assertTrue(ApprovalLog.objects.filter(
            record=record, action='add_sign').exists())
        with self.assertRaisesMessage(ValueError, '已在当前节点审批人中'):
            services.add_assignee(record, self.u2, self.admin, node=node)

    def test_reassign(self):
        node = self.node(1, self.u1)
        record = self.start()
        services.reassign(record, self.u1, self.u2, self.admin, node=node)
        record.refresh_from_db()
        self.assertEqual(
            record.assignments.get(node=node).assigned_to_id, self.u2.id)
        with self.assertRaisesMessage(ValueError, '未分配给该用户'):
            services.approve_record(record, self.u1)
        services.approve_record(record, self.u2)
        record.refresh_from_db()
        self.assertEqual(record.status, 'approved')


class ReminderTests(WorkflowBase):
    def test_remind_timeout_once_per_round(self):
        self.node(1, self.u1, remind_days=1)
        record = self.start()
        ApprovalRecord.objects.filter(pk=record.pk).update(
            updated_at=timezone.now() - timedelta(days=2))
        self.assertEqual(services.remind_timeouts(), 1)
        self.assertEqual(services.remind_timeouts(), 0)
        self.assertTrue(ApprovalLog.objects.filter(
            record=record, action='remind').exists())

    def test_remind_skipped_without_remind_days(self):
        self.node(1, self.u1)
        record = self.start()
        ApprovalRecord.objects.filter(pk=record.pk).update(
            updated_at=timezone.now() - timedelta(days=30))
        self.assertEqual(services.remind_timeouts(), 0)


class WorkflowApiTests(WorkflowBase):
    def test_flow_create_with_enhanced_fields(self):
        response = self.api().post('/api/workflow/flows/create/', {
            'name': '会签流',
            'nodes': [
                {
                    'name': '并行会签', 'node_type': 'role', 'role_id': self.role.id,
                    'approval_mode': 'ratio', 'approval_ratio': '0.6',
                    'remind_days': 2, 'timeout_days': 5,
                },
            ],
        }, format='json')
        self.assertEqual(response.status_code, 201)
        node = response.json()['nodes'][0]
        self.assertEqual(node['approval_mode'], 'ratio')
        self.assertEqual(Decimal(node['approval_ratio']), Decimal('0.6'))
        self.assertEqual(node['remind_days'], 2)

    def test_ratio_mode_requires_ratio(self):
        response = self.api().post('/api/workflow/flows/create/', {
            'name': '缺比例',
            'nodes': [{'name': '会签', 'node_type': 'role', 'role_id': self.role.id,
                       'approval_mode': 'ratio'}],
        }, format='json')
        self.assertEqual(response.status_code, 400)

    def test_add_sign_and_return_api(self):
        node = self.node(1, self.u1)
        record = self.start()
        client = self.api()
        response = client.post(f'/api/workflow/approvals/{record.pk}/add-sign/', {
            'user_id': self.u2.id, 'node_id': node.id,
        }, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()['assignments']), 2)

        response = client.post(f'/api/workflow/approvals/{record.pk}/return-to/', {
            'node_id': node.id, 'comment': '重审',
        }, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['status'], 'pending')
