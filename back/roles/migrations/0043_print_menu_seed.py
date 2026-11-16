"""M4-5 打印中心菜单种子：打印模板 / 打印归档。"""
from django.conf import settings
from django.db import migrations

MENUS = [
    # (id, parent_id, name, menu_type, route, permission_key, sort_order, icon)
    (6000, None, '打印中心', 1, '', None, 28, 'PrinterOutlined'),
    (6010, 6000, '打印模板', 2, '/print/formats', 'print:format:view', 1, 'PrinterOutlined'),
    (6011, 6010, '维护模板', 3, '', 'print:format:manage', 1, ''),
    (6012, 6010, '单据打印', 3, '', 'print:document:print', 2, ''),
    (6020, 6000, '打印归档', 2, '/print/archives', 'print:archive:view', 2, 'FilePdfOutlined'),
    (6021, 6020, '生成归档', 3, '', 'print:archive:create', 1, ''),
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
        ('roles', '0042_asset_menu_seed'),
    ]

    operations = [
        migrations.RunPython(seed_menus, unseed_menus),
    ]
