"""M3-5 POS 收银菜单种子。"""
from django.conf import settings
from django.db import migrations

MENUS = [
    # (id, parent_id, name, menu_type, route, permission_key, sort_order, icon)
    (4830, 4800, 'POS 收银', 2, '/sales/pos', 'sales:pos:view', 3, 'ShopOutlined'),
    (4831, 4830, '开班', 3, '', 'sales:pos:open', 1, ''),
    (4832, 4830, '收银结账', 3, '', 'sales:pos:checkout', 2, ''),
    (4833, 4830, '班结', 3, '', 'sales:pos:close', 3, ''),
    (4834, 4830, '打印小票', 3, '', 'sales:pos:receipt', 4, ''),
    (4840, 4800, '收银终端', 2, '/sales/pos-terminals', 'sales:terminal:view', 4, 'DesktopOutlined'),
    (4841, 4840, '新建终端', 3, '', 'sales:terminal:create', 1, ''),
    (4842, 4840, '编辑终端', 3, '', 'sales:terminal:update', 2, ''),
    (4843, 4840, '删除终端', 3, '', 'sales:terminal:delete', 3, ''),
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
        ('roles', '0034_sales_menu_seed'),
    ]

    operations = [
        migrations.RunPython(seed_menus, unseed_menus),
    ]
