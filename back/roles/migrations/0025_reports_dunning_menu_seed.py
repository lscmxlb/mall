"""财务报表 / 期末结账 / 催收菜单种子（M1-6 spec §5.9-§5.11）。"""
from django.conf import settings
from django.db import migrations

MENUS = [
    # (id, parent_id, name, menu_type, route, permission_key, sort_order)
    (44, 3, '财务报表', 2, '/finance/reports', 'accounting:report:view', 15),
    (45, 3, '催收管理', 2, '/finance/dunnings', 'finance:dunning:view', 16),
    (451, 45, '维护催收级别', 3, '', 'finance:dunning:manage', 1),
    (452, 45, '生成催收', 3, '', 'finance:dunning:run', 2),
    (333, 33, '期末结账', 3, '', 'accounting:period:close', 3),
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
                'icon': 'BarChartOutlined' if menu_type == 2 else '',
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
        ('roles', '0024_treasury_tax_menu_seed'),
        ('core', '0014_seed_dunning_number_rule'),
        ('finance', '0014_seed_dunning_levels'),
    ]

    operations = [
        migrations.RunPython(seed_menus, unseed_menus),
    ]
