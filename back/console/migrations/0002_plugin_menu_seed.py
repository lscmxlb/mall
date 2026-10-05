"""插件管理平台菜单种子：/platform/plugins（权限键 platform:plugin:view/update）。

与 console.0001 同法：仅控制库生效，platform_admin 角色菜单全量重建。
"""
from django.conf import settings
from django.db import migrations

PLUGIN_MENUS = [
    # id, parent_id, 名称, 类型（2 菜单/3 按钮）, 路由, 图标, 权限键, 排序
    (5500, None, '插件管理', 2, '/platform/plugins', 'ApiOutlined', 'platform:plugin:view', 50),
    (5501, 5500, '插件配置', 3, '', '', 'platform:plugin:update', 1),
]


def seed_plugin_menus(apps, schema_editor):
    alias = schema_editor.connection.alias
    if alias != settings.CONTROL_DB_ALIAS:
        return
    Menu = apps.get_model('roles', 'Menu')
    Role = apps.get_model('roles', 'Role')
    RoleMenu = apps.get_model('roles', 'RoleMenu')

    for menu_id, parent_id, name, menu_type, route, icon, perm_key, sort in PLUGIN_MENUS:
        Menu.objects.using(alias).update_or_create(
            id=menu_id,
            defaults={
                'parent_id': parent_id,
                'menu_name': name,
                'menu_type': menu_type,
                'route_path': route,
                'icon': icon,
                'permission_key': perm_key,
                'sort_order': sort,
                'visible': True,
                'status': True,
            },
        )

    role = Role.objects.using(alias).filter(role_code='platform_admin').first()
    if role is not None:
        RoleMenu.objects.using(alias).filter(role=role).delete()
        for menu in Menu.objects.using(alias).filter(permission_key__startswith='platform:').order_by('id'):
            RoleMenu.objects.using(alias).create(role=role, menu=menu, actions=[])


class Migration(migrations.Migration):

    dependencies = [
        ('console', '0001_platform_seed'),
        ('service_plugins', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(seed_plugin_menus, migrations.RunPython.noop),
    ]
