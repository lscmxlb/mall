"""M4-9 绩效与 SLA：默认 SLA 标准 + 编号规则 + 菜单。"""
from django.conf import settings
from django.db import migrations

NUMBER_RULES = [
    ('perf_report', '绩效报表编号', 'PFR', '%Y%m', 4),
]

CRITERIA = [
    ('STANDARD', '标准服务', 8, 48, 95),
    ('URGENT', '紧急服务', 2, 8, 98),
]

MENUS = [
    (5400, None, '绩效管理', 1, '', None, 23, 'RiseOutlined'),
    (5410, 5400, '指标与目标', 2, '/performance/measures', 'perf:measure:view', 1,
     'LineChartOutlined'),
    (5411, 5410, '维护指标', 3, '', 'perf:measure:manage', 1, ''),
    (5412, 5410, '维护目标', 3, '', 'perf:goal:manage', 2, ''),
    (5420, 5400, '绩效报表', 2, '/performance/reports', 'perf:report:view', 2,
     'FileTextOutlined'),
    (5421, 5420, '生成报表', 3, '', 'perf:report:manage', 1, ''),
    (5430, 5400, 'SLA 度量', 2, '/performance/sla', 'perf:sla:view', 3,
     'FieldTimeOutlined'),
    (5431, 5430, '维护 SLA', 3, '', 'perf:sla:manage', 1, ''),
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

    SLACriteria = apps.get_model('performance', 'SLACriteria')
    for code, name, response_hours, resolve_hours, target_percent in CRITERIA:
        SLACriteria.objects.update_or_create(
            code=code,
            defaults={
                'name': name, 'response_hours': response_hours,
                'resolve_hours': resolve_hours, 'target_percent': target_percent,
                'is_active': True,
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
    SLACriteria = apps.get_model('performance', 'SLACriteria')
    SLACriteria.objects.filter(code__in=[row[0] for row in CRITERIA]).delete()
    if schema_editor.connection.alias == settings.CONTROL_DB_ALIAS:
        return
    Menu = apps.get_model('roles', 'Menu')
    Menu.objects.filter(id__in=MENU_IDS).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('performance', '0001_initial'),
        ('core', '0028_seed_request_number_rules'),
        ('roles', '0046_request_menu_seed'),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]
