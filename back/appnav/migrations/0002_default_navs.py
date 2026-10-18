from django.db import migrations


TABBAR = [
    ('首页', '🏠', '🏠', '/pages/index/index', 0),
    ('分类', '🗂️', '🗂️', '/pages/category/index', 1),
    ('购物车', '🛒', '🛒', '/pages/cart/index', 2),
    ('我的', '👤', '👤', '/pages/user/index', 3),
]

HOME = [
    ('全部商品', '📦', '/pages/product/list', 0),
    ('热门推荐', '🔥', '/pages/product/list?ordering=-sales', 1),
    ('新品上架', '🆕', '/pages/product/list?ordering=-id', 2),
    ('我的订单', '📋', '/pages/order/list', 3),
    ('购物车', '🛒', '/pages/cart/index', 4),
    ('收货地址', '📍', '/pages/address/list', 5),
    ('个人中心', '👤', '/pages/user/index', 6),
    ('全部分类', '🗂️', '/pages/category/index', 7),
]

CENTER = [
    ('我的订单', '📋', '/pages/order/list', 0, True),
    ('收货地址', '📍', '/pages/address/list', 1, True),
    ('购物车', '🛒', '/pages/cart/index', 2, False),
    ('全部分类', '🗂️', '/pages/category/index', 3, False),
]


def seed_default_navs(apps, schema_editor):
    AppTabbar = apps.get_model('appnav', 'AppTabbar')
    AppHomeNav = apps.get_model('appnav', 'AppHomeNav')
    AppCenterNav = apps.get_model('appnav', 'AppCenterNav')

    if not AppTabbar.objects.exists():
        for name, icon, active_icon, path, sort_order in TABBAR:
            AppTabbar.objects.create(
                name=name,
                icon=icon,
                active_icon=active_icon,
                target_type='page',
                target_path=path,
                sort_order=sort_order,
            )
    if not AppHomeNav.objects.exists():
        for name, icon, path, sort_order in HOME:
            AppHomeNav.objects.create(
                nav_name=name,
                icon=icon,
                target_type='page',
                target_path=path,
                sort_order=sort_order,
            )
    if not AppCenterNav.objects.exists():
        for name, icon, path, sort_order, need_login in CENTER:
            AppCenterNav.objects.create(
                nav_name=name,
                icon=icon,
                target_type='page',
                target_path=path,
                sort_order=sort_order,
                need_login=need_login,
            )


def unseed_default_navs(apps, schema_editor):
    apps.get_model('appnav', 'AppTabbar').objects.all().delete()
    apps.get_model('appnav', 'AppHomeNav').objects.all().delete()
    apps.get_model('appnav', 'AppCenterNav').objects.all().delete()


class Migration(migrations.Migration):

    dependencies = [
        ('appnav', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(seed_default_navs, unseed_default_navs),
    ]
