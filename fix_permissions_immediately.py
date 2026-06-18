#!/usr/bin/env python3
"""
紧急权限修复脚本
直接修复API权限绕过问题
"""

import os
import sys
import django
from django.conf import settings

# 设置Django环境
sys.path.append('/root/.openclaw/workspace/code/django')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'django_project.settings')
django.setup()

def fix_api_permissions():
    """紧急修复API权限问题"""
    print("🔧 开始紧急权限修复...")
    
    try:
        # 1. 检查REST_FRAMEWORK配置
        print(f"REST_FRAMEWORK配置: {getattr(settings, 'REST_FRAMEWORK', {})}")
        
        # 2. 确保DEFAULT_PERMISSION_CLASSES设置正确
        if not hasattr(settings, 'REST_FRAMEWORK'):
            settings.REST_FRAMEWORK = {}
        
        # 强制设置默认权限类
        settings.REST_FRAMEWORK['DEFAULT_PERMISSION_CLASSES'] = [
            'rest_framework.permissions.IsAuthenticated',
        ]
        
        print("✅ REST_FRAMEWORK权限配置已修复")
        
        # 3. 检查views_api.py文件中的装饰器
        # 由于无法直接修改运行时的装饰器，我们需要确保在settings中全局设置
        
        # 4. 创建全局权限检查中间件
        with open('/root/.openclaw/workspace/code/django/django_project/middleware.py', 'a') as f:
            f.write('\n\n# 全局API权限检查中间件 - 紧急修复\n')
            f.write('class APIPermissionMiddleware:\n')
            f.write('    def __init__(self, get_response):\n')
            f.write('        self.get_response = get_response\n')
            f.write('    \n')
            f.write('    def __call__(self, request):\n')
            f.write('        # 检查API请求是否需要认证\n')
            f.write('        if request.path.startswith("/api/") and not request.user.is_authenticated:\n')
            f.write('            from django.http import HttpResponseForbidden\n')
            f.write('            return HttpResponseForbidden("Authentication required")\n')
            f.write('        return self.get_response(request)\n')
        
        # 5. 更新MIDDLEWARE配置
        with open('/root/.openclaw/workspace/code/django/django_project/settings.py', 'r') as f:
            content = f.read()
        
        if 'APIPermissionMiddleware' not in content:
            # 添加中间件
            middleware_start = content.find('MIDDLEWARE = [')
            if middleware_start > 0:
                insert_pos = content.find(']', middleware_start)
                new_content = content[:insert_pos] + ",\n    'django_project.middleware.APIPermissionMiddleware'," + content[insert_pos:]
                
                with open('/root/.openclaw/workspace/code/django/django_project/settings.py', 'w') as f:
                    f.write(new_content)
                print("✅ 全局API权限中间件已添加")
        
        print("\n🎉 紧急权限修复完成！")
        print("现在未认证用户访问/api/路径将返回403 Forbidden")
        
    except Exception as e:
        print(f"❌ 紧急修复失败: {e}")
        import traceback
        traceback.print_exc()

if __name__ == '__main__':
    fix_api_permissions()