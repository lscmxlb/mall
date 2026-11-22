"""M6-5 大宗交易 T5 菜单/按钮权限种子（价格补差 / 经营报表）。"""
from django.conf import settings
from django.db import migrations

MENUS = [
    # (id, parent_id, name, menu_type, route, permission_key, sort_order, icon)
    (7110, 7000, '经营报表', 2, '/trade/reports', 'trade:report:view', 11,
     'LineChartOutlined'),
    (7120, 7000, '价格补差', 2, '/trade/adjustments', 'trade:adjustment:view', 12,
     'MoneyCollectOutlined'),
    (7121, 7120, '维护与开票', 3, '', 'trade:adjustment:manage', 1, ''),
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
        ('roles', '0054_trade_t4_menu_seed'),
    ]

    operations = [
        migrations.RunPython(seed_menus, unseed_menus),
    ]