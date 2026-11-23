"""HR 考勤与个税菜单种子：班次/排班/打卡/汇总/请假/加班/个税档案。"""
from django.conf import settings
from django.db import migrations

MENUS = [
    (5260, 5200, '考勤管理', 1, '', None, 6, 'ClockCircleOutlined'),
    (5261, 5260, '班次与规则', 2, '/hr/shifts', 'hr:attendance:view', 1, 'CalendarOutlined'),
    (5262, 5260, '排班', 2, '/hr/schedule', 'hr:schedule:view', 2, 'ScheduleOutlined'),
    (5263, 5260, '打卡记录', 2, '/hr/attendance', 'hr:attendance_record:view', 3, 'FieldTimeOutlined'),
    (5264, 5260, '月度汇总', 2, '/hr/summary', 'hr:attendance_summary:view', 4, 'TableOutlined'),
    (5265, 5260, '维护考勤', 3, '', 'hr:attendance:manage', 5, ''),
    (5270, 5200, '请假与加班', 1, '', None, 7, 'ExceptionOutlined'),
    (5271, 5270, '请假申请', 2, '/hr/leave', 'hr:leave:view', 1, 'FileTextOutlined'),
    (5272, 5270, '加班申请', 2, '/hr/overtime', 'hr:overtime:view', 2, 'RiseOutlined'),
    (5273, 5270, '维护请假', 3, '', 'hr:leave:manage', 3, ''),
    (5274, 5270, '维护加班', 3, '', 'hr:overtime:manage', 4, ''),
    (5275, 5270, '审批请假', 3, '', 'hr:leave:approve', 5, ''),
    (5276, 5270, '审批加班', 3, '', 'hr:overtime:approve', 6, ''),
    (5280, 5200, '个税专项扣除', 2, '/hr/tax', 'hr:tax:view', 8, 'WalletOutlined'),
    (5281, 5280, '维护个税档案', 3, '', 'hr:tax:manage', 1, ''),
]

MENU_IDS = [row[0] for row in MENUS]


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
        for menu_id in MENU_IDS:
            RoleMenu.objects.get_or_create(
                role=tenant_admin, menu_id=menu_id, defaults={'actions': []},
            )


def unseed_menus(apps, schema_editor):
    if schema_editor.connection.alias == settings.CONTROL_DB_ALIAS:
        return
    Menu = apps.get_model('roles', 'Menu')
    Menu.objects.filter(id__in=MENU_IDS).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('roles', '0056_water_menu_seed'),
    ]

    operations = [
        migrations.RunPython(seed_menus, unseed_menus),
    ]