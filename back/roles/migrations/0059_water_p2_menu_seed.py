"""水业务 P2 后台菜单种子（政企客户 / 积分换水 / 业务员端 / 团长端 / 银行对账 / 企业微信审批）。"""
from django.conf import settings
from django.db import migrations

MENUS = [
    # (id, parent_id, name, menu_type, route, permission_key, sort_order, icon)
    (7250, 7200, '政企客户', 2, '/water/enterprise', 'water:enterprise:view', 11,
     'IdcardOutlined'),
    (7251, 7200, '积分换水', 2, '/water/points', 'water:point:view', 12,
     'GoldOutlined'),
    (7252, 7200, '业务员端', 2, '/water/salesmen', 'water:salesman:view', 13,
     'UserAddOutlined'),
    (7253, 7200, '团长端', 2, '/water/leaders', 'water:leader:view', 14,
     'TrophyOutlined'),
    (7254, 7200, '银行对账', 2, '/water/bank-reconcile', 'water:bank:view', 15,
     'BankOutlined'),
    (3930, 3900, '企业微信审批', 2, '/workflow/wecom', 'workflow:wecom:view', 3,
     'SolutionOutlined'),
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
        ('roles', '0058_water_p1_menu_seed'),
    ]

    operations = [
        migrations.RunPython(seed_menus, unseed_menus),
    ]