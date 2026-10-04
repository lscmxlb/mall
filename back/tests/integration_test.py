#!/usr/bin/env python3
"""
最终集成测试脚本
验证整个Django管理后台系统的完整性和各模块协同工作
"""

import os
import sys
import django
from django.test import TestCase, Client
from django.contrib.auth.models import User
from django.urls import reverse
from users.models import User as CustomUser
from roles.models import Role
from audit.models import OperationLog
from articles.models import Article
from products.models import Product
from orders.models import Order
from batch.models import BatchOperation, SystemConfig

# 设置Django环境
sys.path.append('/root/.openclaw/workspace/code/django')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'django_project.settings')

# 在导入Django模块前先配置
django.setup()

# 现在可以安全导入Django模型
from django.contrib.auth.models import User
from users.models import User as CustomUser
from roles.models import Role
from audit.models import OperationLog
from articles.models import Article
from products.models import Product
from orders.models import Order
from batch.models import BatchOperation, SystemConfig

class IntegrationTest(TestCase):
    def setUp(self):
        """测试前准备"""
        # 创建超级用户
        self.admin_user = User.objects.create_superuser(
            username='admin',
            email='admin@example.com',
            password='admin123'
        )
        
        # 创建普通用户
        self.regular_user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='test123'
        )
        
        # 创建角色
        self.admin_role = Role.objects.create(
            name='管理员',
            description='系统管理员角色'
        )
        
        # 分配角色给用户
        self.admin_user.groups.add(self.admin_role)
        self.regular_user.groups.add(self.admin_role)
        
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
    
    def test_system_health(self):
        """测试系统健康状态"""
        print("✅ 测试1: 系统健康检查")
        
        # 检查用户是否存在
        self.assertEqual(User.objects.count(), 2)
        self.assertEqual(CustomUser.objects.count(), 2)
        
        # 检查角色是否存在
        self.assertEqual(Role.objects.count(), 1)
        
        # 检查核心模型数据
        self.assertEqual(Article.objects.count(), 1)
        self.assertEqual(Product.objects.count(), 1)
        self.assertEqual(Order.objects.count(), 1)
        
        print("   → 所有核心模型数据正常")
    
    def test_api_endpoints(self):
        """测试API端点可用性"""
        print("✅ 测试2: API端点可用性")
        
        client = Client()
        client.login(username='admin', password='admin123')
        
        # 测试用户API
        response = client.get('/api/users/')
        self.assertEqual(response.status_code, 200)
        self.assertIn('results', response.json())
        
        # 测试角色API
        response = client.get('/api/roles/')
        self.assertEqual(response.status_code, 200)
        
        # 测试操作日志API
        response = client.get('/api/audit/logs/')
        self.assertEqual(response.status_code, 200)
        
        # 测试文章API
        response = client.get('/api/articles/')
        self.assertEqual(response.status_code, 200)
        
        # 测试产品API
        response = client.get('/api/products/')
        self.assertEqual(response.status_code, 200)
        
        # 测试订单API
        response = client.get('/api/orders/')
        self.assertEqual(response.status_code, 200)
        
        # 测试批量操作API
        response = client.get('/api/batch/batch-operations/')
        self.assertEqual(response.status_code, 200)
        
        print("   → 所有API端点可用")
    
    def test_module_integration(self):
        """测试模块间集成"""
        print("✅ 测试3: 模块集成测试")
        
        client = Client()
        client.login(username='admin', password='admin123')
        
        # 创建新文章并检查日志记录
        article_data = {
            'title': '集成测试文章',
            'summary': '集成测试摘要',
            'content': '集成测试内容',
            'status': 'draft',
            'created_by': self.admin_user.id
        }
        
        response = client.post('/api/articles/create/', article_data, content_type='application/json')
        self.assertEqual(response.status_code, 201)
        
        # 检查操作日志是否记录了文章创建
        log_count_before = OperationLog.objects.filter(
            action='CREATE',
            content_type__model='article'
        ).count()
        
        # 创建文章后应该有日志记录
        self.assertGreater(log_count_before, 0)
        
        print("   → 操作日志与内容管理模块集成正常")
    
    def test_batch_operations(self):
        """测试批量操作功能"""
        print("✅ 测试4: 批量操作功能")
        
        client = Client()
        client.login(username='admin', password='admin123')
        
        # 创建批量操作
        batch_data = {
            'operation_type': 'delete',
            'total_items': 1,
            'description': '集成测试批量删除'
        }
        
        response = client.post('/api/batch/batch-operations/create/', batch_data, content_type='application/json')
        self.assertEqual(response.status_code, 201)
        
        # 检查批量操作创建成功
        batch_operation_id = response.json()['id']
        batch_operation = BatchOperation.objects.get(id=batch_operation_id)
        self.assertEqual(batch_operation.status, 'pending')
        
        print("   → 批量操作创建功能正常")
    
    def test_system_config(self):
        """测试系统配置功能"""
        print("✅ 测试5: 系统配置功能")
        
        client = Client()
        client.login(username='admin', password='admin123')
        
        # 创建系统配置
        config_data = {
            'key': 'test_config_key',
            'value': {'test': 'value', 'number': 42},
            'description': '测试配置'
        }
        
        response = client.post('/api/batch/system-configs/create/', config_data, content_type='application/json')
        self.assertEqual(response.status_code, 201)
        
        # 检查配置创建成功
        config = SystemConfig.objects.get(key='test_config_key')
        self.assertEqual(config.value['test'], 'value')
        
        print("   → 系统配置管理功能正常")
    
    def test_complete_workflow(self):
        """测试完整工作流"""
        print("✅ 测试6: 完整工作流测试")
        
        client = Client()
        client.login(username='admin', password='admin123')
        
        # 1. 创建文章
        article_data = {
            'title': '完整工作流测试文章',
            'summary': '完整工作流测试摘要',
            'content': '完整工作流测试内容',
            'status': 'published',
            'created_by': self.admin_user.id
        }
        response = client.post('/api/articles/create/', article_data, content_type='application/json')
        self.assertEqual(response.status_code, 201)
        article_id = response.json()['id']
        
        # 2. 更新文章
        update_data = {'title': '更新后的标题'}
        response = client.put(f'/api/articles/{article_id}/update/', update_data, content_type='application/json')
        self.assertEqual(response.status_code, 200)
        
        # 3. 创建订单
        order_data = {
            'user': self.admin_user.id,
            'order_type': 'product',
            'total_amount': 100.00,
            'final_amount': 100.00,
            'payment_method': 'credit_card',
            'shipping_address': '完整工作流地址',
            'billing_address': '完整工作流账单地址'
        }
        response = client.post('/api/orders/create/', order_data, content_type='application/json')
        self.assertEqual(response.status_code, 201)
        
        # 4. 创建批量操作
        batch_data = {
            'operation_type': 'enable',
            'total_items': 1,
            'description': '完整工作流测试'
        }
        response = client.post('/api/batch/batch-operations/create/', batch_data, content_type='application/json')
        self.assertEqual(response.status_code, 201)
        
        print("   → 完整工作流测试通过")
    
    def run_all_tests(self):
        """运行所有集成测试"""
        print("=" * 60)
        print("🚀 开始最终集成测试...")
        print("=" * 60)
        
        try:
            self.test_system_health()
            self.test_api_endpoints()
            self.test_module_integration()
            self.test_batch_operations()
            self.test_system_config()
            self.test_complete_workflow()
            
            print("\n" + "=" * 60)
            print("🎉 所有集成测试通过！")
            print("✅ 整个Django管理后台系统完全就绪")
            print("✅ 用户管理、角色管理、操作日志、内容管理、批量操作全部集成正常")
            print("=" * 60)
            
            return True
            
        except Exception as e:
            print(f"\n❌ 集成测试失败: {e}")
            return False

if __name__ == '__main__':
    test = IntegrationTest()
    success = test.run_all_tests()
    sys.exit(0 if success else 1)