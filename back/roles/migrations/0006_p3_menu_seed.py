"""P3-5 菜单种子：生产管理（BOM 管理 / 生产单 / 成本）授权与下发。

- 新增顶层目录 4400 生产管理，排序 15（沿用 0005 的 10 步长留空策略，插在
  采购管理 10 与用户管理 20 之间，不动其他顶层排序）
- 4410 BOM 管理（production:bom:view + 新增/编辑/启用/删除按钮）
- 4420 生产单（production:order:view + 创建/编辑/确认/领料/产出/取消/删除按钮）
- 4428 成本查看（production:cost:view，tenant_admin 动作展开 view/create/delete）
- tenant_admin 授权重建：菜单展开实际动作，纯查看菜单不展开（避免垃圾键）
- 迁移内对全部 permission_key 做三段式自检
"""
import re

from django.conf import settings
from django.db import migrations

KEY_RE = re.compile(r'^[a-z][a-z0-9_]*:[a-z][a-z0-9_]*:[a-zA-Z][a-zA-Z0-9_]*$')

# 顶层菜单排序（仅新增目录；其余顶层沿用 0005 排序不动）
TOP_SORTS = {
    4400: 15,  # 生产管理（新增，采购管理 10 与用户管理 20 之间）
}

# 新增节点：id, parent_id, 名称, 类型(1目录/2菜单/3按钮), 路由, 图标, 权限键, 排序, 可见
MENUS = [
    # 生产管理
    (4400, None, '生产管理', 1, '', 'ApartmentOutlined', None, 15, True),
    (4410, 4400, 'BOM 管理', 2, '/production/boms', '', 'production:bom:view', 1, True),
    (4411, 4410, '新增 BOM', 3, '', '', 'production:bom:create', 1, True),
    (4412, 4410, '编辑 BOM', 3, '', '', 'production:bom:update', 2, True),
    (4413, 4410, '启用 BOM', 3, '', '', 'production:bom:activate', 3, True),
    (4414, 4410, '删除 BOM', 3, '', '', 'production:bom:delete', 4, True),
    (4420, 4400, '生产单', 2, '/production/orders', '', 'production:order:view', 2, True),
    (4421, 4420, '新增生产单', 3, '', '', 'production:order:create', 1, True),
    (4422, 4420, '编辑生产单', 3, '', '', 'production:order:update', 2, True),
    (4423, 4420, '确认生产单', 3, '', '', 'production:order:confirm', 3, True),
    (4424, 4420, '生产领料', 3, '', '', 'production:order:issue', 4, True),
    (4425, 4420, '生产产出', 3, '', '', 'production:order:produce', 5, True),
    (4426, 4420, '取消生产单', 3, '', '', 'production:order:cancel', 6, True),
    (4427, 4420, '删除生产单', 3, '', '', 'production:order:delete', 7, True),
    (4428, 4420, '成本查看', 3, '', '', 'production:cost:view', 8, True),
    (4429, 4420, '成本录入', 3, '', '', 'production:cost:create', 9, True),
    (4430, 4420, '成本删除', 3, '', '', 'production:cost:delete', 10, True),
]

# 具备完整 CRUD 按钮的菜单：tenant_admin 授权展开 view/create/update/delete
FULL_CRUD_IDS = {20, 2000, 2010, 2200, 2310, 2500, 2810, 3920, 4310, 4320}
# 非 CRUD 的差异化动作（含 P3-5 生产：BOM 启用作扩展动作、生产单全动作、成本三键）
SPECIAL_ACTIONS = {
    2700: ['view', 'reply', 'delete'],
    2940: ['view', 'pay'],
    3910: ['view', 'approve', 'reject'],
    30: ['view', 'manage'],
    4410: ['view', 'create', 'update', 'delete', 'activate'],
    4420: ['view', 'create', 'update', 'confirm', 'issue', 'produce', 'cancel', 'delete'],
    4428: ['view', 'create', 'delete'],
}


def seed_p3_menu(apps, schema_editor):
    if schema_editor.connection.alias == settings.CONTROL_DB_ALIAS:
        return  # 平台平面菜单树见 console.0001
    Menu = apps.get_model('roles', 'Menu')
    Role = apps.get_model('roles', 'Role')
    RoleMenu = apps.get_model('roles', 'RoleMenu')
    UserRole = apps.get_model('roles', 'UserRole')
    User = apps.get_model('auth', 'User')

    for menu_id, sort_order in TOP_SORTS.items():
        Menu.objects.filter(id=menu_id).update(sort_order=sort_order)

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
        ('roles', '0005_p2_menu_seed'),
    ]

    operations = [
        migrations.RunPython(seed_p3_menu, migrations.RunPython.noop),
    ]
