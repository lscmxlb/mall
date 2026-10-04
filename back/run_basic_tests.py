#!/usr/bin/env python
import os
import sys
import django
from django.conf import settings

# 设置Django环境
sys.path.append('/root/.openclaw/workspace/code/django')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'django_project.settings')

django.setup()

from django.core.management import execute_from_command_line

if __name__ == '__main__':
    # 只运行基本功能测试
    execute_from_command_line(['manage.py', 'test', 'workflow.tests.test_basic_functionality', '--verbosity=2'])