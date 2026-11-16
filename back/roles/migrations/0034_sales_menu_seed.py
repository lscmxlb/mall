"""M3-4 通用 B2B 销售菜单种子。"""
from django.conf import settings
from django.db import migrations

MENUS = [
    # (id, parent_id, name, menu_type, route, permission_key, sort_order, icon)
    (4800, None, '销售管理', 1, '', None, 11, 'ShoppingCartOutlined'),
    (4810, 4800, '报价单', 2, '/sales/quotations', 'sales:quotation:view', 1, 'FileTextOutlined'),
    (4811, 4810, '新建报价', 3, '', 'sales:quotation:create', 1, ''),
    (4812, 4810, '编辑报价', 3, '', 'sales:quotation:update', 2, ''),
    (4813, 4810, '删除报价', 3, '', 'sales:quotation:delete', 3, ''),
    (4814, 4810, '发出报价', 3, '', 'sales:quotation:send', 4, ''),
    (4815, 4810, '接受报价', 3, '', 'sales:quotation:accept', 5, ''),
    (4816, 4810, '转销售订单', 3, '', 'sales:quotation:convert', 6, ''),
    (4817, 4810, '取消报价', 3, '', 'sales:quotation:cancel', 7, ''),
    (4820, 4800, '销售订单', 2, '/sales/orders', 'sales:order:view', 2, 'ProfileOutlined'),
    (4821, 4820, '新建订单', 3, '', 'sales:order:create', 1, ''),
    (4822, 4820, '编辑订单', 3, '', 'sales:order:update', 2, ''),
    (4823, 4820, '删除订单', 3, '', 'sales:order:delete', 3, ''),
    (4824, 4820, '确认订单', 3, '', 'sales:order:confirm', 4, ''),
    (4825, 4820, '发货出库', 3, '', 'sales:order:deliver', 5, ''),
    (4826, 4820, '开销售发票', 3, '', 'sales:order:invoice', 6, ''),
    (4827, 4820, '关闭订单', 3, '', 'sales:order:close', 7, ''),
    (4828, 4820, '取消订单', 3, '', 'sales:order:cancel', 8, ''),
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
        ('roles', '0033_procurement_match_menu_seed'),
    ]

    operations = [
        migrations.RunPython(seed_menus, unseed_menus),
    ]
