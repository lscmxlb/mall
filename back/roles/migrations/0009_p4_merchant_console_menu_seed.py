"""P4-5 菜单种子：入驻商工作台（D8 任务 5/8，D14 按钮级权限）。

- 新增角色 merchant_owner（入驻商主理人）：data_scope=self，仅授工作台菜单
- 新增 4500 段菜单：我的商品/我的订单/我的结算单 + 动作按钮
  （permission_key 首段统一为 merchant，与租户后台 mall:*/finance:* 平面区分）
- 2810 新增按钮 2818「账号管理」：mall:merchant:account（平台侧开通/重置主理人账号）
- tenant_admin 授权重建：跳过 merchant 前缀控制台菜单（不泄漏到租户后台）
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
    (4500, None, '入驻商工作台', 1, '', 'ShopOutlined', None, 20, True),
    (4510, 4500, '我的商品', 2, '/merchant/products', '', 'merchant:product:view', 1, True),
    (4511, 4510, '上架/下架', 3, '', '', 'merchant:product:shelf', 1, True),
    (4520, 4500, '我的订单', 2, '/merchant/orders', '', 'merchant:order:view', 2, True),
    (4521, 4520, '确认订单', 3, '', '', 'merchant:order:confirm', 1, True),
    (4522, 4520, '发货', 3, '', '', 'merchant:order:ship', 2, True),
    (4530, 4500, '我的结算单', 2, '/merchant/settlements', '', 'merchant:settlement:view', 3, True),
    (2818, 2810, '账号管理', 3, '', '', 'mall:merchant:account', 8, True),
]

# 入驻商工作台授予 merchant_owner 的角色动作（按钮节点自身权限键随行授予）
MERCHANT_ROLE_ACTIONS = {
    4510: ['view', 'shelf'],
    4520: ['view', 'confirm', 'ship'],
    4530: ['view'],
}

# 具备完整 CRUD 按钮的菜单：tenant_admin 授权展开 view/create/update/delete
FULL_CRUD_IDS = {20, 2000, 2010, 2200, 2310, 2500, 3920, 4310, 4320}
# 非 CRUD 的差异化动作（历次种子累计，重建时须全量重复）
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
}


def seed_p4_merchant_console_menu(apps, schema_editor):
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

    # 入驻商角色：数据范围=本人，仅授工作台菜单
    merchant_role, _ = Role.objects.update_or_create(
        role_code='merchant_owner',
        defaults={
            'name': '入驻商主理人',
            'role_desc': '入驻商工作台：我的商品/订单/结算单（数据范围=本人）',
            'user_type': 'tenant',
            'data_scope': 'self',
            'status': True,
            'sort_order': 3,
        },
    )
    RoleMenu.objects.filter(role=merchant_role).delete()
    for menu_id, parent_id, name, menu_type, route, icon, perm_key, sort, visible in MENUS:
        if not perm_key or perm_key.startswith('mall:'):
            continue  # 账号管理按钮属平台侧，不授入驻商角色
        RoleMenu.objects.create(
            role=merchant_role,
            menu_id=menu_id,
            actions=MERCHANT_ROLE_ACTIONS.get(menu_id, []),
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
        ('roles', '0008_p4_settlement_menu_seed'),
    ]

    operations = [
        migrations.RunPython(seed_p4_merchant_console_menu, migrations.RunPython.noop),
    ]
