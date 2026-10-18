"""恢复 DIY 页面菜单（4010）与动作权限（4011-4014）。"""
from django.conf import settings
from django.db import migrations

MENUS = [
    # id, parent_id, 名称, 类型, 路由, 图标, 权限键, 排序, 可见
    (4010, 4000, 'DIY页面', 2, '/diy-pages', 'AppstoreAddOutlined', 'core:diy_page:view', 1, True),
    (4011, 4010, '新增页面', 3, '', '', 'core:diy_page:create', 1, True),
    (4012, 4010, '编辑页面', 3, '', '', 'core:diy_page:update', 2, True),
    (4013, 4010, '删除页面', 3, '', '', 'core:diy_page:delete', 3, True),
    (4014, 4010, '发布/下线', 3, '', '', 'core:diy_page:publish', 4, True),
]


def restore_menu(apps, schema_editor):
    if schema_editor.connection.alias == settings.CONTROL_DB_ALIAS:
        return
    Menu = apps.get_model('roles', 'Menu')
    Role = apps.get_model('roles', 'Role')
    RoleMenu = apps.get_model('roles', 'RoleMenu')

    for menu_id, parent_id, name, menu_type, route, icon, perm_key, sort, visible in MENUS:
        Menu.objects.update_or_create(
            id=menu_id,
            defaults={
                'parent_id': parent_id,
                'menu_name': name,
                'menu_type': menu_type,
                'route_path': route,
                'icon': icon,
                'permission_key': perm_key,
                'sort_order': sort,
                'visible': visible,
                'status': True,
            },
        )

    tenant_admin = Role.objects.filter(role_code='tenant_admin').first()
    if tenant_admin is not None:
        parent = Menu.objects.get(id=4010)
        RoleMenu.objects.update_or_create(
            role=tenant_admin, menu=parent,
            defaults={'actions': ['view', 'create', 'update', 'delete', 'publish']},
        )
        for menu_id in (4011, 4012, 4013, 4014):
            RoleMenu.objects.update_or_create(
                role=tenant_admin, menu_id=menu_id, defaults={'actions': []},
            )


def remove_menu(apps, schema_editor):
    if schema_editor.connection.alias == settings.CONTROL_DB_ALIAS:
        return
    Menu = apps.get_model('roles', 'Menu')
    RoleMenu = apps.get_model('roles', 'RoleMenu')
    menu_ids = [row[0] for row in MENUS]
    RoleMenu.objects.filter(menu_id__in=menu_ids).delete()
    Menu.objects.filter(id__in=menu_ids).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('roles', '0013_remove_diy_menu'),
    ]

    operations = [
        migrations.RunPython(restore_menu, remove_menu),
    ]
