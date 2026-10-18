"""删除未实现的 DIY 页面菜单（4010，高级工具下）。"""
from django.conf import settings
from django.db import migrations

REMOVED_MENU_IDS = [4010]


def remove_diy_menu(apps, schema_editor):
    if schema_editor.connection.alias == settings.CONTROL_DB_ALIAS:
        return
    Menu = apps.get_model('roles', 'Menu')
    RoleMenu = apps.get_model('roles', 'RoleMenu')
    RoleMenu.objects.filter(menu_id__in=REMOVED_MENU_IDS).delete()
    Menu.objects.filter(id__in=REMOVED_MENU_IDS).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('roles', '0012_group_system_menus'),
    ]

    operations = [
        migrations.RunPython(remove_diy_menu, migrations.RunPython.noop),
    ]
