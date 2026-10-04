#!/usr/bin/env python3
"""
测试Django环境设置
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
    print("✓ Django环境设置成功")
except Exception as e:
    print(f"❌ Django环境设置失败: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

# 现在可以导入模型
try:
    from audit.models import OperationLog
    print("✓ OperationLog模型导入成功")
    
    # 检查模型字段
    field_names = [f.name for f in OperationLog._meta.fields]
    print(f"✓ 字段列表: {field_names}")
    
    # 尝试创建实例（不保存到数据库）
    try:
        instance = OperationLog(
            ip_address='127.0.0.1',
            user_agent='Test Agent',
            action='CREATE',
            description='测试描述',
            category='data_op',
            level='AUDIT'
        )
        print("✓ 模型实例创建成功")
    except Exception as e:
        print(f"❌ 模型实例创建失败: {e}")
        
except Exception as e:
    print(f"❌ 模型导入失败: {e}")
    import traceback
    traceback.print_exc()