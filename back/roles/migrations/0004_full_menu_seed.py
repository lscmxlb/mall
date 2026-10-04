"""D13 菜单后端驱动：完整菜单树种子（对齐 admin 前端路由）。

- 修复菜单 1 的非法两段键 'dashboard:view' → 'core:dashboard:view'
- 菜单 20 提为顶层（/roles）；21/22/30 置 visible=False（页面未实现，数据保留）
- 全量业务树：权限键首段（模块命名空间）与 tenants.modules.MODULE_PATH_PREFIXES
  对齐，模块开关关闭时对应菜单自动从下发树中消失
- tenant_admin 授权重建：CRUD 菜单展开实际动作，纯查看菜单不展开（避免垃圾键）
- 迁移内对全部 permission_key 做三段式自检
"""
import re

from django.conf import settings
from django.db import migrations

KEY_RE = re.compile(r'^[a-z][a-z0-9_]*:[a-z][a-z0-9_]*:[a-zA-Z][a-zA-Z0-9_]*$')

# 修复既有节点：id, parent_id, 名称, 类型, 路由, 图标, 权限键, 排序, 可见
FIXES = [
    (1, None, '仪表盘', 2, '/', 'HomeOutlined', 'core:dashboard:view', 0, True),
    (2, None, '系统设置', 1, '/settings', 'SettingOutlined', None, 90, True),
    (20, None, '角色管理', 2, '/roles', 'SafetyOutlined', 'settings:role:view', 3, True),
    (21, 2, '菜单管理', 2, '/settings/menu', 'MenuOutlined', 'settings:menu:view', 1, False),
    (22, 2, '部门管理', 2, '/settings/dept', 'ApartmentOutlined', 'settings:dept:view', 2, False),
    (30, 3, '会计初始化', 2, '/finance/accounting', 'AccountBookOutlined', 'finance:accounting:view', 1, False),
]

