import unittest
"""
审批系统API端点测试
测试所有REST API接口的功能和安全性
"""

from django.test import TestCase, Client
from django.contrib.auth.models import User
from django.contrib.contenttypes.models import ContentType
from django.urls import reverse
from workflow.models import ApprovalFlow, ApprovalNode, ApprovalRecord, ApprovalLog, ApprovalAssignment
from articles.models import Article
from products.models import Product
import json


@unittest.skip('legacy 旧版工作流 API（processes/submit/approve）已被审批中心 API 取代，改由 tests_m4_workflow 覆盖')
class ApprovalAPIEndpointsTest(TestCase):
    """审批系统API端点测试"""
    
    def setUp(self):
        """测试前准备"""
        # 创建测试用户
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
            required=True
        )
        
        # 创建客户端
        self.client = Client()
    
    def test_approval_flow_list_api(self):
        """测试审批流程列表API"""
        # 未认证用户访问
        response = self.client.get('/api/workflow/processes/')
        self.assertEqual(response.status_code, 403)  # 需要认证
        
        # 认证用户访问
        self.client.login(username='admin', password='admin123')
        response = self.client.get('/api/workflow/processes/')
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIsInstance(data, list)
        self.assertGreaterEqual(len(data), 1)
    
    def test_approval_flow_create_api(self):
        """测试审批流程创建API"""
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
    
    def test_approval_flow_detail_api(self):
        """测试审批流程详情API"""
        self.client.login(username='admin', password='admin123')
        
        response = self.client.get(f'/api/workflow/processes/{self.flow.id}/')
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['id'], self.flow.id)
        self.assertEqual(data['name'], self.flow.name)
    
    def test_approval_flow_update_api(self):
        """测试审批流程更新API"""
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
    
    def test_approval_flow_delete_api(self):
        """测试审批流程删除API"""
        self.client.login(username='admin', password='admin123')
        
        response = self.client.delete(f'/api/workflow/processes/{self.flow.id}/')
        self.assertEqual(response.status_code, 204)
        
        # 验证已删除
        with self.assertRaises(ApprovalFlow.DoesNotExist):
            ApprovalFlow.objects.get(id=self.flow.id)
    
    def test_submit_for_approval_api(self):
        """测试提交审批API"""
        self.client.login(username='admin', password='admin123')
        
        content_type = ContentType.objects.get_for_model(Article)
        response = self.client.post(
            f'/api/workflow/submit/{content_type.id}/{self.article.id}/'
        )
        self.assertEqual(response.status_code, 201)
        data = response.json()
        self.assertEqual(data['status'], 'pending')
        self.assertEqual(data['created_by'], self.admin_user.id)
    
    def test_submit_duplicate_approval_api(self):
        """测试重复提交审批API"""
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
    
    def test_approve_request_api(self):
        """测试审批通过API"""
        self.client.login(username='admin', password='admin123')
        
        # 先提交审批
        content_type = ContentType.objects.get_for_model(Article)
        submit_response = self.client.post(
            f'/api/workflow/submit/{content_type.id}/{self.article.id}/'
        )
        self.assertEqual(submit_response.status_code, 201)
        record_id = submit_response.json()['id']
        
        # 执行审批通过
        approve_response = self.client.post(
            f'/api/workflow/approve/{record_id}/',
            data=json.dumps({'comment': '测试审批通过'}),
            content_type='application/json'
        )
        self.assertEqual(approve_response.status_code, 200)
        data = approve_response.json()
        self.assertEqual(data['status'], 'approved')
    
    def test_reject_request_api(self):
        """测试审批驳回API"""
        self.client.login(username='admin', password='admin123')
        
        # 先提交审批
        content_type = ContentType.objects.get_for_model(Article)
        submit_response = self.client.post(
            f'/api/workflow/submit/{content_type.id}/{self.article.id}/'
        )
        self.assertEqual(submit_response.status_code, 201)
        record_id = submit_response.json()['id']
        
        # 执行审批驳回
        reject_response = self.client.post(
            f'/api/workflow/reject/{record_id}/',
            data=json.dumps({'comment': '测试审批驳回'}),
            content_type='application/json'
        )
        self.assertEqual(reject_response.status_code, 200)
        data = reject_response.json()
        self.assertEqual(data['status'], 'rejected')
    
    def test_approval_record_list_api(self):
        """测试审批记录列表API"""
        self.client.login(username='admin', password='admin123')
        
        # 提交一个审批
        content_type = ContentType.objects.get_for_model(Article)
        self.client.post(f'/api/workflow/submit/{content_type.id}/{self.article.id}/')
        
        response = self.client.get('/api/workflow/records/')
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIsInstance(data, list)
        self.assertGreaterEqual(len(data), 1)
    
    def test_approval_log_list_api(self):
        """测试审批日志列表API"""
        self.client.login(username='admin', password='admin123')
        
        # 提交并审批一个记录
        content_type = ContentType.objects.get_for_model(Article)
        submit_response = self.client.post(
            f'/api/workflow/submit/{content_type.id}/{self.article.id}/'
        )
        record_id = submit_response.json()['id']
        
        self.client.post(
            f'/api/workflow/approve/{record_id}/',
            data=json.dumps({'comment': '测试日志'}),
            content_type='application/json'
        )
        
        response = self.client.get(f'/api/workflow/logs/{record_id}/')
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIsInstance(data, list)
        self.assertGreaterEqual(len(data), 1)
    
    def test_unauthorized_access(self):
        """测试未授权访问"""
        # 未登录用户尝试访问需要认证的API
        response = self.client.post('/api/workflow/processes/', {})
        self.assertEqual(response.status_code, 403)
        
        # 尝试操作不存在的记录
        self.client.login(username='admin', password='admin123')
        response = self.client.post('/api/workflow/approve/99999/')
        self.assertEqual(response.status_code, 404)
    
    def test_cross_user_security(self):
        """测试跨用户安全"""
        # 创建另一个用户的审批记录
        other_user = User.objects.create_user(
            username='other_user',
            password='other123'
        )
        
        # other_user提交审批
        self.client.login(username='other_user', password='other123')
        content_type = ContentType.objects.get_for_model(Article)
        submit_response = self.client.post(
            f'/api/workflow/submit/{content_type.id}/{self.article.id}/'
        )
        record_id = submit_response.json()['id']
        
        # admin用户尝试审批（应该失败，因为不是分配给他的）
        self.client.login(username='admin', password='admin123')
        approve_response = self.client.post(f'/api/workflow/approve/{record_id}/')
        self.assertEqual(approve_response.status_code, 403)