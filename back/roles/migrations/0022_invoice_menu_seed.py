"""财务会计 M1 进销发票菜单种子（spec §5.4）。"""
from django.conf import settings
from django.db import migrations

MENUS = [
    # (id, parent_id, name, menu_type, route, permission_key, sort_order)
    (36, 3, '进销发票', 2, '/finance/invoices', 'accounting:invoice:view', 7),
    (361, 36, '新增发票', 3, '', 'accounting:invoice:create', 1),
    (362, 36, '编辑发票', 3, '', 'accounting:invoice:update', 2),
    (363, 36, '删除发票', 3, '', 'accounting:invoice:delete', 3),
    (364, 36, '发票过账', 3, '', 'accounting:invoice:post', 4),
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
                'icon': 'Coin' if menu_type == 2 else '',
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
        ('roles', '0021_journal_menu_seed'),
        ('accounting', '0004_invoice_invoiceline_invoice_idx_invoice_direction'),
    ]

    operations = [
        migrations.RunPython(seed_menus, unseed_menus),
    ]
