"""P4-7 菜单种子：视频号与小红书商品（D15 任务 7/8，D14 按钮级权限）。

- 4600 自媒体渠道下新增两页：4620 视频号商品（/channels/wechat-channels）、
  4630 小红书商品（/channels/xiaohongshu），各带「同步商品 / 上架下架」按钮；
- permission_key 首段 media:（租户后台平面），与抖音 media:douyin:* 同构；
- tenant_admin 授予 view/sync/shelf 三键（逐个菜单授权，不重建全量 RoleMenu，
  避免覆盖后续种子 0011~0057 已授予的其它菜单）。
"""
import re

from django.conf import settings
from django.db import migrations

KEY_RE = re.compile(r'^[a-z][a-z0-9_]*:[a-z][a-z0-9_]*:[a-zA-Z][a-zA-Z0-9_]*$')

# 行：id, parent_id, 名称, 类型(1目录/2菜单/3按钮), 路由, 图标, 权限键, 排序, 可见
MENUS = [
    (4620, 4600, '视频号商品', 2, '/channels/wechat-channels', '', 'media:wechat_channels:view', 2, True),
    (4621, 4620, '同步商品', 3, '', '', 'media:wechat_channels:sync', 1, True),
    (4622, 4620, '上架/下架', 3, '', '', 'media:wechat_channels:shelf', 2, True),
    (4630, 4600, '小红书商品', 2, '/channels/xiaohongshu', '', 'media:xiaohongshu:view', 3, True),
    (4631, 4630, '同步商品', 3, '', '', 'media:xiaohongshu:sync', 1, True),
    (4632, 4630, '上架/下架', 3, '', '', 'media:xiaohongshu:shelf', 2, True),
]

MENU_ACTIONS = {
    4620: ['view', 'sync', 'shelf'],
    4630: ['view', 'sync', 'shelf'],
}

MENU_IDS = [row[0] for row in MENUS]


def seed_menus(apps, schema_editor):
    if schema_editor.connection.alias == settings.CONTROL_DB_ALIAS:
        return
    Menu = apps.get_model('roles', 'Menu')
    Role = apps.get_model('roles', 'Role')
    RoleMenu = apps.get_model('roles', 'RoleMenu')

    for menu_id, parent_id, name, menu_type, route, icon, perm_key, sort_order, visible in MENUS:
        if perm_key:
            assert KEY_RE.match(perm_key), f'非法权限键: {perm_key}'
        Menu.objects.update_or_create(
            id=menu_id,
            defaults={
                'parent_id': parent_id, 'menu_name': name, 'menu_type': menu_type,
                'route_path': route, 'icon': icon,
                'permission_key': perm_key, 'sort_order': sort_order,
                'visible': visible, 'status': True,
            },
        )

    tenant_admin = Role.objects.filter(role_code='tenant_admin').first()
    if tenant_admin is not None:
        # 每个菜单（含按钮菜单）都要有 RoleMenu 行：页面行带 view/sync/shelf 动作，
        # 按钮行仅登记不重复授予（与 0010 抖音种子同构）。
        for menu_id in MENU_IDS:
            RoleMenu.objects.update_or_create(
                role=tenant_admin, menu_id=menu_id,
                defaults={'actions': MENU_ACTIONS.get(menu_id, [])},
            )


def unseed_menus(apps, schema_editor):
    if schema_editor.connection.alias == settings.CONTROL_DB_ALIAS:
        return
    Menu = apps.get_model('roles', 'Menu')
    RoleMenu = apps.get_model('roles', 'RoleMenu')
    RoleMenu.objects.filter(menu_id__in=MENU_IDS).delete()
    Menu.objects.filter(id__in=MENU_IDS).delete()


class Migration(migrations.Migration):

    dependencies = [
        # 远端已占用 0058/0059（桶装水 P1/P2 菜单），本迁移顺延为 0060
        ('roles', '0059_water_p2_menu_seed'),
    ]

    operations = [
        migrations.RunPython(seed_menus, unseed_menus),
    ]