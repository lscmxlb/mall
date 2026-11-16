"""M3-6 销售员佣金菜单种子。"""
from django.conf import settings
from django.db import migrations

MENUS = [
    # (id, parent_id, name, menu_type, route, permission_key, sort_order, icon)
    (4850, 4800, '佣金规则', 2, '/sales/commission-rules', 'sales:commission_rule:view', 5, 'PercentageOutlined'),
    (4851, 4850, '新建规则', 3, '', 'sales:commission_rule:create', 1, ''),
    (4852, 4850, '编辑规则', 3, '', 'sales:commission_rule:update', 2, ''),
    (4853, 4850, '删除规则', 3, '', 'sales:commission_rule:delete', 3, ''),
    (4860, 4800, '佣金单', 2, '/sales/commission-runs', 'sales:commission_run:view', 6, 'AccountBookOutlined'),
    (4861, 4860, '新建佣金单', 3, '', 'sales:commission_run:create', 1, ''),
    (4862, 4860, '计算佣金', 3, '', 'sales:commission_run:calculate', 2, ''),
    (4863, 4860, '生成应付', 3, '', 'sales:commission_run:post', 3, ''),
    (4864, 4860, '取消佣金单', 3, '', 'sales:commission_run:cancel', 4, ''),
    (4865, 4860, '删除佣金单', 3, '', 'sales:commission_run:delete', 5, ''),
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
        ('roles', '0035_pos_menu_seed'),
    ]

    operations = [
        migrations.RunPython(seed_menus, unseed_menus),
    ]
