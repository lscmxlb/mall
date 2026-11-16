"""M3-3 三单匹配 / 批量发票 / 采购退货菜单种子。"""
from django.conf import settings
from django.db import migrations

MENUS = [
    # (id, parent_id, name, menu_type, route, permission_key, sort_order, icon)
    (4350, 4300, '采购发票匹配', 2, '/procurement/invoice-match', 'procurement:match:view', 5, 'AuditOutlined'),
    (4351, 4350, '执行匹配', 3, '', 'procurement:match:run', 1, ''),
    (4360, 4300, '批量发票', 2, '/procurement/invoice-batches', 'procurement:batch:view', 6, 'ProfileOutlined'),
    (4361, 4360, '新建批次', 3, '', 'procurement:batch:create', 1, ''),
    (4362, 4360, '批次过账', 3, '', 'procurement:batch:complete', 2, ''),
    (4363, 4360, '删除批次', 3, '', 'procurement:batch:delete', 3, ''),
    (4370, 4300, '采购退货', 2, '/procurement/returns', 'procurement:return:view', 7, 'RollbackOutlined'),
    (4371, 4370, '发起退货', 3, '', 'procurement:return:create', 1, ''),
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
        ('roles', '0032_procurement_menu_seed'),
    ]

    operations = [
        migrations.RunPython(seed_menus, unseed_menus),
    ]
