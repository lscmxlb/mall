"""P2-5 菜单种子：采购管理（供应商/采购单）、应付管理、审批中心/审批策略对齐、会计初始化挂靠。

- 顶层排序重排为 10 步长（采购管理插在仪表盘之后），为后续菜单留插入空间
- workflow 菜单对齐 P2-4 权限键：3910 审批中心 → workflow:approval:view（+审批处理/驳回按钮），
  3920 审批流程 → 审批策略（workflow:policy:view + 策略/审批流管理按钮）
- 新增 2940 应付管理（finance:payable:*）；菜单 30 会计初始化由孤儿 parent=3 挂回 2900
  财务管理（页面未实现，保持 visible=False，仅授予权限键）
- tenant_admin 授权重建：CRUD 菜单展开实际动作，纯查看菜单不展开（避免垃圾键）
- 迁移内对全部 permission_key 做三段式自检
"""
import re

from django.conf import settings
from django.db import migrations

KEY_RE = re.compile(r'^[a-z][a-z0-9_]*:[a-z][a-z0-9_]*:[a-zA-Z][a-zA-Z0-9_]*$')

# 顶层菜单排序重排（id → sort_order，10 步长）
TOP_SORTS = {
    1: 0,      # 仪表盘
    4300: 10,  # 采购管理（新增）
    2000: 20,  # 用户管理
    2010: 30,  # 管理员管理
    20: 40,    # 角色管理
    2200: 50,  # 文章管理
    2300: 60,  # 产品管理
    2400: 70,  # 购物车
    2500: 80,  # 订单管理
    2600: 90,  # 售后管理
    2700: 100,  # 评价管理
    2800: 110,  # 商户管理
    2900: 120,  # 财务管理
    3000: 130,  # 批量操作
    3100: 140,  # 运营管理
    3200: 150,  # 营销展示
    3300: 160,  # 消息中心
    3400: 170,  # 门店管理
    3500: 180,  # 订单溯源
    3600: 190,  # 我的收藏
    3700: 200,  # 个人中心
    3800: 210,  # 操作日志
    3900: 220,  # 工作流
    4000: 230,  # 高级工具
    4100: 240,  # 电商增强
    4200: 250,  # 高级功能
    2: 900,    # 系统设置
}

# 修复/调整既有节点：id, parent_id, 名称, 类型, 路由, 图标, 权限键, 排序, 可见
FIXES = [
    (3900, None, '工作流', 1, '', 'PartitionOutlined', None, 220, True),
    (3910, 3900, '审批中心', 2, '/workflow/approvals', '', 'workflow:approval:view', 1, True),
    (3920, 3900, '审批策略', 2, '/workflow/policies', '', 'workflow:policy:view', 2, True),
    (30, 2900, '会计初始化', 2, '/finance/accounting', 'AccountBookOutlined', 'finance:accounting:view', 5, False),
]

# 新增节点：id, parent_id, 名称, 类型(1目录/2菜单/3按钮), 路由, 图标, 权限键, 排序, 可见
MENUS = [
    # 采购管理
    (4300, None, '采购管理', 1, '', 'ProfileOutlined', None, 10, True),
    (4310, 4300, '供应商管理', 2, '/partners', '', 'partners:partner:view', 1, True),
    (4311, 4310, '新增供应商', 3, '', '', 'partners:partner:create', 1, True),
    (4312, 4310, '编辑供应商', 3, '', '', 'partners:partner:update', 2, True),
    (4313, 4310, '删除供应商', 3, '', '', 'partners:partner:delete', 3, True),
    (4320, 4300, '采购单', 2, '/purchase/orders', '', 'purchase:order:view', 2, True),
    (4321, 4320, '新增采购单', 3, '', '', 'purchase:order:create', 1, True),
    (4322, 4320, '编辑采购单', 3, '', '', 'purchase:order:update', 2, True),
    (4323, 4320, '删除采购单', 3, '', '', 'purchase:order:delete', 3, True),
    (4324, 4320, '确认采购单', 3, '', '', 'purchase:order:confirm', 4, True),
    (4325, 4320, '收货入库', 3, '', '', 'purchase:order:receive', 5, True),
    (4326, 4320, '取消采购单', 3, '', '', 'purchase:order:cancel', 6, True),
    # 财务管理 - 应付管理
    (2940, 2900, '应付管理', 2, '/payables', '', 'finance:payable:view', 4, True),
    (2941, 2940, '付款登记', 3, '', '', 'finance:payable:pay', 1, True),
    # 工作流 - 审批中心动作
    (3911, 3910, '审批处理', 3, '', '', 'workflow:approval:approve', 1, True),
    (3912, 3910, '驳回审批', 3, '', '', 'workflow:approval:reject', 2, True),
    # 工作流 - 审批策略动作
    (3921, 3920, '新增策略', 3, '', '', 'workflow:policy:create', 1, True),
    (3922, 3920, '编辑策略', 3, '', '', 'workflow:policy:update', 2, True),
    (3923, 3920, '删除策略', 3, '', '', 'workflow:policy:delete', 3, True),
]

# 具备完整 CRUD 按钮的菜单：tenant_admin 授权展开 view/create/update/delete
FULL_CRUD_IDS = {20, 2000, 2010, 2200, 2310, 2500, 2810, 3920, 4310, 4320}
# 非 CRUD 的差异化动作
SPECIAL_ACTIONS = {
    2700: ['view', 'reply', 'delete'],
    2940: ['view', 'pay'],
    3910: ['view', 'approve', 'reject'],
    30: ['view', 'manage'],
}


def seed_p2_menu(apps, schema_editor):
    if schema_editor.connection.alias == settings.CONTROL_DB_ALIAS:
        return  # 平台平面菜单树见 console.0001
    Menu = apps.get_model('roles', 'Menu')
    Role = apps.get_model('roles', 'Role')
    RoleMenu = apps.get_model('roles', 'RoleMenu')
    UserRole = apps.get_model('roles', 'UserRole')
    User = apps.get_model('auth', 'User')

    for menu_id, sort_order in TOP_SORTS.items():
        Menu.objects.filter(id=menu_id).update(sort_order=sort_order)

    rows = FIXES + MENUS
    for menu_id, parent_id, name, menu_type, route, icon, perm_key, sort, visible in rows:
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
        ('roles', '0004_full_menu_seed'),
    ]

    operations = [
        migrations.RunPython(seed_p2_menu, migrations.RunPython.noop),
    ]
