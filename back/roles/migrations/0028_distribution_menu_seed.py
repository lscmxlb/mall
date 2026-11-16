"""费用分摊菜单种子（spec §5.8）。"""
from django.conf import settings
from django.db import migrations

MENUS = [
    # (id, parent_id, name, menu_type, route, permission_key, sort_order)
    (47, 3, '费用分摊', 2, '/finance/distributions', 'accounting:distribution:view', 18),
    (471, 47, '执行分摊', 3, '', 'accounting:distribution:run', 1),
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
                'icon': 'ShareAltOutlined' if menu_type == 2 else '',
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
        ('roles', '0027_budget_menu_seed'),
        ('accounting', '0008_distribution_distributionline'),
    ]

    operations = [
        migrations.RunPython(seed_menus, unseed_menus),
    ]
