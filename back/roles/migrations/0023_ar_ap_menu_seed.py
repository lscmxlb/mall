"""应收 / 收付款 / 核销菜单种子（spec §5.5）。"""
from django.conf import settings
from django.db import migrations

MENUS = [
    # (id, parent_id, name, menu_type, route, permission_key, sort_order)
    (37, 3, '应收账款', 2, '/finance/receivables', 'finance:receivable:view', 8),
    (38, 3, '收付款', 2, '/finance/payments', 'finance:payment:view', 9),
    (381, 38, '登记收付款', 3, '', 'finance:payment:create', 1),
    (382, 38, '收付款冲销', 3, '', 'finance:payment:reverse', 2),
    (383, 38, '后续核销', 3, '', 'finance:payment:allocate', 3),
    (39, 3, '核销单', 2, '/finance/allocations', 'finance:allocation:view', 10),
    (391, 39, '新建核销', 3, '', 'finance:allocation:create', 1),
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
                'parent_id': parent_id,
                'menu_name': name,
                'menu_type': menu_type,
                'route_path': route,
                'icon': 'AccountBookOutlined' if menu_type == 2 else '',
                'permission_key': key,
                'sort_order': sort_order,
                'visible': True,
                'status': True,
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
        ('roles', '0022_invoice_menu_seed'),
        ('core', '0012_seed_finance_number_rules'),
        ('finance', '0007_payable_conversion_rate_payable_currency_allocation_and_more'),
    ]

    operations = [
        migrations.RunPython(seed_menus, unseed_menus),
    ]
