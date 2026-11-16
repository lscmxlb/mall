"""M4-8 工单菜单：类型 / 工单 / 升级扫描。"""
from django.conf import settings
from django.db import migrations

MENUS = [
    (5300, None, '服务工单', 1, '', None, 22, 'CustomerServiceOutlined'),
    (5310, 5300, '工单类型', 2, '/request/types', 'request:type:view', 1, 'TagsOutlined'),
    (5311, 5310, '维护类型', 3, '', 'request:type:manage', 1, ''),
    (5320, 5300, '工单', 2, '/request/tickets', 'request:ticket:view', 2, 'MessageOutlined'),
    (5321, 5320, '新建工单', 3, '', 'request:ticket:create', 1, ''),
    (5322, 5320, '处理工单', 3, '', 'request:ticket:manage', 2, ''),
    (5323, 5320, '升级/扫描', 3, '', 'request:ticket:escalate', 3, ''),
]

MENU_IDS = [row[0] for row in MENUS]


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
        for menu_id in MENU_IDS:
            RoleMenu.objects.get_or_create(
                role=tenant_admin, menu_id=menu_id, defaults={'actions': []},
            )


def unseed_menus(apps, schema_editor):
    if schema_editor.connection.alias == settings.CONTROL_DB_ALIAS:
        return
    Menu = apps.get_model('roles', 'Menu')
    Menu.objects.filter(id__in=MENU_IDS).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('roles', '0045_hr_menu_seed'),
    ]

    operations = [
        migrations.RunPython(seed_menus, unseed_menus),
    ]
