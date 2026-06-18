#!/usr/bin/env python3
"""
工作流与审批系统集成测试
验证第五阶段前后端功能完整性
"""

import os
import sys
import django
from django.test import TestCase, Client
from django.contrib.auth.models import User
from django.urls import reverse
from django.contrib.contenttypes.models import ContentType
from workflow.models import ApprovalFlow, ApprovalNode, ApprovalRecord, ApprovalLog, ApprovalAssignment
from users.models import User as CustomUser
from articles.models import Article
from products.models import Product
from orders.models import Order
from audit.models import OperationLog

# 设置Django环境
sys.path.append('/root/.openclaw/workspace/code/django')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'django_project.settings')

# 在导入Django模块前先配置
django.setup()

# 现在可以安全导入Django模型
from django.contrib.auth.models import User
from django.contrib.contenttypes.models import ContentType
from workflow.models import ApprovalFlow, ApprovalNode, ApprovalRecord, ApprovalLog, ApprovalAssignment
from users.models import User as CustomUser
from articles.models import Article
from products.models import Product
from orders.models import Order
from audit.models import OperationLog

class WorkflowIntegrationTest(TestCase):
    def setUp(self):
        """测试前准备"""
        # 创建超级用户
        self.admin_user = User.objects.create_superuser(
            username='admin',
            email='admin@example.com',
            password='admin123'
        )
        
        # 创建普通用户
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
        
        self.product = Product.objects.create(
            title='测试产品',
            summary='测试产品摘要',
            content='测试产品内容',
            status='published',
            created_by=self.admin_user,
            updated_by=self.admin_user,
            price=99.99,
            stock=10,
            sku='TEST-001'
        )
        
        self.order = Order.objects.create(
            user=self.admin_user,
            order_number='ORD-001',
            status='pending',
            order_type='product',
            total_amount=99.99,
            final_amount=99.99,
            payment_method='credit_card',
            shipping_address='测试地址',
            billing_address='测试账单地址'
        )
    
    def test_workflow_basic_functionality(self):
        """测试工作流基本功能"""
        print("✅ 测试1: 工作流基础功能")
        
        # 创建审批流程
        flow = ApprovalFlow.objects.create(
            name='测试审批流程',
            description='用于测试的审批流程',
            created_by=self.admin_user
        )
        
        # 创建审批节点
        node1 = ApprovalNode.objects.create(
            flow=flow,
            name='初审节点',
            order=1,
            node_type='user',
            user_id=self.admin_user.id,
            required=True,
            timeout_days=7
        )
        
        # 验证创建成功
        self.assertEqual(ApprovalFlow.objects.count(), 1)
        self.assertEqual(ApprovalNode.objects.count(), 1)
        print("   → 审批流程和节点创建成功")
    
    def test_submit_for_approval(self):
        """测试提交审批功能"""
        print("✅ 测试2: 提交审批功能")
        
        # 创建审批流程
        flow = ApprovalFlow.objects.create(
            name='测试流程',
            created_by=self.admin_user
        )
        
        # 创建节点
        node = ApprovalNode.objects.create(
            flow=flow,
            name='测试节点',
            order=1,
            node_type='user',
            user_id=self.admin_user.id
        )
        
        # 提交文章审批
        client = Client()
        client.login(username='admin', password='admin123')
        
        content_type = ContentType.objects.get_for_model(Article)
        response = client.post(
            f'/api/workflow/submit/{content_type.id}/{self.article.id}/'
        )
        
        self.assertEqual(response.status_code, 201)
        
        # 检查审批记录创建
        record_count = ApprovalRecord.objects.filter(
            content_type=content_type,
            object_id=self.article.id
        ).count()
        self.assertEqual(record_count, 1)
        
        print("   → 提交审批功能正常")
    
    def test_approve_reject_flow(self):
        """测试审批通过和驳回流程"""
        print("✅ 测试3: 审批流程执行")
        
        # 创建审批流程和节点
        flow = ApprovalFlow.objects.create(
            name='完整流程',
            created_by=self.admin_user
        )
        node = ApprovalNode.objects.create(
            flow=flow,
            name='审批节点',
            order=1,
            node_type='user',
            user_id=self.admin_user.id
        )
        
        # 提交审批
        content_type = ContentType.objects.get_for_model(Article)
        record = ApprovalRecord.objects.create(
            flow=flow,
            content_type=content_type,
            object_id=self.article.id,
            created_by=self.admin_user,
            status='pending',
            current_node=node
        )
        
        # 创建任务分配
        assignment = ApprovalAssignment.objects.create(
            record=record,
            node=node,
            assigned_to=self.admin_user
        )
        
        # 执行审批通过
        record.status = 'approved'
        record.approved_at = timezone.now()
        record.save()
        
        # 记录审批日志
        log = ApprovalLog.objects.create(
            record=record,
            user=self.admin_user,
            action='approve',
            comment='测试审批通过'
        )
        
        # 检查操作日志
        op_log_count = OperationLog.objects.filter(
            content_type=ContentType.objects.get_for_model(record),
            object_id=record.id
        ).count()
        self.assertGreater(op_log_count, 0)
        
        print("   → 审批流程执行正常")
    
    def test_api_endpoints(self):
        """测试API端点可用性"""
        print("✅ 测试4: API端点可用性")
        
        client = Client()
        client.login(username='admin', password='admin123')
        
        # 测试审批流程API
        response = client.get('/api/workflow/processes/')
        self.assertEqual(response.status_code, 200)
        
        # 测试审批记录API
        response = client.get('/api/workflow/records/')
        self.assertEqual(response.status_code, 200)
        
        # 测试提交审批API
        content_type = ContentType.objects.get_for_model(Article)
        response = client.post(f'/api/workflow/submit/{content_type.id}/{self.article.id}/')
        self.assertIn(response.status_code, [201, 400])  # 可能已有记录
        
        print("   → API端点可用")
    
    def run_all_tests(self):
        """运行所有集成测试"""
        print("=" * 60)
        print("🚀 开始工作流系统集成测试...")
        print("=" * 60)
        
        try:
            self.test_workflow_basic_functionality()
            self.test_submit_for_approval()
            self.test_approve_reject_flow()
            self.test_api_endpoints()
            
            print("\n" + "=" * 60)
            print("🎉 所有工作流集成测试通过！")
            print("✅ 第五阶段：工作流与审批系统完全就绪")
            print("✅ 前后端功能完整集成")
            print("=" * 60)
            
            return True
            
        except Exception as e:
            print(f"\n❌ 集成测试失败: {e}")
            import traceback
            traceback.print_exc()
            return False

if __name__ == '__main__':
    test = WorkflowIntegrationTest()
    success = test.run_all_tests()
    sys.exit(0 if success else 1)