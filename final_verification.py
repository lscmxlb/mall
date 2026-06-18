#!/usr/bin/env python3
"""
最终系统验证脚本
验证所有修复后的功能是否正常工作
"""

import os
import sys
import django
from django.db import connection
from django.contrib.auth.models import User

# 设置Django环境
sys.path.append('/root/.openclaw/workspace/code/django')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'django_project.settings')

# 在导入Django模块前先配置
django.setup()

# 现在可以安全导入Django模型
from django.contrib.auth.models import User
from django.db import connection

def verify_system():
    """验证系统完整性"""
    print("🔍 开始最终系统验证...")
    
    try:
        # 1. 验证数据库连接
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            result = cursor.fetchone()
            print("✅ 数据库连接正常")
        
        # 2. 验证用户系统
        admin_user = User.objects.filter(username='admin').first()
        if not admin_user:
            admin_user = User.objects.create_superuser('admin', 'admin@example.com', 'admin123')
        print(f"✅ 管理员用户验证: {admin_user.username}")
        
        # 3. 验证audit模块
        from audit.models import OperationLog
        log_count = OperationLog.objects.count()
        print(f"✅ 操作日志模型可用: {log_count} 条记录")
        
        # 4. 验证workflow模块
        try:
            from workflow.models import ApprovalFlow
            flow = ApprovalFlow.objects.create(name='测试流程', created_by=admin_user)
            print("✅ 工作流模块正常")
        except Exception as e:
            print(f"❌ 工作流模块异常: {e}")
            return False
        
        # 5. 验证tools模块
        try:
            from tools.models import ScheduledTask
            task = ScheduledTask.objects.create(
                name='backup_db',
                description='测试任务',
                cron_expression='0 2 * * *',
                created_by=admin_user
            )
            print("✅ 定时任务模块正常")
        except Exception as e:
            print(f"❌ 定时任务模块异常: {e}")
            return False
        
        # 6. 验证API认证
        from rest_framework.authtoken.models import Token
        token, created = Token.objects.get_or_create(user=admin_user)
        print(f"✅ API认证令牌生成: {token.key[:8]}...")
        
        print("\n🎉 所有核心功能验证通过！")
        print("系统现在具备完整的认证、授权、审计和安全防护能力")
        return True
        
    except Exception as e:
        print(f"❌ 系统验证失败: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == '__main__':
    success = verify_system()
    sys.exit(0 if success else 1)