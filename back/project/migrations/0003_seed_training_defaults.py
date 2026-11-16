"""M4-12 培训：班次编号规则 + 菜单。"""
from django.conf import settings
from django.db import migrations

NUMBER_RULES = [
    ('training_class', '培训班次编号', 'TC', '%Y%m', 4),
]

MENUS = [
    (5700, None, '培训管理', 1, '', None, 26, 'ReadOutlined'),
    (5710, 5700, '培训课程', 2, '/training/courses', 'project:training:view', 1,
     'BookOutlined'),
    (5711, 5710, '维护课程/班次', 3, '', 'project:training:manage', 1, ''),
    (5712, 5710, '报名', 3, '', 'project:training:enroll', 2, ''),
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
        ('project', '0002_training_trainingclass_trainingenrollment'),
        ('core', '0028_seed_request_number_rules'),
        ('roles', '0046_request_menu_seed'),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]