# 新增节点：id, parent_id, 名称, 类型(1目录/2菜单/3按钮), 路由, 图标, 权限键, 排序, 可见
MENUS = [
    # 用户管理
    (2000, None, '用户管理', 2, '/users', 'UserOutlined', 'core:user:view', 1, True),
    (2001, 2000, '新增用户', 3, '', '', 'core:user:create', 1, True),
    (2002, 2000, '编辑用户', 3, '', '', 'core:user:update', 2, True),
    (2003, 2000, '删除用户', 3, '', '', 'core:user:delete', 3, True),
    # 管理员管理
    (2010, None, '管理员管理', 2, '/admin/users', 'TeamOutlined', 'core:admin_user:view', 2, True),
    (2011, 2010, '新增管理员', 3, '', '', 'core:admin_user:create', 1, True),
    (2012, 2010, '编辑管理员', 3, '', '', 'core:admin_user:update', 2, True),
    (2013, 2010, '删除管理员', 3, '', '', 'core:admin_user:delete', 3, True),
    # 系统设置子项（父 2）
    (2100, 2, '系统配置', 2, '/system/configs', '', 'settings:system_config:view', 10, True),
    (2110, 2, '全局配置', 2, '/config', '', 'settings:config:view', 11, True),
    (2120, 2, '缓存管理', 2, '/cache/entries', '', 'settings:cache:view', 12, True),
    (2130, 2, '定时任务', 2, '/tools/tasks', '', 'settings:task:view', 13, True),
    # 文章管理（media 模块）
    (2200, None, '文章管理', 2, '/articles', 'FileTextOutlined', 'media:article:view', 4, True),
    (2201, 2200, '新增文章', 3, '', '', 'media:article:create', 1, True),
    (2202, 2200, '编辑文章', 3, '', '', 'media:article:update', 2, True),
    (2203, 2200, '删除文章', 3, '', '', 'media:article:delete', 3, True),
    # 产品管理（mall 模块）
    (2300, None, '产品管理', 1, '', 'ShoppingOutlined', None, 5, True),
    (2310, 2300, '产品列表', 2, '/products', '', 'mall:product:view', 1, True),
    (2311, 2310, '新增产品', 3, '', '', 'mall:product:create', 1, True),
    (2312, 2310, '编辑产品', 3, '', '', 'mall:product:update', 2, True),
    (2313, 2310, '删除产品', 3, '', '', 'mall:product:delete', 3, True),
    (2320, 2300, '商品分类', 2, '/categories', '', 'mall:category:view', 2, True),
    (2330, 2300, '商品规格', 2, '/specs', '', 'mall:spec:view', 3, True),
    (2340, 2300, '品牌管理', 2, '/brands', '', 'mall:brand:view', 4, True),
    # 购物车（mall 模块）
    (2400, None, '购物车', 2, '/cart', 'ShoppingCartOutlined', 'mall:cart:view', 6, True),
    # 订单管理（mall 模块）
    (2500, None, '订单管理', 2, '/orders', 'ShopOutlined', 'mall:order:view', 7, True),
    (2501, 2500, '新增订单', 3, '', '', 'mall:order:create', 1, True),
    (2502, 2500, '编辑订单', 3, '', '', 'mall:order:update', 2, True),
    (2503, 2500, '删除订单', 3, '', '', 'mall:order:delete', 3, True),
    # 售后管理（mall 模块）
    (2600, None, '售后管理', 2, '/aftersales', 'SwapOutlined', 'mall:aftersale:view', 8, True),
    # 评价管理（mall 模块）
    (2700, None, '评价管理', 2, '/reviews', 'MessageOutlined', 'mall:review:view', 9, True),
    (2701, 2700, '回复评价', 3, '', '', 'mall:review:reply', 1, True),
    (2702, 2700, '删除评价', 3, '', '', 'mall:review:delete', 2, True),
    # 商户管理（mall 模块）
    (2800, None, '商户管理', 1, '', 'AppstoreOutlined', None, 10, True),
    (2810, 2800, '商户列表', 2, '/merchants', '', 'mall:merchant:view', 1, True),
    (2811, 2810, '新增商户', 3, '', '', 'mall:merchant:create', 1, True),
    (2812, 2810, '编辑商户', 3, '', '', 'mall:merchant:update', 2, True),
    (2813, 2810, '删除商户', 3, '', '', 'mall:merchant:delete', 3, True),
    (2820, 2800, '入驻申请', 2, '/merchants/applications', '', 'mall:merchant_application:view', 2, True),
    (2830, 2800, '商户看板', 2, '/merchant-dashboard/1', '', 'mall:merchant_dashboard:view', 3, True),
    # 财务管理（finance 模块）
    (2900, None, '财务管理', 1, '', 'DollarOutlined', None, 11, True),
    (2910, 2900, '结算单', 2, '/settlement', '', 'finance:settlement:view', 1, True),
    (2920, 2900, '交易流水', 2, '/settlement/transactions', '', 'finance:transaction:view', 2, True),
    (2930, 2900, '抽佣规则', 2, '/settlement/commission-rules', '', 'finance:commission_rule:view', 3, True),
    # 批量操作（warehouse 模块）
    (3000, None, '批量操作', 2, '/batch/operations', 'ClusterOutlined', 'warehouse:batch:view', 12, True),
    # 运营管理
    (3100, None, '运营管理', 1, '', 'ToolOutlined', None, 13, True),
    (3110, 3100, '仓库管理', 2, '/warehouses', '', 'warehouse:warehouse:view', 1, True),
    (3120, 3100, '快递公司', 2, '/express', '', 'warehouse:express:view', 2, True),
    (3130, 3100, '库存日志', 2, '/inventory-logs', '', 'warehouse:stock_log:view', 3, True),
    (3140, 3100, '模板管理', 2, '/templates', '', 'mall:template:view', 4, True),
    (3150, 3100, '支付日志', 2, '/pay-requests', '', 'mall:pay_request:view', 5, True),
    (3160, 3100, '通知日志', 2, '/notifications', '', 'core:notification_log:view', 6, True),
    # 营销展示（mall 模块）
    (3200, None, '营销展示', 1, '', 'PictureOutlined', None, 14, True),
    (3210, 3200, '轮播图管理', 2, '/slides', '', 'mall:slide:view', 1, True),
    (3220, 3200, '导航菜单', 2, '/navigation', '', 'mall:navigation:view', 2, True),
    # 消息中心（mall 模块，interaction API）
    (3300, None, '消息中心', 2, '/messages', 'BellOutlined', 'mall:message:view', 15, True),
    # 门店管理（store 模块）
    (3400, None, '门店管理', 2, '/stores', 'EnvironmentOutlined', 'store:store:view', 16, True),
    # 订单溯源（mall 模块，ordersP2 API）
    (3500, None, '订单溯源', 2, '/trace-sources', 'BranchesOutlined', 'mall:trace:view', 17, True),
    # 我的收藏（mall 模块，interaction API）
    (3600, None, '我的收藏', 2, '/favors', 'StarOutlined', 'mall:favor:view', 18, True),
    # 个人中心（core）
    (3700, None, '个人中心', 2, '/user-center', 'IdcardOutlined', 'core:profile:view', 19, True),
    # 操作日志（core）
    (3800, None, '操作日志', 2, '/audit-logs', 'AuditOutlined', 'core:audit_log:view', 20, True),
    # 工作流（core）
    (3900, None, '工作流', 1, '', 'PartitionOutlined', None, 21, True),
    (3910, 3900, '审批中心', 2, '/workflow/approvals', '', 'core:approval:view', 1, True),
    (3920, 3900, '审批流程', 2, '/workflow/processes', '', 'core:approval_flow:view', 2, True),
    # 高级工具（core）
    (4000, None, '高级工具', 1, '', 'BuildOutlined', None, 22, True),
    (4010, 4000, 'DIY页面', 2, '/diy-pages', '', 'core:diy_page:view', 1, True),
    (4020, 4000, '表单设计器', 2, '/form-designer', '', 'core:form:view', 2, True),
    (4030, 4000, '插件市场', 2, '/plugin-market', '', 'core:plugin:view', 3, True),
    (4040, 4000, '多语言', 2, '/languages', '', 'core:language:view', 4, True),
    (4050, 4000, 'APP导航', 2, '/app-nav', '', 'core:app_nav:view', 5, True),
    # 电商增强
    (4100, None, '电商增强', 1, '', 'MoneyCollectOutlined', None, 23, True),
    (4110, 4100, '优惠券', 2, '/coupons', '', 'mall:coupon:view', 1, True),
    (4120, 4100, '价格筛选', 2, '/screening-prices', '', 'mall:screening:view', 2, True),
    (4130, 4100, '友情链接', 2, '/links', '', 'mall:link:view', 3, True),
    (4140, 4100, 'SEO设置', 2, '/seo', '', 'core:seo:view', 4, True),
    # 高级功能
    (4200, None, '高级功能', 1, '', 'RiseOutlined', None, 24, True),
    (4210, 4200, '数据统计', 2, '/stats', '', 'core:stats:view', 1, True),
    (4220, 4200, '商品筛选', 2, '/product-filter', '', 'mall:product_filter:view', 2, True),
    (4230, 4200, '失效商品', 2, '/cart-invalid', '', 'mall:cart_invalid:view', 3, True),
    (4240, 4200, '积分抵扣', 2, '/integral-deduction', '', 'mall:integral:view', 4, True),
    (4250, 4200, '用户管理', 2, '/user-soft-delete', '', 'core:user_soft_delete:view', 5, True),
]

# 具备完整 CRUD 按钮的菜单：tenant_admin 授权展开 view/create/update/delete
FULL_CRUD_IDS = {20, 2000, 2010, 2200, 2310, 2500, 2810}
# 非 CRUD 的差异化动作
SPECIAL_ACTIONS = {2700: ['view', 'reply', 'delete']}


def seed_full_menu(apps, schema_editor):
    if schema_editor.connection.alias == settings.CONTROL_DB_ALIAS:
        return  # 平台平面菜单树见 console.0001
    Menu = apps.get_model('roles', 'Menu')
    Role = apps.get_model('roles', 'Role')
    RoleMenu = apps.get_model('roles', 'RoleMenu')
    UserRole = apps.get_model('roles', 'UserRole')
    User = apps.get_model('auth', 'User')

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
        ('roles', '0003_rbac_rebuild'),
    ]

    operations = [
        migrations.RunPython(seed_full_menu, migrations.RunPython.noop),
    ]
