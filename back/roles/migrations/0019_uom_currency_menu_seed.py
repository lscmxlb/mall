"""计量单位 / 币种汇率 菜单种子（spec §4.5/§4.6 配置入口）。"""
from django.conf import settings
from django.db import migrations

MENUS = [
    # (id, parent_id, name, menu_type, route, permission_key, sort_order)
    (25, 2, '计量单位', 2, '/settings/uom', 'settings:uom:view', 5),
    (251, 25, '新增单位', 3, '', 'settings:uom:create', 1),
    (252, 25, '编辑单位', 3, '', 'settings:uom:update', 2),
    (253, 25, '删除单位', 3, '', 'settings:uom:delete', 3),
    (26, 2, '币种汇率', 2, '/settings/currency', 'settings:currency:view', 6),
    (261, 26, '新增币种', 3, '', 'settings:currency:create', 1),
    (262, 26, '编辑币种', 3, '', 'settings:currency:update', 2),
    (263, 26, '删除币种', 3, '', 'settings:currency:delete', 3),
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
        ('roles', '0018_org_staff_menu_seed'),
    ]

    operations = [
        migrations.RunPython(seed_menus, unseed_menus),
    ]
