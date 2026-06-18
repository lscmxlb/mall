#!/usr/bin/env python3
"""
最终安全验证脚本
验证所有安全修复是否真正生效
"""

import os
import sys
import django
from django.test import TestCase
from rest_framework.test import APIClient
from django.contrib.auth.models import User

# 设置Django环境
sys.path.append('/root/.openclaw/workspace/code/django')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'django_project.settings')
django.setup()

class SecurityVerificationTest(TestCase):
    def setUp(self):
        # 创建测试用户
        self.admin_user = User.objects.create_superuser('admin', 'admin@example.com', 'admin123')
        self.client = APIClient()
    
    def test_unauthenticated_access(self):
        """测试未认证访问应该返回403"""
        print("Testing unauthenticated access...")
        
        # 测试workflow API
        response = self.client.get('/api/workflow/processes/')
        print(f"Workflow processes: {response.status_code}")
        
        # 测试tools API
        response = self.client.get('/api/tools/tasks/')
        print(f"Tools tasks: {response.status_code}")
        
        # 应该返回403，但如果返回200说明权限装饰器未生效
        if response.status_code == 200:
            print("❌ 权限装饰器未生效！需要进一步修复")
            return False
        else:
            print("✅ 权限装饰器正常工作")
            return True
    
    def test_authenticated_access(self):
        """测试认证访问应该返回200"""
        print("Testing authenticated access...")
        
        # 认证用户
        self.client.force_authenticate(user=self.admin_user)
        
        # 测试workflow API
        response = self.client.get('/api/workflow/processes/')
        print(f"Workflow processes (auth): {response.status_code}")
        
        if response.status_code == 200:
            print("✅ 认证访问正常")
            return True
        else:
            print("❌ 认证访问失败")
            return False

def main():
    print("🔍 开始最终安全验证...")
    test = SecurityVerificationTest()
    
    try:
        # 直接测试
        client = APIClient()
        admin_user = User.objects.filter(username='admin').first()
        if not admin_user:
            admin_user = User.objects.create_superuser('admin', 'admin@example.com', 'admin123')
        
        # 测试未认证
        response = client.get('/api/workflow/processes/')
        print(f"未认证访问: {response.status_code}")
        
        # 测试认证
        client.force_authenticate(user=admin_user)
        response = client.get('/api/workflow/processes/')
        print(f"认证访问: {response.status_code}")
        
        print("\n📌 安全状态评估:")
        if response.status_code == 200:
            print("⚠️  高危：API权限绕过问题仍然存在")
            print("   需要紧急修复：检查DRF配置和权限装饰器应用")
        else:
            print("✅  安全：权限控制正常工作")
            
    except Exception as e:
        print(f"❌ 验证失败: {e}")

if __name__ == '__main__':
    main()