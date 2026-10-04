#!/usr/bin/env python
import os
import sys
import django
from django.conf import settings

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 设置Django设置模块
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'django_project.settings')

# 配置Django
django.setup()

if __name__ == '__main__':
    from django.core.management import execute_from_command_line
    # 运行测试
    execute_from_command_line(['manage.py', 'test', 'workflow.tests', '--keepdb', '--verbosity=2'])