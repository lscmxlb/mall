"""P4-6 菜单种子：自媒体渠道（D15 任务 6/8，D14 按钮级权限）。

- 新增 4600 段菜单：抖音商品（列表）+ 同步商品/上架下架按钮
  （permission_key 首段统一为 media:，租户后台平面）
- tenant_admin 授权重建：复制 0009 累计的 FULL_CRUD_IDS + SPECIAL_ACTIONS，
  并保留「permission_key 以 merchant: 开头则不授权」的跳过逻辑；
  新增 4610 授权 ['view', 'sync', 'shelf']（media:douyin 三键）
- 迁移内对全部 permission_key 做三段式自检

注意：未来菜单种子迁移重复 tenant_admin 重建循环时，必须保留
「permission_key 以 merchant: 开头则不授权」的跳过逻辑。
"""
import re

from django.conf import settings
from django.db import migrations

KEY_RE = re.compile(r'^[a-z][a-z0-9_]*:[a-z][a-z0-9_]*:[a-zA-Z][a-zA-Z0-9_]*$')

# 行：id, parent_id, 名称, 类型(1目录/2菜单/3按钮), 路由, 图标, 权限键, 排序, 可见
MENUS = [
    (4600, None, '自媒体渠道', 1, '', 'VideoCameraOutlined', None, 16, True),
    (4610, 4600, '抖音商品', 2, '/channels/douyin', '', 'media:douyin:view', 1, True),
    (4611, 4610, '同步商品', 3, '', '', 'media:douyin:sync', 1, True),
    (4612, 4610, '上架/下架', 3, '', '', 'media:douyin:shelf', 2, True),
]

# 具备完整 CRUD 按钮的菜单：tenant_admin 授权展开 view/create/update/delete
FULL_CRUD_IDS = {20, 2000, 2010, 2200, 2310, 2500, 3920, 4310, 4320}
# 非 CRUD 的差异化动作（历次种子累计，重建时须全量重复；4610 为本次新增）
SPECIAL_ACTIONS = {
    2700: ['view', 'reply', 'delete'],
    2940: ['view', 'pay'],
    3910: ['view', 'approve', 'reject'],
    30: ['view', 'manage'],
    4410: ['view', 'create', 'update', 'delete', 'activate'],
    4420: ['view', 'create', 'update', 'confirm', 'issue', 'produce', 'cancel', 'delete'],
    4428: ['view', 'create', 'delete'],
    2810: ['view', 'create', 'update', 'delete', 'approve', 'reject', 'suspend', 'resume'],
    2910: ['view', 'generate', 'confirm', 'pay'],
    2920: ['view'],
    2930: ['view', 'manage'],
    4610: ['view', 'sync', 'shelf'],
}


def seed_p4_media_douyin_menu(apps, schema_editor):
    if schema_editor.connection.alias == settings.CONTROL_DB_ALIAS:
        return  # 平台平面菜单树见 console.0001
    Menu = apps.get_model('roles', 'Menu')
    Role = apps.get_model('roles', 'Role')
    RoleMenu = apps.get_model('roles', 'RoleMenu')
    UserRole = apps.get_model('roles', 'UserRole')
    User = apps.get_model('auth', 'User')

    for menu_id, parent_id, name, menu_type, route, icon, perm_key, sort, visible in MENUS:
        if perm_key:
            assert KEY_RE.match(perm_key), f'非法权限键: {perm_key}'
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
        RoleMenu.objects.filter(role=tenant_admin).delete()
        for menu in Menu.objects.order_by('id'):
            if menu.permission_key and menu.permission_key.startswith('merchant:'):
                continue  # 入驻商工作台菜单不下发租户后台
            if menu.id in FULL_CRUD_IDS:
                actions = ['view', 'create', 'update', 'delete']
            elif menu.id in SPECIAL_ACTIONS:
                actions = SPECIAL_ACTIONS[menu.id]
            else:
                actions = []
            RoleMenu.objects.create(role=tenant_admin, menu=menu, actions=actions)

        for user in User.objects.filter(is_superuser=True):
            UserRole.objects.get_or_create(user_id=user.pk, role_id=tenant_admin.pk)


class Migration(migrations.Migration):

    dependencies = [
        ('roles', '0009_p4_merchant_console_menu_seed'),
    ]

    operations = [
        migrations.RunPython(seed_p4_media_douyin_menu, migrations.RunPython.noop),
    ]
