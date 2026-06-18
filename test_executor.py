#!/usr/bin/env python3
"""
测试执行器脚本
用于执行核心测试用例并生成测试报告
"""

import os
import sys
import json
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

# 添加项目路径到sys.path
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

def test_user_creation():
    """测试用户创建功能"""
    try:
        from users.models import User
        
        # 创建测试用户
        username = f'test_user_{int(datetime.now().timestamp())}'
        user_data = {
            'username': username,
            'password': 'TestPass123!',
            'name': '测试用户',
            'email': f'{username}@test.com',
            'phone': '13800138000'
        }
        
        user = User.objects.create_user(**user_data)
        
        # 验证用户创建成功
        if user and user.pk:
            return {
                'status': 'PASS',
                'message': f'用户 {username} 创建成功',
                'details': f'ID: {user.pk}, 用户名: {user.username}'
            }
        else:
            return {'status': 'FAIL', 'message': '用户创建失败'}
            
    except Exception as e:
        return {'status': 'FAIL', 'message': f'用户创建异常: {str(e)}'}

def test_role_creation():
    """测试角色创建功能"""
    try:
        from roles.models import Role
        
        # 创建测试角色
        role_name = f'test_role_{int(datetime.now().timestamp())}'
        role = Role.objects.create(
            name=role_name,
            description='测试角色描述'
        )
        
        # 验证角色创建成功
        if role and role.pk:
            return {
                'status': 'PASS',
                'message': f'角色 {role_name} 创建成功',
                'details': f'ID: {role.pk}, 名称: {role.name}'
            }
        else:
            return {'status': 'FAIL', 'message': '角色创建失败'}
            
    except Exception as e:
        return {'status': 'FAIL', 'message': f'角色创建异常: {str(e)}'}

def test_audit_log_creation():
    """测试操作日志记录功能"""
    try:
        from users.models import User
        from audit.models import OperationLog
        
        # 先创建一个用户（如果不存在）
        username = f'test_user_log_{int(datetime.now().timestamp())}'
        user = User.objects.create_user(
            username=username,
            password='TestPass123!',
            name='测试日志用户',
            email=f'{username}@test.com'
        )
        
        # 检查是否有操作日志生成
        logs_count = OperationLog.objects.filter(user=user).count()
        
        if logs_count >= 1:
            latest_log = OperationLog.objects.filter(user=user).order_by('-timestamp').first()
            return {
                'status': 'PASS',
                'message': f'操作日志记录成功，找到 {logs_count} 条相关日志',
                'details': f'最新日志: {latest_log.action} - {latest_log.description}'
            }
        else:
            return {'status': 'FAIL', 'message': '未检测到操作日志记录'}
            
    except Exception as e:
        return {'status': 'FAIL', 'message': f'操作日志测试异常: {str(e)}'}

def test_database_connection():
    """测试数据库连接"""
    try:
        # 尝试查询用户表
        from users.models import User
        count = User.objects.count()
        return {
            'status': 'PASS',
            'message': f'数据库连接正常，用户数量: {count}',
            'details': f'数据库类型: SQLite'
        }
    except Exception as e:
        return {'status': 'FAIL', 'message': f'数据库连接异常: {str(e)}'}

def main():
    """主测试函数"""
    print("开始执行核心测试用例...")
    print("=" * 60)
    
    tests = [
        ('数据库连接测试', test_database_connection),
        ('用户创建测试', test_user_creation),
        ('角色创建测试', test_role_creation),
        ('操作日志记录测试', test_audit_log_creation),
    ]
    
    results = []
    for test_name, test_func in tests:
        print(f"\n执行测试: {test_name}")
        try:
            result = test_func()
            print(f"结果: {result['status']} - {result['message']}")
            if 'details' in result:
                print(f"详情: {result['details']}")
            results.append({
                'test_name': test_name,
                'status': result['status'],
                'message': result['message'],
                'details': result.get('details', ''),
                'timestamp': datetime.now().isoformat()
            })
        except Exception as e:
            error_result = {
                'test_name': test_name,
                'status': 'ERROR',
                'message': f'测试执行异常: {str(e)}',
                'details': '',
                'timestamp': datetime.now().isoformat()
            }
            print(f"结果: ERROR - {error_result['message']}")
            results.append(error_result)
    
    # 生成测试报告
    report = {
        'report_title': '核心功能测试报告',
        'test_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'total_tests': len(results),
        'passed': sum(1 for r in results if r['status'] == 'PASS'),
        'failed': sum(1 for r in results if r['status'] in ['FAIL', 'ERROR']),
        'results': results
    }
    
    # 保存测试报告
    report_file = project_root / 'CORE_TEST_REPORT.json'
    with open(report_file, 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    
    print("\n" + "=" * 60)
    print(f"测试完成！")
    print(f"总测试数: {report['total_tests']}")
    print(f"通过: {report['passed']}")
    print(f"失败: {report['failed']}")
    print(f"报告已保存至: {report_file}")
    
    # 如果有失败的测试
    if report['failed'] > 0:
        print("\n⚠️  存在失败的测试，请检查详细报告！")
    
    return report

if __name__ == '__main__':
    main()