"""M3 价格与折扣菜单种子（价目表/折扣方案/快速报价/账期）。"""
from django.conf import settings
from django.db import migrations

MENUS = [
    # (id, parent_id, name, menu_type, route, permission_key, sort_order, icon)
    (4700, None, '价格管理', 1, '', None, 17, 'TagsOutlined'),
    (4710, 4700, '价目表', 2, '/pricing/lists', 'pricing:list:view', 1, 'ProfileOutlined'),
    (4711, 4710, '新增价目表', 3, '', 'pricing:list:create', 1, ''),
    (4712, 4710, '编辑价目表', 3, '', 'pricing:list:update', 2, ''),
    (4713, 4710, '删除价目表', 3, '', 'pricing:list:delete', 3, ''),
    (4714, 4710, '新建版本', 3, '', 'pricing:version:create', 4, ''),
    (4715, 4710, '编辑版本', 3, '', 'pricing:version:update', 5, ''),
    (4716, 4710, '删除版本', 3, '', 'pricing:version:delete', 6, ''),
    (4717, 4710, '维护价格', 3, '', 'pricing:price:create', 7, ''),
    (4718, 4710, '编辑价格', 3, '', 'pricing:price:update', 8, ''),
    (4719, 4710, '删除价格', 3, '', 'pricing:price:delete', 9, ''),
    (4720, 4700, '折扣方案', 2, '/pricing/discounts', 'pricing:discount:view', 2, 'PercentageOutlined'),
    (4721, 4720, '新增折扣', 3, '', 'pricing:discount:create', 1, ''),
    (4722, 4720, '编辑折扣', 3, '', 'pricing:discount:update', 2, ''),
    (4723, 4720, '删除折扣', 3, '', 'pricing:discount:delete', 3, ''),
    (4730, 4700, '快速报价', 2, '/pricing/quote', 'pricing:quote:view', 3, 'CalculatorOutlined'),
    (2950, 2900, '账期', 2, '/finance/payment-terms', 'finance:payment_term:view', 6, 'FieldTimeOutlined'),
    (2951, 2950, '新增账期', 3, '', 'finance:payment_term:create', 1, ''),
    (2952, 2950, '编辑账期', 3, '', 'finance:payment_term:update', 2, ''),
    (2953, 2950, '删除账期', 3, '', 'finance:payment_term:delete', 3, ''),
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
        ('roles', '0030_inventory_menu_seed'),
    ]

    operations = [
        migrations.RunPython(seed_menus, unseed_menus),
    ]
