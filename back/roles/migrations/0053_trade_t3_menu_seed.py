"""M6-3 大宗交易 T3 菜单/按钮权限种子（质检、结算、运费）。"""
from django.conf import settings
from django.db import migrations

MENUS = [
    # (id, parent_id, name, menu_type, route, permission_key, sort_order, icon)
    (7080, 7000, '质量管理', 2, '/trade/quality', 'trade:quality:view', 8, 'FileTextOutlined'),
    (7081, 7080, '维护质检标准', 3, '', 'trade:quality:manage', 1, ''),
    (7082, 7080, '维护质检单', 3, '', 'trade:quality:inspect', 2, ''),
    (7083, 7080, '确认质检', 3, '', 'trade:quality:confirm', 3, ''),
    (7090, 7000, '结算管理', 2, '/trade/settlements', 'trade:settlement:view', 9, 'AccountBookOutlined'),
    (7091, 7090, '新建结算', 3, '', 'trade:settlement:create', 1, ''),
    (7092, 7090, '确认结算', 3, '', 'trade:settlement:confirm', 2, ''),
    (7093, 7090, '结算开票', 3, '', 'trade:settlement:invoice', 3, ''),
    (7094, 7090, '收款/关闭', 3, '', 'trade:settlement:close', 4, ''),
    (7095, 7090, '作废结算', 3, '', 'trade:settlement:void', 5, ''),
    (7096, 7090, '维护运费结算', 3, '', 'trade:freight:manage', 6, ''),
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
        ('roles', '0052_trade_t2_menu_seed'),
    ]

    operations = [
        migrations.RunPython(seed_menus, unseed_menus),
    ]