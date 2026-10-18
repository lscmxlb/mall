from django.db import migrations


BUTTONS = [
    (4051, '新增APP导航', 'core:app_nav:create', 1),
    (4052, '编辑APP导航', 'core:app_nav:update', 2),
    (4053, '删除APP导航', 'core:app_nav:delete', 3),
]


def seed_appnav_buttons(apps, schema_editor):
    Menu = apps.get_model('roles', 'Menu')
    Role = apps.get_model('roles', 'Role')
    RoleMenu = apps.get_model('roles', 'RoleMenu')

    parent = Menu.objects.filter(id=4050).first()
    if parent is None:
        return
    for menu_id, name, permission_key, sort_order in BUTTONS:
        Menu.objects.update_or_create(
            id=menu_id,
            defaults={
                'parent_id': parent.id,
                'menu_name': name,
                'menu_type': 3,
                'route_path': '',
                'icon': '',
                'permission_key': permission_key,
                'sort_order': sort_order,
                'visible': True,
                'status': True,
            },
        )
    tenant_admin = Role.objects.filter(id=1).first()
    if tenant_admin is not None:
        for menu_id, *_ in BUTTONS:
            RoleMenu.objects.get_or_create(
                role=tenant_admin,
                menu_id=menu_id,
                defaults={'actions': []},
            )


def unseed_appnav_buttons(apps, schema_editor):
    Menu = apps.get_model('roles', 'Menu')
    Menu.objects.filter(id__in=[row[0] for row in BUTTONS]).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('roles', '0014_restore_diy_menu'),
    ]

    operations = [
        migrations.RunPython(seed_appnav_buttons, unseed_appnav_buttons),
    ]
