"""M3 采购申请与询价菜单种子。"""
from django.conf import settings
from django.db import migrations

MENUS = [
    # (id, parent_id, name, menu_type, route, permission_key, sort_order, icon)
    (4330, 4300, '采购申请', 2, '/procurement/requisitions', 'procurement:requisition:view', 3, 'FileTextOutlined'),
    (4331, 4330, '新增申请', 3, '', 'procurement:requisition:create', 1, ''),
    (4332, 4330, '编辑申请', 3, '', 'procurement:requisition:update', 2, ''),
    (4333, 4330, '删除申请', 3, '', 'procurement:requisition:delete', 3, ''),
    (4334, 4330, '提交审批', 3, '', 'procurement:requisition:submit', 4, ''),
    (4335, 4330, '取消申请', 3, '', 'procurement:requisition:cancel', 5, ''),
    (4336, 4330, '转采购单', 3, '', 'procurement:requisition:convert', 6, ''),
    (4340, 4300, '询价单', 2, '/procurement/rfqs', 'procurement:rfq:view', 4, 'SolutionOutlined'),
    (4341, 4340, '新建询价', 3, '', 'procurement:rfq:create', 1, ''),
    (4342, 4340, '编辑询价', 3, '', 'procurement:rfq:update', 2, ''),
    (4343, 4340, '删除询价', 3, '', 'procurement:rfq:delete', 3, ''),
    (4344, 4340, '发出询价', 3, '', 'procurement:rfq:send', 4, ''),
    (4345, 4340, '录入报价', 3, '', 'procurement:rfq:respond', 5, ''),
    (4346, 4340, '授标', 3, '', 'procurement:rfq:award', 6, ''),
    (4347, 4340, '转采购单', 3, '', 'procurement:rfq:convert', 7, ''),
    (4348, 4340, '取消询价', 3, '', 'procurement:rfq:cancel', 8, ''),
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
        ('roles', '0031_pricing_menu_seed'),
    ]

    operations = [
        migrations.RunPython(seed_menus, unseed_menus),
    ]
