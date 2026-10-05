"""P4-2 菜单种子：入驻商管理重建（D8 完整档案 + D14 按钮级权限）。

- 2800 目录更名「入驻商管理」；2810「入驻商」保留 /merchants 路由
- 新增动作键 2814-2817：approve（审核通过）/reject（驳回）/suspend（停用）/resume（恢复）
- 全量清理：删除 2820 入驻申请 / 2830 商户看板 菜单（RoleMenu 随 Menu 级联）
- tenant_admin 授权重建：2810 展开 view/create/update/delete/approve/reject/suspend/resume
- 迁移内对全部 permission_key 做三段式自检
"""
import re

from django.conf import settings
from django.db import migrations

KEY_RE = re.compile(r'^[a-z][a-z0-9_]*:[a-z][a-z0-9_]*:[a-zA-Z][a-zA-Z0-9_]*$')

# 行：id, parent_id, 名称, 类型(1目录/2菜单/3按钮), 路由, 图标, 权限键, 排序, 可见
MENUS = [
    (2800, None, '入驻商管理', 1, '', 'AppstoreOutlined', None, 10, True),
    (2810, 2800, '入驻商', 2, '/merchants', '', 'mall:merchant:view', 1, True),
    (2811, 2810, '新增入驻商', 3, '', '', 'mall:merchant:create', 1, True),
    (2812, 2810, '编辑入驻商', 3, '', '', 'mall:merchant:update', 2, True),
    (2813, 2810, '删除入驻商', 3, '', '', 'mall:merchant:delete', 3, True),
    (2814, 2810, '审核通过', 3, '', '', 'mall:merchant:approve', 4, True),
    (2815, 2810, '驳回', 3, '', '', 'mall:merchant:reject', 5, True),
    (2816, 2810, '停用', 3, '', '', 'mall:merchant:suspend', 6, True),
    (2817, 2810, '恢复', 3, '', '', 'mall:merchant:resume', 7, True),
]

# 全量清理的遗留菜单（入驻申请流 / 商户看板）
DELETE_IDS = [2820, 2830]

# 具备完整 CRUD 按钮的菜单：tenant_admin 授权展开 view/create/update/delete
FULL_CRUD_IDS = {20, 2000, 2010, 2200, 2310, 2500, 3920, 4310, 4320}
# 非 CRUD 的差异化动作（2810 P4-2 入驻商含审核/启停动作）
SPECIAL_ACTIONS = {
    2700: ['view', 'reply', 'delete'],
    2940: ['view', 'pay'],
    3910: ['view', 'approve', 'reject'],
    30: ['view', 'manage'],
    4410: ['view', 'create', 'update', 'delete', 'activate'],
    4420: ['view', 'create', 'update', 'confirm', 'issue', 'produce', 'cancel', 'delete'],
    4428: ['view', 'create', 'delete'],
    2810: ['view', 'create', 'update', 'delete', 'approve', 'reject', 'suspend', 'resume'],
}


def seed_p4_merchant_menu(apps, schema_editor):
    if schema_editor.connection.alias == settings.CONTROL_DB_ALIAS:
        return  # 平台平面菜单树见 console.0001
    Menu = apps.get_model('roles', 'Menu')
    Role = apps.get_model('roles', 'Role')
    RoleMenu = apps.get_model('roles', 'RoleMenu')
    UserRole = apps.get_model('roles', 'UserRole')
    User = apps.get_model('auth', 'User')

    Menu.objects.filter(id__in=DELETE_IDS).delete()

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
        ('roles', '0006_p3_menu_seed'),
    ]

    operations = [
        migrations.RunPython(seed_p4_merchant_menu, migrations.RunPython.noop),
    ]
