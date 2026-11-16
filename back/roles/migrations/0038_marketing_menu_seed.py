"""M3-8 营销战役/渠道菜单种子。"""
from django.conf import settings
from django.db import migrations

MENUS = [
    # (id, parent_id, name, menu_type, route, permission_key, sort_order, icon)
    (4890, 4800, '营销战役', 2, '/sales/campaigns', 'sales:campaign:view', 9, 'FlagOutlined'),
    (4891, 4890, '新建战役', 3, '', 'sales:campaign:create', 1, ''),
    (4892, 4890, '编辑战役', 3, '', 'sales:campaign:update', 2, ''),
    (4893, 4890, '删除战役', 3, '', 'sales:campaign:delete', 3, ''),
    (4895, 4800, '销售渠道', 2, '/sales/channels', 'sales:channel:view', 10, 'DeploymentUnitOutlined'),
    (4896, 4895, '新建渠道', 3, '', 'sales:channel:create', 1, ''),
    (4897, 4895, '编辑渠道', 3, '', 'sales:channel:update', 2, ''),
    (4898, 4895, '删除渠道', 3, '', 'sales:channel:delete', 3, ''),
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
        ('roles', '0037_subscription_menu_seed'),
    ]

    operations = [
        migrations.RunPython(seed_menus, unseed_menus),
    ]