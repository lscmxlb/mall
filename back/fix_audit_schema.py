#!/usr/bin/env python3
"""
修复audit_operationlog表的schema问题
SQLite不支持ALTER COLUMN，需要重建表
"""

import os
import sys
import django
from django.db import connection

# 设置Django环境
sys.path.append('/root/.openclaw/workspace/code/django')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'django_project.settings')
django.setup()

def fix_audit_schema():
    """修复audit_operationlog表结构"""
    print("🔧 开始修复audit_operationlog表结构...")
    
    # 获取数据库连接
    cursor = connection.cursor()
    
    try:
        # 1. 创建新表
        cursor.execute("""
            CREATE TABLE audit_operationlog_new (
                id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NULL,
                timestamp DATETIME NOT NULL,
                ip_address VARCHAR(39) NULL,
                user_agent TEXT NULL,
                content_type_id INTEGER NULL,
                object_id INTEGER NULL,
                action VARCHAR(20) NOT NULL,
                description TEXT NOT NULL,
                changes TEXT NULL,
                level VARCHAR(10) NOT NULL,
                category VARCHAR(20) NOT NULL
            )
        """)
        
        # 2. 迁移数据（设置默认值）
        cursor.execute("""
            INSERT INTO audit_operationlog_new 
            SELECT 
                id,
                user_id,
                timestamp,
                COALESCE(ip_address, '127.0.0.1') as ip_address,
                COALESCE(user_agent, 'unknown') as user_agent,
                content_type_id,
                object_id,
                action,
                description,
                changes,
                level,
                category
            FROM audit_operationlog
        """)
        
        # 3. 删除旧表
        cursor.execute("DROP TABLE audit_operationlog")
        
        # 4. 重命名新表
        cursor.execute("ALTER TABLE audit_operationlog_new RENAME TO audit_operationlog")
        
        # 5. 创建索引
        cursor.execute("CREATE INDEX audit_operationlog_user_timestamp ON audit_operationlog (user_id, timestamp)")
        cursor.execute("CREATE INDEX audit_operationlog_action_timestamp ON audit_operationlog (action, timestamp)")
        cursor.execute("CREATE INDEX audit_operationlog_category_timestamp ON audit_operationlog (category, timestamp)")
        
        print("✅ audit_operationlog表修复完成！")
        print("   - ip_address和user_agent字段现在允许NULL值")
        print("   - 现有数据已迁移并设置默认值")
        
    except Exception as e:
        print(f"❌ 修复失败: {e}")
        # 回滚操作
        cursor.execute("DROP TABLE IF EXISTS audit_operationlog_new")
        raise

if __name__ == '__main__':
    fix_audit_schema()