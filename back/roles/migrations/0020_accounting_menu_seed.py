"""财务会计 M1 主数据菜单种子（科目表 / 会计方案 / 会计期间，spec §5.2）。"""
from django.conf import settings
from django.db import migrations

MENUS = [
    # (id, parent_id, name, menu_type, route, permission_key, sort_order)
    (31, 3, '科目表', 2, '/finance/accounts', 'accounting:account:view', 2),
    (311, 31, '新增科目', 3, '', 'accounting:account:create', 1),
    (312, 31, '编辑科目', 3, '', 'accounting:account:update', 2),
    (313, 31, '删除科目', 3, '', 'accounting:account:delete', 3),
    (32, 3, '会计方案', 2, '/finance/schemas', 'accounting:schema:view', 3),
    (321, 32, '新增方案', 3, '', 'accounting:schema:create', 1),
    (322, 32, '编辑方案', 3, '', 'accounting:schema:update', 2),
    (323, 32, '删除方案', 3, '', 'accounting:schema:delete', 3),
    (33, 3, '会计期间', 2, '/finance/periods', 'accounting:period:view', 4),
    (331, 33, '生成年度期间', 3, '', 'accounting:period:create', 1),
    (332, 33, '期间开闭', 3, '', 'accounting:period:update', 2),
]


def seed_menus(apps, schema_editor):
    if schema_editor.connection.alias == settings.CONTROL_DB_ALIAS:
        return
    Menu = apps.get_model('roles', 'Menu')
    Role = apps.get_model('roles', 'Role')
    RoleMenu = apps.get_model('roles', 'RoleMenu')

    for menu_id, parent_id, name, menu_type, route, key, sort_order in MENUS:
        Menu.objects.update_or_create(
            id=menu_id,
            defaults={
                'parent_id': parent_id,
                'menu_name': name,
                'menu_type': menu_type,
                'route_path': route,
                'icon': 'Coin' if menu_type == 2 else '',
                'permission_key': key,
                'sort_order': sort_order,
                'visible': True,
                'status': True,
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
        ('roles', '0019_uom_currency_menu_seed'),
        ('accounting', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(seed_menus, unseed_menus),
    ]
