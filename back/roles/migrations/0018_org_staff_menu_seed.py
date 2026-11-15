"""组织管理 / 员工归属 菜单种子（数据权限双维配置入口）。"""
from django.conf import settings
from django.db import migrations

MENUS = [
    # (id, parent_id, name, menu_type, route, permission_key, sort_order)
    (23, 2, '组织管理', 2, '/settings/org', 'settings:org:view', 3),
    (231, 23, '新增组织', 3, '', 'settings:org:create', 1),
    (232, 23, '编辑组织', 3, '', 'settings:org:update', 2),
    (233, 23, '删除组织', 3, '', 'settings:org:delete', 3),
    (24, 2, '员工归属', 2, '/settings/staff', 'settings:staff:view', 4),
    (241, 24, '编辑归属', 3, '', 'settings:staff:update', 1),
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
                'icon': 'Setting' if menu_type == 2 else '',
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
        ('roles', '0017_seed_default_org'),
    ]

    operations = [
        migrations.RunPython(seed_menus, unseed_menus),
    ]
