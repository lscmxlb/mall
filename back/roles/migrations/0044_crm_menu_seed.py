"""M4-6 CRM 菜单种子：线索 / 商机 / 活动 / 合同 / 阶段 / 来源。"""
from django.conf import settings
from django.db import migrations

MENUS = [
    (5100, None, 'CRM 客户关系', 1, '', None, 20, 'TeamOutlined'),
    (5110, 5100, '线索', 2, '/crm/leads', 'crm:lead:view', 1, 'UserAddOutlined'),
    (5111, 5110, '新增线索', 3, '', 'crm:lead:create', 1, ''),
    (5112, 5110, '编辑线索', 3, '', 'crm:lead:update', 2, ''),
    (5113, 5110, '删除线索', 3, '', 'crm:lead:delete', 3, ''),
    (5114, 5110, '资格确认', 3, '', 'crm:lead:qualify', 4, ''),
    (5115, 5110, '转商机', 3, '', 'crm:lead:convert', 5, ''),
    (5120, 5100, '商机', 2, '/crm/opportunities', 'crm:opportunity:view', 2, 'RiseOutlined'),
    (5121, 5120, '新增商机', 3, '', 'crm:opportunity:create', 1, ''),
    (5122, 5120, '编辑商机', 3, '', 'crm:opportunity:update', 2, ''),
    (5123, 5120, '删除商机', 3, '', 'crm:opportunity:delete', 3, ''),
    (5124, 5120, '阶段推进', 3, '', 'crm:opportunity:advance', 4, ''),
    (5125, 5120, '转报价', 3, '', 'crm:opportunity:quote', 5, ''),
    (5126, 5120, '转合同', 3, '', 'crm:opportunity:contract', 6, ''),
    (5130, 5100, '跟进活动', 2, '/crm/activities', 'crm:activity:view', 3, 'ScheduleOutlined'),
    (5131, 5130, '维护活动', 3, '', 'crm:activity:manage', 1, ''),
    (5140, 5100, '合同', 2, '/crm/contracts', 'crm:contract:view', 4, 'FileTextOutlined'),
    (5141, 5140, '新增合同', 3, '', 'crm:contract:create', 1, ''),
    (5142, 5140, '编辑合同', 3, '', 'crm:contract:update', 2, ''),
    (5143, 5140, '删除合同', 3, '', 'crm:contract:delete', 3, ''),
    (5150, 5100, '销售阶段', 2, '/crm/stages', 'crm:stage:view', 5, 'BarsOutlined'),
    (5151, 5150, '维护阶段', 3, '', 'crm:stage:manage', 1, ''),
    (5160, 5100, '线索来源', 2, '/crm/sources', 'crm:source:view', 6, 'ShareAltOutlined'),
    (5161, 5160, '维护来源', 3, '', 'crm:source:manage', 1, ''),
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
        ('roles', '0043_print_menu_seed'),
    ]

    operations = [
        migrations.RunPython(seed_menus, unseed_menus),
    ]
