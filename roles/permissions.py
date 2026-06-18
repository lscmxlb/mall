from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from django.db import models

def create_default_permissions():
    """
    创建默认权限
    """
    # 获取用户模型的ContentType
    user_content_type = ContentType.objects.get_for_model('users.User')
    
    # 创建用户管理权限
    permissions_data = [
        ('can_view_user', '可以查看用户'),
        ('can_add_user', '可以添加用户'),
        ('can_change_user', '可以修改用户'),
        ('can_delete_user', '可以删除用户'),
        ('can_manage_user', '可以管理用户'),
    ]
    
    created_permissions = []
    for codename, name in permissions_data:
        permission, created = Permission.objects.get_or_create(
            content_type=user_content_type,
            codename=codename,
            defaults={'name': name}
        )
        if created:
            created_permissions.append(permission)
    
    return created_permissions

def create_admin_role():
    """
    创建管理员角色
    """
    from .models import Role
    
    admin_role, created = Role.objects.get_or_create(
        name='管理员',
        defaults={'description': '系统管理员角色'}
    )
    
    if created:
        # 获取所有用户管理权限
        user_permissions = Permission.objects.filter(
            content_type__model='user'
        )
        
        # 添加权限到管理员角色
        admin_role.permissions.set(user_permissions)
    
    return admin_role