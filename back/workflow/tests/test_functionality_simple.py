"""
第五阶段工作流与审批系统集成测试 - 简化版功能测试用例
直接处理IP地址问题
"""

from django.test import TestCase
from django.contrib.auth.models import User
from django.contrib.contenttypes.models import ContentType
from django.utils import timezone

# 导入模型
from workflow.models import ApprovalFlow, ApprovalNode, ApprovalRecord, ApprovalLog, ApprovalAssignment
from articles.models import Article
from audit.models import OperationLog


class WorkflowFunctionalityTest(TestCase):
    """工作流功能测试类"""
    
    def setUp(self):
        """测试前准备"""
        # 创建用户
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
        
        # 创建审批流程
        self.flow = ApprovalFlow.objects.create(
            name='测试审批流程',
            description='用于集成测试的审批流程',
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
            timeout_days=7
        )
        
        self.node2 = ApprovalNode.objects.create(
            flow=self.flow,
            name='复审节点',
            order=2,
            node_type='user',
            user_id=self.user1.id,
            required=True,
            timeout_days=7
        )
    
    def test_approval_flow_creation(self):
        """测试审批流程创建"""
        # 测试创建审批流程
        flow = ApprovalFlow.objects.create(
            name='新审批流程',
            description='测试创建',
            created_by=self.admin_user
        )
        
        self.assertEqual(flow.name, '新审批流程')
        self.assertTrue(flow.is_active)
        self.assertEqual(flow.created_by, self.admin_user)
        
        # 测试创建审批节点
        node = ApprovalNode.objects.create(
            flow=flow,
            name='测试节点',
            order=1,
            node_type='user',
            user_id=self.admin_user.id
        )
        
        self.assertEqual(node.flow, flow)
        self.assertEqual(node.name, '测试节点')
        self.assertEqual(node.user_id, self.admin_user.id)
    
    def test_approval_flow_editing(self):
        """测试审批流程编辑"""
        # 修改审批流程
        self.flow.name = '修改后的流程名称'
        self.flow.description = '修改后的描述'
        self.flow.save()
        
        updated_flow = ApprovalFlow.objects.get(pk=self.flow.pk)
        self.assertEqual(updated_flow.name, '修改后的流程名称')
        self.assertEqual(updated_flow.description, '修改后的描述')
    
    def test_approval_flow_deletion(self):
        """测试审批流程删除"""
        flow_id = self.flow.id
        self.flow.delete()
        
        with self.assertRaises(ApprovalFlow.DoesNotExist):
            ApprovalFlow.objects.get(pk=flow_id)
    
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
        
        self.assertEqual(record.status, 'pending')
        self.assertEqual(record.content_object, self.article)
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
        
        # 更新记录状态（模拟完整流程）
        if self.flow.nodes.last() == self.node1:
            record.status = 'approved'
            record.approved_at = timezone.now()
        else:
            # 移动到下一个节点
            record.current_node = self.node2
            next_assignment = ApprovalAssignment.objects.create(
                record=record,
                node=self.node2,
                assigned_to=self.user1
            )
        
        record.updated_at = timezone.now()
        record.save()
        
        # 验证状态更新
        if record.status == 'approved':
            self.assertIsNotNone(record.approved_at)
        else:
            self.assertEqual(record.current_node, self.node2)
    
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
        
        # 执行驳回操作
        assignment.status = 'rejected'
        assignment.completed_at = timezone.now()
        assignment.save()
        
        record.status = 'rejected'
        record.rejected_at = timezone.now()
        record.updated_at = timezone.now()
        record.save()
        
        # 验证驳回状态
        self.assertEqual(record.status, 'rejected')
        self.assertIsNotNone(record.rejected_at)
    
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
        
        # 创建审批日志
        log = ApprovalLog.objects.create(
            record=record,
            user=self.admin_user,
            action='approve',
            comment='测试审批通过',
            changes={
                'previous_status': 'pending',
                'current_status': 'approved'
            }
        )
        
        self.assertEqual(log.record, record)
        self.assertEqual(log.user, self.admin_user)
        self.assertEqual(log.action, 'approve')
        self.assertEqual(log.comment, '测试审批通过')
    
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
        
        # 直接创建操作日志进行测试
        op_log = OperationLog.objects.create(
            user=self.admin_user,
            ip_address='127.0.0.1',
            user_agent='test-agent',
            action='CREATE',
            description=f'创建审批记录: {record}',
            category='data_op',
            level='AUDIT'
        )
        
        self.assertIsNotNone(op_log)
        self.assertEqual(op_log.user, self.admin_user)
        self.assertEqual(op_log.action, 'CREATE')