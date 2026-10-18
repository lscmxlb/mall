"""删除已被 SaaS 新功能取代的遗留后台菜单（全局配置/缓存/定时任务/商品筛选/失效商品/积分抵扣/用户注销）。"""
from django.conf import settings
from django.db import migrations

# 2110 全局配置、2120 缓存管理、2130 定时任务、4220 商品筛选、4230 失效商品、
# 4240 积分抵扣、4250 用户注销。系统配置(2100)与数据统计(4210)保留。
REMOVED_MENU_IDS = [2110, 2120, 2130, 4220, 4230, 4240, 4250]


def remove_legacy_menus(apps, schema_editor):
    if schema_editor.connection.alias == settings.CONTROL_DB_ALIAS:
        return
    Menu = apps.get_model('roles', 'Menu')
    RoleMenu = apps.get_model('roles', 'RoleMenu')
    RoleMenu.objects.filter(menu_id__in=REMOVED_MENU_IDS).delete()
    Menu.objects.filter(id__in=REMOVED_MENU_IDS).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('roles', '0010_p4_media_douyin_menu_seed'),
    ]

    operations = [
        migrations.RunPython(remove_legacy_menus, migrations.RunPython.noop),
    ]
