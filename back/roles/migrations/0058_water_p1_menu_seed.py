"""水业务 P1 后台菜单种子（核销台 / 套餐配置 / 桶数对账 / 配送履约 / 区域网点 / 客户 / 报表）。"""
from django.conf import settings
from django.db import migrations

MENUS = [
    # (id, parent_id, name, menu_type, route, permission_key, sort_order, icon)
    (7240, 7200, '核销台', 2, '/water/verify', 'water:verify:view', 4,
     'SafetyCertificateOutlined'),
    (7241, 7200, '套餐配置', 2, '/water/packages', 'water:package:view', 5,
     'TagsOutlined'),
    (7242, 7200, '桶数对账', 2, '/water/reconcile', 'water:reconcile:view', 6,
     'AuditOutlined'),
    (7243, 7200, '配送履约', 2, '/water/logistics', 'water:delivery:view', 7,
     'ScheduleOutlined'),
    (7244, 7200, '区域网点', 2, '/water/regions', 'water:region:view', 8,
     'EnvironmentOutlined'),
    (7245, 7200, '水业务客户', 2, '/water/customers', 'water:customer:view', 9,
     'TeamOutlined'),
    (7246, 7200, '运营报表', 2, '/water/reports', 'water:report:view', 10,
     'LineChartOutlined'),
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
        ('roles', '0057_hr_attendance_menu_seed'),
    ]

    operations = [
        migrations.RunPython(seed_menus, unseed_menus),
    ]