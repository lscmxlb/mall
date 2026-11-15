"""银行 / 对账 / 现金 / 税务菜单种子（spec §5.6 §5.7）。"""
from django.conf import settings
from django.db import migrations

MENUS = [
    # (id, parent_id, name, menu_type, route, permission_key, sort_order)
    (40, 3, '银行账户', 2, '/finance/bank-accounts', 'finance:bank:view', 11),
    (41, 3, '银行对账', 2, '/finance/bank-statements', 'finance:bankstatement:view', 12),
    (401, 41, '导入对账单', 3, '', 'finance:bank:manage', 1),
    (402, 41, '自动匹配', 3, '', 'finance:bank:match', 2),
    (42, 3, '现金日记账', 2, '/finance/cash', 'finance:cash:view', 13),
    (421, 42, '登记现金', 3, '', 'finance:cash:create', 1),
    (422, 42, '现金冲销', 3, '', 'finance:cash:reverse', 2),
    (43, 3, '税务管理', 2, '/finance/taxes', 'finance:tax:view', 14),
    (431, 43, '税种维护', 3, '', 'finance:tax:manage', 1),
    (432, 43, '生成申报', 3, '', 'finance:tax:declare', 2),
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
                'icon': 'BankOutlined' if menu_type == 2 else '',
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
        ('roles', '0023_ar_ap_menu_seed'),
        ('core', '0013_seed_treasury_number_rules'),
        ('finance', '0010_seed_tax_categories'),
    ]

    operations = [
        migrations.RunPython(seed_menus, unseed_menus),
    ]
