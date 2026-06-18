#!/usr/bin/env python3
"""
简单测试操作日志功能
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

def test_simple_audit():
    """测试简单的操作日志记录"""
    print("开始测试简单操作日志功能...")
    
    try:
        # 导入模型和工具函数
        from users.models import User
        from audit.models import OperationLog
        from audit.utils import log_action
        
        print("✓ 导入模型成功")
        
        # 创建测试用户
        username = f'test_simple_{int(time.time())}'
        user = User.objects.create_user(
            username=username,
            password='TestPass123!',
            name='简单测试用户',
            email=f'{username}@test.com'
        )
        print(f"✓ 创建测试用户: {username}")
        
        # 使用工具函数记录日志
        log_entry = log_action(
            user=user,
            action='CREATE',
            message=f'创建测试用户 {username}',
            category='data_op',
            level='AUDIT'
        )
        
        print(f"✓ 手动日志记录成功: ID={log_entry.id}")
        
        # 检查日志
        logs_count = OperationLog.objects.count()
        print(f"✓ 总日志数量: {logs_count}")
        
        if logs_count >= 1:
            latest_log = OperationLog.objects.order_by('-timestamp').first()
            print(f"✓ 最新日志: {latest_log.action} - {latest_log.description}")
            return True
        else:
            print("❌ 未检测到日志")
            return False
            
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == '__main__':
    import time
    success = test_simple_audit()
    sys.exit(0 if success else 1)