from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from django.db import migrations


def create_permissions(apps, schema_editor):
    """创建用户管理权限"""
    User = apps.get_model('users', 'User')
    ContentType = apps.get_model('contenttypes', 'ContentType')
    Permission = apps.get_model('auth', 'Permission')

    user_content_type = ContentType.objects.get_for_model(User)

    permissions = [
        ('can_view_user', '可以查看用户'),
        ('can_add_user', '可以添加用户'),
        ('can_change_user', '可以修改用户'),
        ('can_delete_user', '可以删除用户'),
        ('can_manage_user', '可以管理用户'),
    ]

    for codename, name in permissions:
        Permission.objects.get_or_create(
            content_type=user_content_type,
            codename=codename,
            defaults={'name': name}
        )


def create_admin_role(apps, schema_editor):
    """创建管理员角色"""
    Role = apps.get_model('roles', 'Role')
    Permission = apps.get_model('auth', 'Permission')

    user_permissions = Permission.objects.filter(
        content_type__model='user'
    )

    admin_role, created = Role.objects.get_or_create(
        name='管理员',
        defaults={'description': '系统管理员角色'}
    )

    if created:
        admin_role.permissions.set(user_permissions)


class Migration(migrations.Migration):

    dependencies = [
        ('users', '0001_initial'),
        ('roles', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(create_permissions),
        migrations.RunPython(create_admin_role),
    ]
