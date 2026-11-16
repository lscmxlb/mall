"""M4-10 知识库：编号规则 + 分类/菜单。"""
from django.conf import settings
from django.db import migrations

NUMBER_RULES = [
    ('knowledge_entry', '知识条目编号', 'KN', '%Y%m', 4),
]

CATEGORIES = [
    ('FAQ', '常见问题', 10),
    ('HOWTO', '操作指引', 20),
    ('POLICY', '制度规范', 30),
]

MENUS = [
    (5500, None, '知识库', 1, '', None, 24, 'BookOutlined'),
    (5510, 5500, '知识条目', 2, '/knowledge/entries', 'knowledge:entry:view', 1,
     'FileTextOutlined'),
    (5511, 5510, '维护条目', 3, '', 'knowledge:entry:manage', 1, ''),
    (5512, 5510, '发布/归档', 3, '', 'knowledge:entry:publish', 2, ''),
    (5520, 5500, '知识分类', 2, '/knowledge/categories', 'knowledge:category:view', 2,
     'BarsOutlined'),
    (5521, 5520, '维护分类', 3, '', 'knowledge:category:manage', 1, ''),
    (5530, 5500, '检索配置', 2, '/knowledge/config', 'knowledge:config:view', 3,
     'SettingOutlined'),
    (5531, 5530, '维护同义词/停用词', 3, '', 'knowledge:config:manage', 1, ''),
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

    KnowledgeCategory = apps.get_model('knowledge', 'KnowledgeCategory')
    for code, name, sort_order in CATEGORIES:
        KnowledgeCategory.objects.update_or_create(
            code=code,
            defaults={'name': name, 'sort_order': sort_order, 'is_active': True},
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
    KnowledgeCategory = apps.get_model('knowledge', 'KnowledgeCategory')
    KnowledgeCategory.objects.filter(code__in=[row[0] for row in CATEGORIES]).delete()
    if schema_editor.connection.alias == settings.CONTROL_DB_ALIAS:
        return
    Menu = apps.get_model('roles', 'Menu')
    Menu.objects.filter(id__in=MENU_IDS).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('knowledge', '0001_initial'),
        ('core', '0028_seed_request_number_rules'),
        ('roles', '0046_request_menu_seed'),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]
