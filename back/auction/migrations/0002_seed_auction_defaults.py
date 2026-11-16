"""M4-11 竞价拍卖：编号规则 + 菜单。"""
from django.conf import settings
from django.db import migrations

NUMBER_RULES = [
    ('auction_topic', '拍卖场次编号', 'AT', '%Y%m', 4),
    ('auction_offer', '拍品编号', 'AO', '%Y%m', 4),
]

MENUS = [
    (5600, None, '竞价拍卖', 1, '', None, 25, 'GoldOutlined'),
    (5610, 5600, '拍卖场次', 2, '/auction/topics', 'auction:topic:view', 1,
     'ShoppingOutlined'),
    (5611, 5610, '维护场次/拍品', 3, '', 'auction:topic:manage', 1, ''),
    (5612, 5610, '结标', 3, '', 'auction:topic:settle', 2, ''),
    (5613, 5610, '出价', 3, '', 'auction:bid:create', 3, ''),
    (5620, 5600, '买卖方', 2, '/auction/parties', 'auction:party:view', 2,
     'TeamOutlined'),
    (5621, 5620, '维护买卖方', 3, '', 'auction:party:manage', 1, ''),
]

MENU_IDS = [row[0] for row in MENUS]


def seed(apps, schema_editor):
    NumberRule = apps.get_model('core', 'NumberRule')
    for biz_type, name, prefix, date_pattern, seq_length in NUMBER_RULES:
        NumberRule.objects.update_or_create(
            biz_type=biz_type,
            defaults={
                'name': name, 'prefix': prefix, 'date_pattern': date_pattern,
                'seq_length': seq_length, 'is_active': True,
            },
        )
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
        for menu_id in MENU_IDS:
            RoleMenu.objects.get_or_create(
                role=tenant_admin, menu_id=menu_id, defaults={'actions': []},
            )


def unseed(apps, schema_editor):
    NumberRule = apps.get_model('core', 'NumberRule')
    NumberRule.objects.filter(biz_type__in=[row[0] for row in NUMBER_RULES]).delete()
    if schema_editor.connection.alias == settings.CONTROL_DB_ALIAS:
        return
    Menu = apps.get_model('roles', 'Menu')
    Menu.objects.filter(id__in=MENU_IDS).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('auction', '0001_initial'),
        ('core', '0028_seed_request_number_rules'),
        ('roles', '0046_request_menu_seed'),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]
