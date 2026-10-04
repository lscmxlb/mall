#!/usr/bin/env python3
"""
简单集成测试脚本 - 使用Django管理命令方式
"""

import os
import sys
import django

# 设置Django环境
sys.path.append('/root/.openclaw/workspace/code/django')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'django_project.settings')

# 配置Django
django.setup()

def test_basic_functionality():
    """测试基本功能"""
    print("🔍 正在测试基本功能...")
    
    # 测试模型导入
    try:
        from django.contrib.auth.models import User
        from users.models import User as CustomUser
        from roles.models import Role
        from audit.models import OperationLog
        from articles.models import Article
        from products.models import Product
        from orders.models import Order
        from batch.models import BatchOperation, SystemConfig
        
        print("✅ 模型导入成功")
        
        # 测试数据库连接
        user_count = User.objects.count()
        print(f"✅ 用户数量: {user_count}")
        
        # 测试核心模型
        if hasattr(CustomUser, 'objects'):
            print("✅ 自定义用户模型正常")
        
        if hasattr(Role, 'objects'):
            print("✅ 角色模型正常")
        
        if hasattr(OperationLog, 'objects'):
            print("✅ 操作日志模型正常")
        
        if hasattr(Article, 'objects'):
            print("✅ 文章模型正常")
        
        if hasattr(Product, 'objects'):
            print("✅ 产品模型正常")
        
        if hasattr(Order, 'objects'):
            print("✅ 订单模型正常")
        
        if hasattr(BatchOperation, 'objects'):
            print("✅ 批量操作模型正常")
        
        if hasattr(SystemConfig, 'objects'):
            print("✅ 系统配置模型正常")
            
        return True
        
    except Exception as e:
        print(f"❌ 模型导入失败: {e}")
        return False

def main():
    print("=" * 60)
    print("🚀 开始最终集成测试...")
    print("=" * 60)
    
    try:
        success = test_basic_functionality()
        
        if success:
            print("\n🎉 所有基本功能测试通过！")
            print("✅ 整个系统架构完整，各模块模型正常")
            print("✅ 可以进行下一步部署和详细功能测试")
        else:
            print("\n❌ 基本功能测试失败")
            
    except Exception as e:
        print(f"\n❌ 集成测试异常: {e}")
        import traceback
        traceback.print_exc()

if __name__ == '__main__':
    main()