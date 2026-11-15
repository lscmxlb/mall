"""财务会计 M1 凭证与总账菜单种子（spec §5.3）。"""
from django.conf import settings
from django.db import migrations

MENUS = [
    # (id, parent_id, name, menu_type, route, permission_key, sort_order)
    (34, 3, '凭证管理', 2, '/finance/journals', 'accounting:journal:view', 5),
    (341, 34, '新增凭证', 3, '', 'accounting:journal:create', 1),
    (342, 34, '编辑凭证', 3, '', 'accounting:journal:update', 2),
    (343, 34, '删除凭证', 3, '', 'accounting:journal:delete', 3),
    (344, 34, '凭证过账', 3, '', 'accounting:journal:post', 4),
    (35, 3, '总账查询', 2, '/finance/ledger', 'accounting:ledger:view', 6),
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
        ('roles', '0020_accounting_menu_seed'),
        ('accounting', '0003_journal_fact'),
    ]

    operations = [
        migrations.RunPython(seed_menus, unseed_menus),
    ]
