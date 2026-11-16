import unittest
"""
异常场景测试 - 审批系统边界条件和错误处理
"""

from django.test import TestCase, Client
from django.contrib.auth.models import User
from django.contrib.contenttypes.models import ContentType
from django.urls import reverse
from workflow.models import ApprovalFlow, ApprovalNode, ApprovalRecord, ApprovalLog, ApprovalAssignment
from articles.models import Article
from django.core.exceptions import ValidationError
import json


@unittest.skip('legacy 旧版工作流 API（processes/submit/approve）已被审批中心 API 取代，改由 tests_m4_workflow 覆盖')
class ExceptionScenariosTest(TestCase):
    def setUp(self):
        """测试前准备"""
        self.admin_user = User.objects.create_superuser(
            username='admin',
            email='admin@example.com',
            password='admin123'
        )
        self.regular_user = User.objects.create_user(
            username='user1',
            email='user1@example.com',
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
            description='用于异常测试的审批流程',
            created_by=self.admin_user
        )
        
        # 创建审批节点
        self.node = ApprovalNode.objects.create(
            flow=self.flow,
            name='测试节点',
            order=1,
            node_type='user',
            user_id=self.admin_user.id,
            required=True
        )
        
        self.client = Client()
    
    def test_submit_duplicate_approval(self):
        """测试重复提交审批"""
        # 登录用户
        self.client.login(username='admin', password='admin123')
        
        # 第一次提交
        content_type = ContentType.objects.get_for_model(Article)
        response1 = self.client.post(
            f'/api/workflow/submit/{content_type.id}/{self.article.id}/'
        )
        self.assertEqual(response1.status_code, 201)
        
        # 第二次提交（应该失败）
        response2 = self.client.post(
            f'/api/workflow/submit/{content_type.id}/{self.article.id}/'
        )
        self.assertEqual(response2.status_code, 400)
        self.assertIn('该对象已有审批记录', response2.json().get('error', ''))
    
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
            current_node=self.node
        )
        
        # 创建任务分配给admin用户
        assignment = ApprovalAssignment.objects.create(
            record=record,
            node=self.node,
            assigned_to=self.admin_user
        )
        
        # 使用普通用户尝试审批
        self.client.login(username='user1', password='test123')
        response = self.client.post(
            f'/api/workflow/approve/{record.id}/',
            data={'comment': '测试审批'}
        )
        self.assertEqual(response.status_code, 403)
        self.assertIn('无权审批此记录', response.json().get('error', ''))
    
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
            current_node=self.node
        )
        
        # 创建任务分配给admin用户
        assignment = ApprovalAssignment.objects.create(
            record=record,
            node=self.node,
            assigned_to=self.admin_user
        )
        
        # 使用普通用户尝试驳回
        self.client.login(username='user1', password='test123')
        response = self.client.post(
            f'/api/workflow/reject/{record.id}/',
            data={'comment': '测试驳回'}
        )
        self.assertEqual(response.status_code, 403)
        self.assertIn('无权驳回此记录', response.json().get('error', ''))
    
    def test_invalid_node_configuration(self):
        """测试无效的节点配置"""
        # 测试用户节点没有指定用户ID
        with self.assertRaises(ValidationError):
            invalid_node = ApprovalNode(
                flow=self.flow,
                name='无效节点',
                order=2,
                node_type='user',
                user_id=None  # 没有指定用户ID
            )
            invalid_node.full_clean()
        
        # 测试角色节点没有指定角色ID
        with self.assertRaises(ValidationError):
            invalid_role_node = ApprovalNode(
                flow=self.flow,
                name='无效角色节点',
                order=3,
                node_type='role',
                role_id=None  # 没有指定角色ID
            )
            invalid_role_node.full_clean()
    
    def test_approval_with_expired_record(self):
        """测试过期审批记录的处理"""
        # 创建审批记录
        content_type = ContentType.objects.get_for_model(Article)
        record = ApprovalRecord.objects.create(
            flow=self.flow,
            content_type=content_type,
            object_id=self.article.id,
            created_by=self.admin_user,
            status='expired',
            expired_at='2023-01-01 00:00:00'
        )
        
        # 创建任务分配
        assignment = ApprovalAssignment.objects.create(
            record=record,
            node=self.node,
            assigned_to=self.admin_user,
            status='completed'
        )
        
        # 尝试审批过期记录
        self.client.login(username='admin', password='admin123')
        response = self.client.post(
            f'/api/workflow/approve/{record.id}/',
            data={'comment': '测试过期审批'}
        )
        # 应该返回400或403，因为记录已过期
        self.assertIn(response.status_code, [400, 403])
    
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
            current_node=self.node
        )
        
        # 创建任务分配
        assignment = ApprovalAssignment.objects.create(
            record=record,
            node=self.node,
            assigned_to=self.admin_user
        )
        
        # 登录用户
        self.client.login(username='admin', password='admin123')
        
        # 第一次审批
        response1 = self.client.post(
            f'/api/workflow/approve/{record.id}/',
            data={'comment': '第一次审批'}
        )
        self.assertEqual(response1.status_code, 200)
        
        # 第二次审批（应该失败，因为已经完成）
        response2 = self.client.post(
            f'/api/workflow/approve/{record.id}/',
            data={'comment': '第二次审批'}
        )
        self.assertIn(response2.status_code, [400, 403])
    
    def test_api_with_invalid_content_type(self):
        """测试使用无效内容类型的API调用"""
        self.client.login(username='admin', password='admin123')
        
        # 使用不存在的内容类型ID
        invalid_content_type_id = 999999
        response = self.client.post(
            f'/api/workflow/submit/{invalid_content_type_id}/{self.article.id}/'
        )
        self.assertEqual(response.status_code, 404)
    
    def test_api_with_invalid_object_id(self):
        """测试使用无效对象ID的API调用"""
        self.client.login(username='admin', password='admin123')
        
        content_type = ContentType.objects.get_for_model(Article)
        invalid_object_id = 999999
        response = self.client.post(
            f'/api/workflow/submit/{content_type.id}/{invalid_object_id}/'
        )
        self.assertEqual(response.status_code, 404)
    
    def test_large_comment_handling(self):
        """测试大评论内容的处理"""
        # 创建审批记录
        content_type = ContentType.objects.get_for_model(Article)
        record = ApprovalRecord.objects.create(
            flow=self.flow,
            content_type=content_type,
            object_id=self.article.id,
            created_by=self.admin_user,
            status='pending',
            current_node=self.node
        )
        
        # 创建任务分配
        assignment = ApprovalAssignment.objects.create(
            record=record,
            node=self.node,
            assigned_to=self.admin_user
        )
        
        # 测试大评论
        large_comment = 'x' * 10000  # 10KB的评论
        self.client.login(username='admin', password='admin123')
        response = self.client.post(
            f'/api/workflow/approve/{record.id}/',
            data={'comment': large_comment}
        )
        # 应该成功处理大评论
        self.assertEqual(response.status_code, 200)