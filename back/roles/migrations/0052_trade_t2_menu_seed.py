"""M6-2 大宗交易 T2 菜单/按钮权限种子（提货、物流、过磅）。"""
from django.conf import settings
from django.db import migrations

MENUS = [
    # (id, parent_id, name, menu_type, route, permission_key, sort_order, icon)
    (7050, 7000, '提货管理', 2, '/trade/deliveries', 'trade:delivery:view', 5, 'ScheduleOutlined'),
    (7051, 7050, '新建提货单', 3, '', 'trade:delivery:create', 1, ''),
    (7052, 7050, '编辑提货单', 3, '', 'trade:delivery:update', 2, ''),
    (7053, 7050, '删除提货单', 3, '', 'trade:delivery:delete', 3, ''),
    (7054, 7050, '提货状态动作', 3, '', 'trade:delivery:status', 4, ''),
    (7055, 7050, '维护提货计划', 3, '', 'trade:delivery:plan', 5, ''),
    (7056, 7050, '录入过磅', 3, '', 'trade:delivery:weigh', 6, ''),
    (7060, 7000, '物流管理', 2, '/trade/logistics', 'trade:logistics:view', 6, 'EnvironmentOutlined'),
    (7061, 7060, '维护车辆司机', 3, '', 'trade:logistics:manage', 1, ''),
    (7062, 7060, '派车作业', 3, '', 'trade:logistics:dispatch', 2, ''),
    (7070, 7000, '过磅管理', 2, '/trade/weigh', 'trade:weigh:view', 7, 'BarsOutlined'),
    (7071, 7070, '维护磅单', 3, '', 'trade:weigh:manage', 1, ''),
    (7072, 7070, '维护地磅设备', 3, '', 'trade:weigh:device', 2, ''),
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
        ('roles', '0051_trade_menu_seed'),
    ]

    operations = [
        migrations.RunPython(seed_menus, unseed_menus),
    ]