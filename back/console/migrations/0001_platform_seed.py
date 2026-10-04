"""平台平面种子：platform:* 菜单树 + platform_admin 角色（仅控制库生效）。

roles 0003/0004 的租户平面种子在控制库被守卫跳过，平台菜单与授权由本迁移负责；
菜单路由 /platform/* 与 admin 前端平台控制台路由组对齐（D12）。
"""
from django.conf import settings
from django.db import migrations

PLATFORM_MENUS = [
    # id, parent_id, 名称, 类型（2 菜单/3 按钮）, 路由, 图标, 权限键, 排序
    (5000, None, '平台概览', 2, '/platform/dashboard', 'DashboardOutlined', 'platform:dashboard:view', 0),
    (5100, None, '租户管理', 2, '/platform/tenants', 'ShopOutlined', 'platform:tenant:view', 10),
    (5101, 5100, '开通租户', 3, '', '', 'platform:tenant:create', 1),
    (5102, 5100, '租户状态变更', 3, '', '', 'platform:tenant:update', 2),
    (5200, None, '域名管理', 2, '/platform/domains', 'GlobalOutlined', 'platform:domain:view', 20),
    (5201, 5200, '绑定域名', 3, '', '', 'platform:domain:create', 1),
    (5202, 5200, '解绑域名', 3, '', '', 'platform:domain:delete', 2),
    (5300, None, '模块管理', 2, '/platform/modules', 'AppstoreOutlined', 'platform:module:view', 30),
    (5301, 5300, '模块开关', 3, '', '', 'platform:module:update', 1),
    (5400, None, '订阅管理', 2, '/platform/subscriptions', 'CalendarOutlined', 'platform:subscription:view', 40),
    (5401, 5400, '新增订阅', 3, '', '', 'platform:subscription:create', 1),
]

PLATFORM_ROLE_DEFAULTS = {
    'name': '平台管理员',
    'role_desc': '平台控制台全部权限',
    'user_type': 'platform',
    'data_scope': 'all',
    'status': True,
    'sort_order': 0,
}


def seed_platform(apps, schema_editor):
    alias = schema_editor.connection.alias
    if alias != settings.CONTROL_DB_ALIAS:
        return
    # roles 属双平面同构 app（router 不路由、跟随默认连接），
    # 迁移期必须显式 .using(alias)，否则会写进租户平面默认库。
    Menu = apps.get_model('roles', 'Menu')
    Role = apps.get_model('roles', 'Role')
    RoleMenu = apps.get_model('roles', 'RoleMenu')

    for menu_id, parent_id, name, menu_type, route, icon, perm_key, sort in PLATFORM_MENUS:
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

    role, _ = Role.objects.using(alias).update_or_create(
        role_code='platform_admin', defaults=PLATFORM_ROLE_DEFAULTS,
    )
    RoleMenu.objects.using(alias).filter(role=role).delete()
    for menu in Menu.objects.using(alias).filter(permission_key__startswith='platform:').order_by('id'):
        RoleMenu.objects.using(alias).create(role=role, menu=menu, actions=[])


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ('roles', '0004_full_menu_seed'),
    ]

    operations = [
        migrations.RunPython(seed_platform, migrations.RunPython.noop),
    ]
