"""系统设置归组：管理员管理/角色管理/工作流/操作日志 挂到系统设置（2）下。"""
from django.conf import settings
from django.db import migrations

# (菜单 id, 系统设置内排序)：管理员管理 → 角色管理 → 工作流 → 操作日志
MOVED = [
    (2010, 20),
    (20, 30),
    (3900, 40),
    (3800, 50),
]

# 还原为顶层及原排序（roles.0005 的顶层排序口径）
ORIGINAL = [
    (2010, 30),
    (20, 40),
    (3900, 220),
    (3800, 210),
]


def move_to_settings(apps, schema_editor):
    if schema_editor.connection.alias == settings.CONTROL_DB_ALIAS:
        return
    Menu = apps.get_model('roles', 'Menu')
    for menu_id, sort_order in MOVED:
        Menu.objects.filter(id=menu_id).update(parent_id=2, sort_order=sort_order)


def restore_top_level(apps, schema_editor):
    if schema_editor.connection.alias == settings.CONTROL_DB_ALIAS:
        return
    Menu = apps.get_model('roles', 'Menu')
    for menu_id, sort_order in ORIGINAL:
        Menu.objects.filter(id=menu_id).update(parent_id=None, sort_order=sort_order)


class Migration(migrations.Migration):

    dependencies = [
        ('roles', '0011_remove_legacy_menus'),
    ]

    operations = [
        migrations.RunPython(move_to_settings, restore_top_level),
    ]
