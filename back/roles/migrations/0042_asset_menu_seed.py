"""M4-3 资产菜单种子：资产 / 资产分组 / 折旧 / 领用 / 处置。"""
from django.conf import settings
from django.db import migrations

MENUS = [
    # (id, parent_id, name, menu_type, route, permission_key, sort_order, icon)
    (5000, None, '资产管理', 1, '', None, 19, 'GoldOutlined'),
    (5010, 5000, '资产台账', 2, '/asset/assets', 'asset:asset:view', 1, 'BankOutlined'),
    (5011, 5010, '新增资产', 3, '', 'asset:asset:create', 1, ''),
    (5012, 5010, '编辑资产', 3, '', 'asset:asset:update', 2, ''),
    (5013, 5010, '删除资产', 3, '', 'asset:asset:delete', 3, ''),
    (5014, 5010, '资产状态', 3, '', 'asset:asset:status', 4, ''),
    (5020, 5000, '资产分组', 2, '/asset/groups', 'asset:group:view', 2, 'AppstoreOutlined'),
    (5021, 5020, '维护分组', 3, '', 'asset:group:manage', 1, ''),
    (5030, 5000, '折旧计提', 2, '/asset/depreciations', 'asset:depreciation:view', 3, 'LineChartOutlined'),
    (5031, 5030, '计提/完成', 3, '', 'asset:depreciation:run', 1, ''),
    (5040, 5000, '领用归还', 2, '/asset/deliveries', 'asset:delivery:view', 4, 'SwapOutlined'),
    (5041, 5040, '领用/归还', 3, '', 'asset:delivery:manage', 1, ''),
    (5050, 5000, '资产处置', 2, '/asset/retirements', 'asset:retirement:view', 5, 'DeleteRowOutlined'),
    (5051, 5050, '新增处置', 3, '', 'asset:retirement:create', 1, ''),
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
        ('roles', '0041_project_menu_seed'),
    ]

    operations = [
        migrations.RunPython(seed_menus, unseed_menus),
    ]
