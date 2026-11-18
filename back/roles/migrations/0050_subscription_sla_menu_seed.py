"""M4 补强：订阅 SLA 与交付记录菜单/按钮权限种子（对标 C_ServiceLevel / C_SubscriptionDelivery）。"""
from django.conf import settings
from django.db import migrations

MENUS = [
    # (id, parent_id, name, menu_type, route, permission_key, sort_order, icon)
    (4874, 4800, '服务级别(SLA)', 2, '/sales/service-level-plans', 'sales:sla:view', 9, 'SafetyOutlined'),
    (4875, 4874, '新建 SLA', 3, '', 'sales:sla:create', 1, ''),
    (4876, 4874, '编辑 SLA', 3, '', 'sales:sla:update', 2, ''),
    (4877, 4874, '删除 SLA', 3, '', 'sales:sla:delete', 3, ''),
    (4878, 4880, '查看交付', 3, '', 'sales:delivery:view', 6, ''),
    (4879, 4880, '维护交付', 3, '', 'sales:delivery:manage', 7, ''),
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
        ('roles', '0049_pos_key_layout_menu_seed'),
    ]

    operations = [
        migrations.RunPython(seed_menus, unseed_menus),
    ]
