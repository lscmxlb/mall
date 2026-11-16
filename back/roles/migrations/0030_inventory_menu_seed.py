"""M2 库存单据菜单种子（出入库/盘点/调拨/库位批次/成本估值/补货）。"""
from django.conf import settings
from django.db import migrations

MENUS = [
    # (id, parent_id, name, menu_type, route, permission_key, sort_order)
    (3140, 3100, '库存单据', 2, '/warehouse/inouts', 'warehouse:inout:view', 4),
    (3150, 3100, '库存盘点', 2, '/warehouse/inventories', 'warehouse:inventory:view', 5),
    (3160, 3100, '库存调拨', 2, '/warehouse/movements', 'warehouse:movement:view', 6),
    (3170, 3100, '库位与批次', 2, '/warehouse/masterdata', 'warehouse:masterdata:view', 7),
    (3180, 3100, '成本估值', 2, '/warehouse/costing', 'warehouse:cost:view', 8),
    (3190, 3100, '补货建议', 2, '/warehouse/replenish', 'warehouse:replenish:view', 9),
    (3141, 3140, '新建单据', 3, '', 'warehouse:inout:create', 1),
    (3142, 3140, '完成单据', 3, '', 'warehouse:inout:complete', 2),
    (3151, 3150, '新建盘点', 3, '', 'warehouse:inventory:create', 1),
    (3161, 3160, '新建调拨', 3, '', 'warehouse:movement:create', 1),
    (3171, 3170, '维护主数据', 3, '', 'warehouse:masterdata:manage', 1),
    (3191, 3190, '运行补货', 3, '', 'warehouse:replenish:run', 1),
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
                'parent_id': parent_id, 'menu_name': name, 'menu_type': menu_type,
                'route_path': route,
                'icon': 'DatabaseOutlined' if menu_type == 2 else '',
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
        ('roles', '0029_fund_menu_seed'),
    ]

    operations = [
        migrations.RunPython(seed_menus, unseed_menus),
    ]
