"""
第五阶段工作流与审批系统集成测试
功能测试用例
"""

import os
import sys
import django
from django.test import TestCase, Client
from django.contrib.auth.models import User
from django.contrib.contenttypes.models import ContentType
from django.urls import reverse
from django.utils import timezone
from workflow.models import ApprovalFlow, ApprovalNode, ApprovalRecord, ApprovalLog, ApprovalAssignment
from articles.models import Article
from products.models import Product
from orders.models import Order
from audit.models import OperationLog


class WorkflowFunctionalityTest(TestCase):
    """审批流程功能测试"""
    
    def setUp(self):
        """测试前准备"""
        # 创建测试用户
        self.admin_user = User.objects.create_superuser(
            username='admin',
            email='admin@example.com',
            password='admin123'
        )
        self.user1 = User.objects.create_user(
            username='user1',
            email='user1@example.com',
            password='test123'
        )
        self.user2 = User.objects.create_user(
            username='user2',
            email='user2@example.com',
            password='test123'
        )
        
        # 创建测试数据
        self.article = Article.objects.create(
            title='测试文章',
            summary='测试摘要',
            content='测试内容',
            status='published',
            created_by=self.admin_user,
            updated_by=self.admin_user
        )
        
        # 创建默认审批流程
        self.flow = ApprovalFlow.objects.create(
            name='默认审批流程',
            description='用于测试的默认审批流程',
            created_by=self.admin_user
        )
        
        # 创建审批节点
        self.node1 = ApprovalNode.objects.create(
            flow=self.flow,
            name='初审节点',
            order=1,
            node_type='user',
            user_id=self.admin_user.id,
            required=True,
            timeout_days=7,
            comments_required=True
        )
        
        self.node2 = ApprovalNode.objects.create(
            flow=self.flow,
            name='复审节点',
            order=2,
            node_type='user',
            user_id=self.user1.id,
            required=True,
            timeout_days=5,
            comments_required=False
        )
    
    def test_approval_flow_creation(self):
        """测试审批流程创建"""
        # 验证流程创建
        flow = ApprovalFlow.objects.create(
            name='测试流程创建',
            description='测试描述',
            created_by=self.admin_user
        )
        self.assertEqual(flow.name, '测试流程创建')
        self.assertTrue(flow.is_active)
        self.assertEqual(flow.created_by, self.admin_user)
        
        # 验证节点创建
        node = ApprovalNode.objects.create(
            flow=flow,
            name='测试节点',
            order=1,
            node_type='user',
            user_id=self.user1.id
        )
        self.assertEqual(node.flow, flow)
        self.assertEqual(node.user_id, self.user1.id)
    
    def test_approval_flow_editing(self):
        """测试审批流程编辑"""
        # 编辑流程
        self.flow.name = '修改后的流程名称'
        self.flow.description = '修改后的描述'
        self.flow.save()
        
        updated_flow = ApprovalFlow.objects.get(id=self.flow.id)
        self.assertEqual(updated_flow.name, '修改后的流程名称')
        self.assertEqual(updated_flow.description, '修改后的描述')
    
    def test_approval_flow_deletion(self):
        """测试审批流程删除"""
        flow_id = self.flow.id
        self.flow.delete()
        
        with self.assertRaises(ApprovalFlow.DoesNotExist):
            ApprovalFlow.objects.get(id=flow_id)
    
    def test_submit_approval_record(self):
        """测试提交审批记录"""
        # 创建审批记录
        content_type = ContentType.objects.get_for_model(Article)
        record = ApprovalRecord.objects.create(
            flow=self.flow,
            content_type=content_type,
            object_id=self.article.id,
            created_by=self.admin_user,
            status='pending',
            current_node=self.node1
        )
        
        # 验证记录创建
        self.assertEqual(record.status, 'pending')
        self.assertEqual(record.created_by, self.admin_user)
        self.assertEqual(record.current_node, self.node1)
        
        # 创建任务分配
        assignment = ApprovalAssignment.objects.create(
            record=record,
            node=self.node1,
            assigned_to=self.admin_user
        )
        
        self.assertEqual(assignment.status, 'pending')
        self.assertEqual(assignment.assigned_to, self.admin_user)
    
    def test_approval_approve_functionality(self):
        """测试审批通过功能"""
        # 创建审批记录和分配
        content_type = ContentType.objects.get_for_model(Article)
        record = ApprovalRecord.objects.create(
            flow=self.flow,
            content_type=content_type,
            object_id=self.article.id,
            created_by=self.admin_user,
            status='pending',
            current_node=self.node1
        )
        
        assignment = ApprovalAssignment.objects.create(
            record=record,
            node=self.node1,
            assigned_to=self.admin_user
        )
        
        # 执行审批通过
        assignment.status = 'completed'
        assignment.completed_at = timezone.now()
        assignment.save()
        
        # 记录审批日志
        log = ApprovalLog.objects.create(
            record=record,
            user=self.admin_user,
            action='approve',
            comment='测试审批通过'
        )
        
        # 更新记录状态（因为还有下一个节点）
        record.current_node = self.node2
        record.updated_at = timezone.now()
        record.save()
        
        # 验证状态
        self.assertEqual(assignment.status, 'completed')
        self.assertIsNotNone(assignment.completed_at)
        self.assertEqual(record.current_node, self.node2)
        self.assertEqual(log.action, 'approve')
    
    def test_approval_reject_functionality(self):
        """测试审批驳回功能"""
        # 创建审批记录和分配
        content_type = ContentType.objects.get_for_model(Article)
        record = ApprovalRecord.objects.create(
            flow=self.flow,
            content_type=content_type,
            object_id=self.article.id,
            created_by=self.admin_user,
            status='pending',
            current_node=self.node1
        )
        
        assignment = ApprovalAssignment.objects.create(
            record=record,
            node=self.node1,
            assigned_to=self.admin_user
        )
        
        # 执行审批驳回
        assignment.status = 'rejected'
        assignment.completed_at = timezone.now()
        assignment.save()
        
        # 记录驳回日志
        log = ApprovalLog.objects.create(
            record=record,
            user=self.admin_user,
            action='reject',
            comment='测试审批驳回'
        )
        
        # 更新记录状态为驳回
        record.status = 'rejected'
        record.rejected_at = timezone.now()
        record.updated_at = timezone.now()
        record.save()
        
        # 验证状态
        self.assertEqual(assignment.status, 'rejected')
        self.assertEqual(record.status, 'rejected')
        self.assertIsNotNone(record.rejected_at)
        self.assertEqual(log.action, 'reject')
    
    def test_approval_log_recording(self):
        """测试审批日志记录验证"""
        # 创建审批记录
        content_type = ContentType.objects.get_for_model(Article)
        record = ApprovalRecord.objects.create(
            flow=self.flow,
            content_type=content_type,
            object_id=self.article.id,
            created_by=self.admin_user,
            status='pending',
            current_node=self.node1
        )
        
        # 创建多个日志
        log1 = ApprovalLog.objects.create(
            record=record,
            user=self.admin_user,
            action='assign',
            comment='分配审批任务'
        )
        
        log2 = ApprovalLog.objects.create(
            record=record,
            user=self.admin_user,
            action='approve',
            comment='审批通过'
        )
        
        # 验证日志记录
        logs = ApprovalLog.objects.filter(record=record).order_by('created_at')
        self.assertEqual(len(logs), 2)
        self.assertEqual(logs[0].action, 'assign')
        self.assertEqual(logs[1].action, 'approve')
    
    def test_operation_log_association(self):
        """测试操作日志关联验证"""
        # 创建审批记录
        content_type = ContentType.objects.get_for_model(Article)
        record = ApprovalRecord.objects.create(
            flow=self.flow,
            content_type=content_type,
            object_id=self.article.id,
            created_by=self.admin_user,
            status='pending',
            current_node=self.node1
        )
        
        # 创建操作日志
        op_log = OperationLog.objects.create(
            user=self.admin_user,
            action='CREATE',
            content_type=ContentType.objects.get_for_model(ApprovalRecord),
            object_id=record.id,
            description=f'创建审批记录: {record.content_object}',
            category='data_op',
            level='INFO',
            ip_address='127.0.0.1'
        )
        
        # 验证操作日志存在
        self.assertEqual(op_log.user, self.admin_user)
        self.assertEqual(op_log.action, 'CREATE')
        self.assertEqual(op_log.object_id, record.id)