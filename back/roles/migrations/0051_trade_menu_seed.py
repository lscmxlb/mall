"""M6-1 大宗交易 T1 菜单/按钮权限种子（合同台账、价格指数、协议价、授信额度）。"""
from django.conf import settings
from django.db import migrations

MENUS = [
    # (id, parent_id, name, menu_type, route, permission_key, sort_order, icon)
    (7000, None, '大宗交易', 1, '', None, 12, 'ContainerOutlined'),
    (7010, 7000, '合同台账', 2, '/trade/contracts', 'trade:contract:view', 1, 'FileTextOutlined'),
    (7011, 7010, '新建合同', 3, '', 'trade:contract:create', 1, ''),
    (7012, 7010, '编辑合同', 3, '', 'trade:contract:update', 2, ''),
    (7013, 7010, '删除合同', 3, '', 'trade:contract:delete', 3, ''),
    (7014, 7010, '合同状态', 3, '', 'trade:contract:status', 4, ''),
    (7015, 7010, '查看收付款', 3, '', 'trade:payment:view', 5, ''),
    (7016, 7010, '维护收付款', 3, '', 'trade:payment:manage', 6, ''),
    (7020, 7000, '价格指数', 2, '/trade/indexes', 'trade:index:view', 2, 'LineChartOutlined'),
    (7021, 7020, '维护指数与行情', 3, '', 'trade:index:manage', 1, ''),
    (7030, 7000, '客户协议价', 2, '/trade/agreements', 'trade:agreement:view', 3, 'TagsOutlined'),
    (7031, 7030, '维护协议价', 3, '', 'trade:agreement:manage', 1, ''),
    (7040, 7000, '授信额度', 2, '/trade/credit-limits', 'trade:credit:view', 4, 'SafetyCertificateOutlined'),
    (7041, 7040, '维护授信', 3, '', 'trade:credit:manage', 1, ''),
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
        ('roles', '0050_subscription_sla_menu_seed'),
    ]

    operations = [
        migrations.RunPython(seed_menus, unseed_menus),
    ]