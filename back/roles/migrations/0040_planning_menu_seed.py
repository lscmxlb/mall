"""M4-1 生产增强菜单种子：独立需求 / 销售预测 / MRP 净需求 / 资源排程。"""
from django.conf import settings
from django.db import migrations

MENUS = [
    # (id, parent_id, name, menu_type, route, permission_key, sort_order, icon)
    (4431, 4420, '生产过账', 3, '', 'production:order:post', 11, ''),
    (4440, 4400, '独立需求', 2, '/production/demands', 'production:demand:view', 3, 'FileAddOutlined'),
    (4441, 4440, '新增需求', 3, '', 'production:demand:create', 1, ''),
    (4442, 4440, '编辑需求', 3, '', 'production:demand:update', 2, ''),
    (4443, 4440, '删除需求', 3, '', 'production:demand:delete', 3, ''),
    (4444, 4440, '需求生效/关闭', 3, '', 'production:demand:status', 4, ''),
    (4450, 4400, '销售预测', 2, '/production/forecasts', 'production:forecast:view', 4, 'ForecastOutlined'),
    (4451, 4450, '新增预测', 3, '', 'production:forecast:create', 1, ''),
    (4452, 4450, '编辑预测', 3, '', 'production:forecast:update', 2, ''),
    (4453, 4450, '删除预测', 3, '', 'production:forecast:delete', 3, ''),
    (4454, 4450, '预测生效/关闭', 3, '', 'production:forecast:status', 4, ''),
    (4460, 4400, 'MRP 净需求', 2, '/production/mrp', 'production:mrp:view', 5, 'CalculatorOutlined'),
    (4461, 4460, '运行 MRP', 3, '', 'production:mrp:run', 1, ''),
    (4470, 4400, '资源排程', 2, '/production/resources', 'production:resource:view', 6, 'ClusterOutlined'),
    (4471, 4470, '新增资源', 3, '', 'production:resource:create', 1, ''),
    (4472, 4470, '编辑资源', 3, '', 'production:resource:update', 2, ''),
    (4473, 4470, '删除资源', 3, '', 'production:resource:delete', 3, ''),
    (4474, 4470, '资源排程', 3, '', 'production:resource:assign', 4, ''),
    (4475, 4470, '取消排程', 3, '', 'production:resource:unassign', 5, ''),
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
        ('roles', '0039_sales_return_menu_seed'),
    ]

    operations = [
        migrations.RunPython(seed_menus, unseed_menus),
    ]
