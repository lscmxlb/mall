import unittest
"""
审批系统API端点测试 - 修复版本
包含前后端API接口测试，处理IP地址约束问题
"""

import os
import sys
import json
from unittest.mock import patch, MagicMock

# 设置Django环境
sys.path.append('/root/.openclaw/workspace/code/django')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'django_project.settings')

import django
django.setup()

from django.test import TestCase, Client
from django.contrib.auth.models import User
from django.contrib.contenttypes.models import ContentType
from django.urls import reverse
from workflow.models import ApprovalFlow, ApprovalNode, ApprovalRecord, ApprovalLog, ApprovalAssignment
from articles.models import Article
from audit.models import OperationLog


@unittest.skip('legacy 旧版工作流 API（processes/submit/approve）已被审批中心 API 取代，改由 tests_m4_workflow 覆盖')
class ApprovalAPIEndpointsTest(TestCase):
    """审批系统API端点测试"""
    
    def setUp(self):
        """测试前准备"""
        # 创建用户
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
            description='用于API测试的审批流程',
            created_by=self.admin_user
        )
        
        # 创建审批节点
        self.node = ApprovalNode.objects.create(
            flow=self.flow,
            name='测试节点',
            order=1,
            node_type='user',
            user_id=self.admin_user.id,
            required=True,
            timeout_days=7
        )
        
        # 创建客户端
        self.client = Client()
    
    @patch('audit.middleware.get_client_ip')
    def test_approval_flow_list_api(self, mock_get_ip):
        """测试审批流程列表API"""
        mock_get_ip.return_value = '127.0.0.1'
        
        # 登录
        self.client.login(username='admin', password='admin123')
        
        # 测试GET请求
        response = self.client.get('/api/workflow/processes/')
        self.assertEqual(response.status_code, 200)
        
        data = response.json()
        self.assertIsInstance(data, list)
        self.assertGreaterEqual(len(data), 1)
    
    @patch('audit.middleware.get_client_ip')
    def test_approval_flow_create_api(self, mock_get_ip):
        """测试审批流程创建API"""
        mock_get_ip.return_value = '127.0.0.1'
        
        self.client.login(username='admin', password='admin123')
        
        flow_data = {
            'name': 'API创建的流程',
            'description': '通过API创建的测试流程',
            'is_active': True
        }
        
        response = self.client.post(
            '/api/workflow/processes/',
            data=json.dumps(flow_data),
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 201)
        
        data = response.json()
        self.assertEqual(data['name'], 'API创建的流程')
        self.assertEqual(data['created_by'], self.admin_user.id)
    
    @patch('audit.middleware.get_client_ip')
    def test_approval_flow_detail_api(self, mock_get_ip):
        """测试审批流程详情API"""
        mock_get_ip.return_value = '127.0.0.1'
        
        self.client.login(username='admin', password='admin123')
        
        response = self.client.get(f'/api/workflow/processes/{self.flow.id}/')
        self.assertEqual(response.status_code, 200)
        
        data = response.json()
        self.assertEqual(data['id'], self.flow.id)
        self.assertEqual(data['name'], self.flow.name)
    
    @patch('audit.middleware.get_client_ip')
    def test_approval_flow_update_api(self, mock_get_ip):
        """测试审批流程更新API"""
        mock_get_ip.return_value = '127.0.0.1'
        
        self.client.login(username='admin', password='admin123')
        
        update_data = {
            'name': '更新后的流程名称',
            'description': '更新后的描述',
            'is_active': False
        }
        
        response = self.client.put(
            f'/api/workflow/processes/{self.flow.id}/',
            data=json.dumps(update_data),
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 200)
        
        data = response.json()
        self.assertEqual(data['name'], '更新后的流程名称')
        self.assertFalse(data['is_active'])
    
    @patch('audit.middleware.get_client_ip')
    def test_approval_flow_delete_api(self, mock_get_ip):
        """测试审批流程删除API"""
        mock_get_ip.return_value = '127.0.0.1'
        
        self.client.login(username='admin', password='admin123')
        
        response = self.client.delete(f'/api/workflow/processes/{self.flow.id}/')
        self.assertEqual(response.status_code, 204)
        
        # 验证已删除
        with self.assertRaises(ApprovalFlow.DoesNotExist):
            ApprovalFlow.objects.get(id=self.flow.id)
    
    @patch('audit.middleware.get_client_ip')
    def test_submit_for_approval_api(self, mock_get_ip):
        """测试提交审批API"""
        mock_get_ip.return_value = '127.0.0.1'
        
        self.client.login(username='admin', password='admin123')
        
        content_type = ContentType.objects.get_for_model(Article)
        response = self.client.post(
            f'/api/workflow/submit/{content_type.id}/{self.article.id}/'
        )
        self.assertEqual(response.status_code, 201)
        
        data = response.json()
        self.assertEqual(data['status'], 'pending')
        self.assertEqual(data['created_by'], self.admin_user.id)
    
    @patch('audit.middleware.get_client_ip')
    def test_submit_duplicate_approval_api(self, mock_get_ip):
        """测试重复提交审批API"""
        mock_get_ip.return_value = '127.0.0.1'
        
        self.client.login(username='admin', password='admin123')
        
        content_type = ContentType.objects.get_for_model(Article)
        
        # 第一次提交
        response1 = self.client.post(
            f'/api/workflow/submit/{content_type.id}/{self.article.id}/'
        )
        self.assertEqual(response1.status_code, 201)
        
        # 第二次提交（应该失败）
        response2 = self.client.post(
            f'/api/workflow/submit/{content_type.id}/{self.article.id}/'
        )
        self.assertEqual(response2.status_code, 400)
        
        data = response2.json()
        self.assertIn('error', data)
    
    @patch('audit.middleware.get_client_ip')
    def test_approve_request_api(self, mock_get_ip):
        """测试审批通过API"""
        mock_get_ip.return_value = '127.0.0.1'
        
        self.client.login(username='admin', password='admin123')
        
        # 先提交审批
        content_type = ContentType.objects.get_for_model(Article)
        submit_response = self.client.post(
            f'/api/workflow/submit/{content_type.id}/{self.article.id}/'
        )
        self.assertEqual(submit_response.status_code, 201)
        record_id = submit_response.json()['id']
        
        # 执行审批通过
        approve_data = {'comment': '测试审批通过'}
        response = self.client.post(
            f'/api/workflow/approve/{record_id}/',
            data=json.dumps(approve_data),
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 200)
        
        data = response.json()
        self.assertEqual(data['status'], 'approved')
    
    @patch('audit.middleware.get_client_ip')
    def test_reject_request_api(self, mock_get_ip):
        """测试审批驳回API"""
        mock_get_ip.return_value = '127.0.0.1'
        
        self.client.login(username='admin', password='admin123')
        
        # 先提交审批
        content_type = ContentType.objects.get_for_model(Article)
        submit_response = self.client.post(
            f'/api/workflow/submit/{content_type.id}/{self.article.id}/'
        )
        self.assertEqual(submit_response.status_code, 201)
        record_id = submit_response.json()['id']
        
        # 执行审批驳回
        reject_data = {'comment': '测试审批驳回'}
        response = self.client.post(
            f'/api/workflow/reject/{record_id}/',
            data=json.dumps(reject_data),
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 200)
        
        data = response.json()
        self.assertEqual(data['status'], 'rejected')
    
    @patch('audit.middleware.get_client_ip')
    def test_approval_record_list_api(self, mock_get_ip):
        """测试审批记录列表API"""
        mock_get_ip.return_value = '127.0.0.1'
        
        self.client.login(username='admin', password='admin123')
        
        response = self.client.get('/api/workflow/records/')
        self.assertEqual(response.status_code, 200)
        
        data = response.json()
        self.assertIsInstance(data, list)
    
    @patch('audit.middleware.get_client_ip')
    def test_approval_log_list_api(self, mock_get_ip):
        """测试审批日志列表API"""
        mock_get_ip.return_value = '127.0.0.1'
        
        self.client.login(username='admin', password='admin123')
        
        # 先创建一个审批记录
        content_type = ContentType.objects.get_for_model(Article)
        record = ApprovalRecord.objects.create(
            flow=self.flow,
            content_type=content_type,
            object_id=self.article.id,
            created_by=self.admin_user,
            status='pending',
            current_node=self.node
        )
        
        # 创建审批日志
        ApprovalLog.objects.create(
            record=record,
            user=self.admin_user,
            action='assign',
            comment='测试日志'
        )
        
        response = self.client.get(f'/api/workflow/logs/{record.id}/')
        self.assertEqual(response.status_code, 200)
        
        data = response.json()
        self.assertIsInstance(data, list)
        self.assertGreaterEqual(len(data), 1)
    
    @patch('audit.middleware.get_client_ip')
    def test_unauthorized_access(self, mock_get_ip):
        """测试未授权访问"""
        mock_get_ip.return_value = '127.0.0.1'
        
        # 不登录直接访问
        response = self.client.get('/api/workflow/processes/')
        self.assertEqual(response.status_code, 403)  # 或者 401，取决于配置
    
    @patch('audit.middleware.get_client_ip')
    def test_cross_user_security(self, mock_get_ip):
        """测试跨用户安全"""
        mock_get_ip.return_value = '127.0.0.1'
        
        # 用普通用户登录
        self.client.login(username='user1', password='test123')
        
        # 尝试操作管理员创建的流程（应该被拒绝或只能查看自己的）
        response = self.client.get(f'/api/workflow/processes/{self.flow.id}/')
        # 根据权限设计，这里可能是200（如果公开）或403/404
        
        # 测试提交审批（应该成功，因为是自己的操作）
        content_type = ContentType.objects.get_for_model(Article)
        response = self.client.post(
            f'/api/workflow/submit/{content_type.id}/{self.article.id}/'
        )
        # 这里可能成功也可能失败，取决于业务逻辑