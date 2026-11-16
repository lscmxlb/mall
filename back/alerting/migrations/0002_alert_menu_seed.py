"""M4-13 告警中心：菜单。"""
from django.conf import settings
from django.db import migrations

MENUS = [
    (5800, None, '告警中心', 1, '', None, 26, 'BellOutlined'),
    (5810, 5800, '告警规则', 2, '/alerts/rules', 'alert:rule:view', 1,
     'AlertOutlined'),
    (5811, 5810, '维护规则', 3, '', 'alert:rule:manage', 1, ''),
    (5812, 5810, '执行巡检', 3, '', 'alert:rule:run', 2, ''),
    (5820, 5800, '告警记录', 2, '/alerts/records', 'alert:alert:view', 2,
     'WarningOutlined'),
    (5821, 5820, '确认/关闭', 3, '', 'alert:alert:handle', 1, ''),
]

MENU_IDS = [row[0] for row in MENUS]


def seed(apps, schema_editor):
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
        for menu_id in MENU_IDS:
            RoleMenu.objects.get_or_create(
                role=tenant_admin, menu_id=menu_id, defaults={'actions': []},
            )


def unseed(apps, schema_editor):
    if schema_editor.connection.alias == settings.CONTROL_DB_ALIAS:
        return
    Menu = apps.get_model('roles', 'Menu')
    Menu.objects.filter(id__in=MENU_IDS).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('alerting', '0001_initial'),
        ('roles', '0046_request_menu_seed'),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]
