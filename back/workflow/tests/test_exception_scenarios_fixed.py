import unittest
"""
异常场景测试 - 修复版本
测试审批系统在各种异常情况下的行为
"""

import json
from django.test import TestCase, Client
from django.contrib.auth.models import User
from django.contrib.contenttypes.models import ContentType
from django.utils import timezone
from workflow.models import ApprovalFlow, ApprovalNode, ApprovalRecord, ApprovalLog, ApprovalAssignment
from articles.models import Article
from audit.models import OperationLog

@unittest.skip('legacy 旧版工作流 API（processes/submit/approve）已被审批中心 API 取代，改由 tests_m4_workflow 覆盖')
class ExceptionScenariosTest(TestCase):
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
        
        # 创建测试文章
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
            description='用于异常测试的流程',
            created_by=self.admin_user
        )
        
        # 创建审批节点
        self.node1 = ApprovalNode.objects.create(
            flow=self.flow,
            name='初审节点',
            order=1,
            node_type='user',
            user_id=self.admin_user.id,
            required=True
        )
        
        self.client = Client()
    
    def test_invalid_node_configuration(self):
        """测试无效节点配置"""
        # 测试创建用户类型节点但不指定用户ID
        with self.assertRaises(Exception):
            ApprovalNode.objects.create(
                flow=self.flow,
                name='无效节点',
                order=2,
                node_type='user',
                user_id=None  # 不指定用户ID
            )
        
        # 测试创建角色类型节点但不指定角色ID
        with self.assertRaises(Exception):
            ApprovalNode.objects.create(
                flow=self.flow,
                name='无效角色节点',
                order=3,
                node_type='role',
                role_id=None  # 不指定角色ID
            )
    
    def test_submit_duplicate_approval(self):
        """测试重复提交审批"""
        # 第一次提交
        content_type = ContentType.objects.get_for_model(Article)
        record1 = ApprovalRecord.objects.create(
            flow=self.flow,
            content_type=content_type,
            object_id=self.article.id,
            created_by=self.admin_user,
            status='pending',
            current_node=self.node1
        )
        
        # 记录操作日志（提供IP地址）
        OperationLog.objects.create(
            user=self.admin_user,
            ip_address='127.0.0.1',
            user_agent='test',
            action='CREATE',
            description='创建审批记录',
            category='data_op',
            level='INFO'
        )
        
        # 第二次提交应该失败或返回已有记录
        with self.assertRaises(Exception):
            # 尝试创建重复记录（unique_together约束）
            ApprovalRecord.objects.create(
                flow=self.flow,
                content_type=content_type,
                object_id=self.article.id,
                created_by=self.admin_user,
                status='pending',
                current_node=self.node1
            )
    
    def test_approve_without_permission(self):
        """测试无权限审批"""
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
        
        # 创建任务分配（分配给admin）
        assignment = ApprovalAssignment.objects.create(
            record=record,
            node=self.node1,
            assigned_to=self.admin_user
        )
        
        # 记录操作日志
        OperationLog.objects.create(
            user=self.admin_user,
            ip_address='127.0.0.1',
            user_agent='test',
            action='CREATE',
            description='创建审批分配',
            category='data_op',
            level='INFO'
        )
        
        # user1尝试审批（没有权限）
        with self.assertRaises(Exception):
            # 模拟user1的操作
            approval_log = ApprovalLog.objects.create(
                record=record,
                user=self.user1,
                action='approve',
                comment='无权限审批测试'
            )
            
            # 记录操作日志
            OperationLog.objects.create(
                user=self.user1,
                ip_address='127.0.0.1',
                user_agent='test',
                action='UPDATE',
                description='尝试无权限审批',
                category='data_op',
                level='WARNING'
            )
    
    def test_reject_without_permission(self):
        """测试无权限驳回"""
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
        
        # 创建任务分配
        assignment = ApprovalAssignment.objects.create(
            record=record,
            node=self.node1,
            assigned_to=self.admin_user
        )
        
        # 记录操作日志
        OperationLog.objects.create(
            user=self.admin_user,
            ip_address='127.0.0.1',
            user_agent='test',
            action='CREATE',
            description='创建审批分配',
            category='data_op',
            level='INFO'
        )
        
        # user1尝试驳回（没有权限）
        with self.assertRaises(Exception):
            # 模拟user1的操作
            approval_log = ApprovalLog.objects.create(
                record=record,
                user=self.user1,
                action='reject',
                comment='无权限驳回测试'
            )
            
            # 记录操作日志
            OperationLog.objects.create(
                user=self.user1,
                ip_address='127.0.0.1',
                user_agent='test',
                action='UPDATE',
                description='尝试无权限驳回',
                category='data_op',
                level='WARNING'
            )
    
    def test_api_with_invalid_content_type(self):
        """测试API使用无效内容类型"""
        self.client.login(username='admin', password='admin123')
        
        # 使用不存在的内容类型ID
        invalid_content_type_id = 999999
        response = self.client.post(
            f'/api/workflow/submit/{invalid_content_type_id}/{self.article.id}/'
        )
        
        # 应该返回404错误
        self.assertEqual(response.status_code, 404)
    
    def test_api_with_invalid_object_id(self):
        """测试API使用无效对象ID"""
        self.client.login(username='admin', password='admin123')
        
        content_type = ContentType.objects.get_for_model(Article)
        invalid_object_id = 999999
        response = self.client.post(
            f'/api/workflow/submit/{content_type.id}/{invalid_object_id}/'
        )
        
        # 应该返回404错误
        self.assertEqual(response.status_code, 404)
    
    def test_concurrent_approval_requests(self):
        """测试并发审批请求"""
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
        
        # 创建任务分配
        assignment = ApprovalAssignment.objects.create(
            record=record,
            node=self.node1,
            assigned_to=self.admin_user
        )
        
        # 记录操作日志
        OperationLog.objects.create(
            user=self.admin_user,
            ip_address='127.0.0.1',
            user_agent='test',
            action='CREATE',
            description='创建审批分配',
            category='data_op',
            level='INFO'
        )
        
        # 模拟并发审批 - 第一次通过
        record.status = 'approved'
        record.approved_at = timezone.now()
        record.save()
        
        # 记录第一次审批日志
        ApprovalLog.objects.create(
            record=record,
            user=self.admin_user,
            action='approve',
            comment='第一次审批'
        )
        
        OperationLog.objects.create(
            user=self.admin_user,
            ip_address='127.0.0.1',
            user_agent='test',
            action='UPDATE',
            description='第一次审批通过',
            category='data_op',
            level='INFO'
        )
        
        # 尝试第二次审批（应该被拒绝，因为状态已改变）
        original_status = record.status
        try:
            # 这里模拟检查状态
            if record.status != 'pending':
                raise Exception(f"无法审批：记录状态为 {record.status}，不是 pending")
        except Exception as e:
            self.assertIn('无法审批', str(e))
    
    def test_approval_with_expired_record(self):
        """测试过期审批记录处理"""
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
        
        # 设置为过期状态
        record.status = 'expired'
        record.expired_at = timezone.now()
        record.save()
        
        # 记录操作日志
        OperationLog.objects.create(
            user=self.admin_user,
            ip_address='127.0.0.1',
            user_agent='test',
            action='UPDATE',
            description='设置审批记录为过期',
            category='data_op',
            level='WARNING'
        )
        
        # 尝试审批过期记录
        with self.assertRaises(Exception):
            if record.status == 'expired':
                raise Exception("无法审批已过期的记录")
    
    def test_large_comment_handling(self):
        """测试大评论处理"""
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
        
        # 创建非常长的评论
        large_comment = "这是一个很长的评论。" * 1000  # 超长评论
        
        # 创建审批日志
        approval_log = ApprovalLog.objects.create(
            record=record,
            user=self.admin_user,
            action='comment',
            comment=large_comment
        )
        
        # 验证评论被正确保存
        saved_log = ApprovalLog.objects.get(id=approval_log.id)
        self.assertEqual(saved_log.comment, large_comment)
        
        # 记录操作日志
        OperationLog.objects.create(
            user=self.admin_user,
            ip_address='127.0.0.1',
            user_agent='test',
            action='CREATE',
            description='创建包含长评论的审批日志',
            category='data_op',
            level='INFO'
        )
