"""M4-7 HR 菜单种子：职类 / 职位 / 任职 / 薪资项 / 薪资单。"""
from django.conf import settings
from django.db import migrations

MENUS = [
    (5200, None, 'HR 人力薪资', 1, '', None, 21, 'IdcardOutlined'),
    (5210, 5200, '职类', 2, '/hr/categories', 'hr:category:view', 1, 'ApartmentOutlined'),
    (5211, 5210, '维护职类', 3, '', 'hr:category:manage', 1, ''),
    (5220, 5200, '职位', 2, '/hr/jobs', 'hr:job:view', 2, 'SolutionOutlined'),
    (5221, 5220, '维护职位', 3, '', 'hr:job:manage', 1, ''),
    (5230, 5200, '任职', 2, '/hr/assignments', 'hr:assignment:view', 3, 'TeamOutlined'),
    (5231, 5230, '维护任职', 3, '', 'hr:assignment:manage', 1, ''),
    (5240, 5200, '薪资项', 2, '/hr/types', 'hr:type:view', 4, 'TagsOutlined'),
    (5241, 5240, '维护薪资项', 3, '', 'hr:type:manage', 1, ''),
    (5250, 5200, '薪资单', 2, '/hr/payrolls', 'hr:payroll:view', 5, 'MoneyCollectOutlined'),
    (5251, 5250, '生成薪资单', 3, '', 'hr:payroll:create', 1, ''),
    (5252, 5250, '完成/作废', 3, '', 'hr:payroll:complete', 2, ''),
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
        ('roles', '0044_crm_menu_seed'),
    ]

    operations = [
        migrations.RunPython(seed_menus, unseed_menus),
    ]
