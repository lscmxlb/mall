"""M4-2 项目 + 工时费用菜单种子：项目 / 项目领料 / 工时费用 / 费用类型。"""
from django.conf import settings
from django.db import migrations

MENUS = [
    # (id, parent_id, name, menu_type, route, permission_key, sort_order, icon)
    (4900, None, '项目管理', 1, '', '', 18, 'ProjectOutlined'),
    (4910, 4900, '项目', 2, '/project/projects', 'project:project:view', 1, 'FolderOpenOutlined'),
    (4911, 4910, '新增项目', 3, '', 'project:project:create', 1, ''),
    (4912, 4910, '编辑项目', 3, '', 'project:project:update', 2, ''),
    (4913, 4910, '删除项目', 3, '', 'project:project:delete', 3, ''),
    (4914, 4910, '项目状态', 3, '', 'project:project:status', 4, ''),
    (4920, 4900, '项目领料', 2, '/project/issues', 'project:issue:view', 2, 'ImportOutlined'),
    (4921, 4920, '新增领料', 3, '', 'project:issue:create', 1, ''),
    (4922, 4920, '编辑领料', 3, '', 'project:issue:update', 2, ''),
    (4923, 4920, '删除领料', 3, '', 'project:issue:delete', 3, ''),
    (4924, 4920, '领料完成/冲销', 3, '', 'project:issue:status', 4, ''),
    (4930, 4900, '工时费用', 2, '/project/time-expenses', 'project:timeexpense:view', 3, 'FieldTimeOutlined'),
    (4931, 4930, '新增工时费用', 3, '', 'project:timeexpense:create', 1, ''),
    (4932, 4930, '编辑工时费用', 3, '', 'project:timeexpense:update', 2, ''),
    (4933, 4930, '删除工时费用', 3, '', 'project:timeexpense:delete', 3, ''),
    (4934, 4930, '工时费用完成/冲销', 3, '', 'project:timeexpense:status', 4, ''),
    (4940, 4900, '费用类型', 2, '/project/expense-types', 'project:expensetype:view', 4, 'TagsOutlined'),
    (4941, 4940, '维护费用类型', 3, '', 'project:expensetype:manage', 1, ''),
]


def seed_menus(apps, schema_editor):
    if schema_editor.connection.alias == settings.CONTROL_DB_ALIAS:
        return
    Menu = apps.get_model('roles', 'Menu')
    Role = apps.get_model('roles', 'Role')
    RoleMenu = apps.get_model('roles', 'RoleMenu')

    for menu_id, parent_id, name, menu_type, route, key, sort_order, icon in MENUS:
        Menu.objects.update_or_create(
            id=menu_id,
            defaults={
                'parent_id': parent_id, 'menu_name': name, 'menu_type': menu_type,
                'route_path': route, 'icon': icon,
                'permission_key': key, 'sort_order': sort_order,
                'visible': True, 'status': True,
            },
        )
    tenant_admin = Role.objects.filter(id=1).first()
    if tenant_admin is not None:
        for menu_id, *_ in MENUS:
            RoleMenu.objects.get_or_create(
                role=tenant_admin, menu_id=menu_id, defaults={'actions': []},
            )


def unseed_menus(apps, schema_editor):
    if schema_editor.connection.alias == settings.CONTROL_DB_ALIAS:
        return
    Menu = apps.get_model('roles', 'Menu')
    Menu.objects.filter(id__in=[row[0] for row in MENUS]).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('roles', '0040_planning_menu_seed'),
    ]

    operations = [
        migrations.RunPython(seed_menus, unseed_menus),
    ]
