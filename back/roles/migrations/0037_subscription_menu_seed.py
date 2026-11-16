"""M3-7 订阅菜单种子。"""
from django.conf import settings
from django.db import migrations

MENUS = [
    # (id, parent_id, name, menu_type, route, permission_key, sort_order, icon)
    (4870, 4800, '订阅类型', 2, '/sales/subscription-types', 'sales:subscription_type:view', 7, 'CalendarOutlined'),
    (4871, 4870, '新建类型', 3, '', 'sales:subscription_type:create', 1, ''),
    (4872, 4870, '编辑类型', 3, '', 'sales:subscription_type:update', 2, ''),
    (4873, 4870, '删除类型', 3, '', 'sales:subscription_type:delete', 3, ''),
    (4880, 4800, '订阅管理', 2, '/sales/subscriptions', 'sales:subscription:view', 8, 'SyncOutlined'),
    (4881, 4880, '新建订阅', 3, '', 'sales:subscription:create', 1, ''),
    (4882, 4880, '编辑订阅', 3, '', 'sales:subscription:update', 2, ''),
    (4883, 4880, '周期计费', 3, '', 'sales:subscription:bill', 3, ''),
    (4884, 4880, '取消订阅', 3, '', 'sales:subscription:cancel', 4, ''),
    (4885, 4880, '删除订阅', 3, '', 'sales:subscription:delete', 5, ''),
]


def seed_menus(apps, schema_editor):
    if schema_editor.connection.alias == settings.CONTROL_DB_ALIAS:
        return
    Menu = apps.get_model('roles', 'Menu')
    Role = apps.get_model('roles', 'Role')
    RoleMenu = apps.get_model('roles', 'RoleMenu')

    for menu_id, parent_id, name, menu_type, route, key, sort_order, icon in MENUS:
        Menu.objects.update_or_create(
            id=menu_id,
            defaults={
                'parent_id': parent_id, 'menu_name': name, 'menu_type': menu_type,
                'route_path': route, 'icon': icon,
                'permission_key': key, 'sort_order': sort_order,
                'visible': True, 'status': True,
            },
        )
    tenant_admin = Role.objects.filter(id=1).first()
    if tenant_admin is not None:
        for menu_id, *_ in MENUS:
            RoleMenu.objects.get_or_create(
                role=tenant_admin, menu_id=menu_id, defaults={'actions': []},
            )


def unseed_menus(apps, schema_editor):
    if schema_editor.connection.alias == settings.CONTROL_DB_ALIAS:
        return
    Menu = apps.get_model('roles', 'Menu')
    Menu.objects.filter(id__in=[row[0] for row in MENUS]).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('roles', '0036_commission_menu_seed'),
    ]

    operations = [
        migrations.RunPython(seed_menus, unseed_menus),
    ]