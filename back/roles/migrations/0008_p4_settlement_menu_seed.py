"""P4-4 菜单种子：结算与抽佣重建（D8 类目抽佣 + 台账结算，D14 按钮级权限）。

- 2910「结算单」新增动作键：2911 generate / 2912 confirm / 2913 pay
- 2930「抽佣规则」新增动作键：2931 manage（新增/编辑/删除）
- 2920「交易流水」沿用 finance:transaction:view（展示结算台账）
- tenant_admin 授权重建：2910 展开 view/generate/confirm/pay、2930 展开 view/manage、2920 view
- 迁移内对全部 permission_key 做三段式自检
"""
import re

from django.conf import settings
from django.db import migrations

KEY_RE = re.compile(r'^[a-z][a-z0-9_]*:[a-z][a-z0-9_]*:[a-zA-Z][a-zA-Z0-9_]*$')

# 行：id, parent_id, 名称, 类型(1目录/2菜单/3按钮), 路由, 图标, 权限键, 排序, 可见
MENUS = [
    (2910, 2900, '结算单', 2, '/settlement', '', 'finance:settlement:view', 1, True),
    (2911, 2910, '生成结算单', 3, '', '', 'finance:settlement:generate', 1, True),
    (2912, 2910, '确认结算单', 3, '', '', 'finance:settlement:confirm', 2, True),
    (2913, 2910, '打款结算单', 3, '', '', 'finance:settlement:pay', 3, True),
    (2920, 2900, '交易流水', 2, '/settlement/transactions', '', 'finance:transaction:view', 2, True),
    (2930, 2900, '抽佣规则', 2, '/settlement/commission-rules', '', 'finance:commission_rule:view', 3, True),
    (2931, 2930, '管理抽佣规则', 3, '', '', 'finance:commission_rule:manage', 1, True),
]

# 具备完整 CRUD 按钮的菜单：tenant_admin 授权展开 view/create/update/delete
FULL_CRUD_IDS = {20, 2000, 2010, 2200, 2310, 2500, 3920, 4310, 4320}
# 非 CRUD 的差异化动作（含 P4-4 结算：生成/确认/打款与规则管理）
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


def seed_p4_settlement_menu(apps, schema_editor):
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
        ('roles', '0007_p4_merchant_menu_seed'),
    ]

    operations = [
        migrations.RunPython(seed_p4_settlement_menu, migrations.RunPython.noop),
    ]
