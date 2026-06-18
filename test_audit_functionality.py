#!/usr/bin/env python3
"""
测试操作日志功能
"""

import os
import sys
from pathlib import Path

# 添加项目路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

# 设置Django环境
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'django_project.settings')

try:
    import django
    django.setup()
except ImportError as e:
    print(f"Error setting up Django: {e}")
    sys.exit(1)

def test_audit_functionality():
    """测试操作日志功能"""
    print("开始测试操作日志功能...")
    
    try:
        # 导入模型
        from users.models import User
        from audit.models import OperationLog
        
        print("✓ 导入模型成功")
        
        # 创建测试用户
        import time
        username = f'test_audit_{int(time.time())}'
        user = User.objects.create_user(
            username=username,
            password='TestPass123!',
            name='测试审计用户',
            email=f'{username}@test.com'
        )
        print(f"✓ 创建测试用户: {username}")
        
        # 检查操作日志
        logs_before = OperationLog.objects.count()
        print(f"✓ 操作日志数量(创建前): {logs_before}")
        
        # 等待一下让信号处理完成
        import time
        time.sleep(1)
        
        # 再次查询，应该有创建用户的日志
        logs_after = OperationLog.objects.filter(user_id=user.id).count()
        print(f"✓ 用户相关日志数量: {logs_after}")
        
        if logs_after >= 1:
            latest_log = OperationLog.objects.filter(user_id=user.id).order_by('-timestamp').first()
            print(f"✓ 检测到操作日志: {latest_log.action} - {latest_log.description}")
            print(f"✓ 日志详情: 用户={latest_log.user}, 时间={latest_log.timestamp}")
            
            # 测试登录日志
            from django.contrib.auth import authenticate
            authenticated_user = authenticate(username=username, password='TestPass123!')
            if authenticated_user:
                print("✓ 用户认证成功")
                
                # 检查登录日志
                login_logs = OperationLog.objects.filter(
                    user=authenticated_user, 
                    action='LOGIN'
                ).count()
                print(f"✓ 登录日志数量: {login_logs}")
                
                if login_logs >= 1:
                    print("✓ 登录日志记录成功")
                else:
                    print("⚠️  登录日志未记录")
            else:
                print("❌ 用户认证失败")
                
        else:
            print("❌ 未检测到用户创建日志")
            
        return True
        
    except Exception as e:
        print(f"❌ 操作日志测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == '__main__':
    success = test_audit_functionality()
    sys.exit(0 if success else 1)