"""P3/P4/P5 测试数据种子脚本"""
import os, django, random
from datetime import datetime, timedelta
from decimal import Decimal

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'django_project.settings')
django.setup()

from django.contrib.auth import get_user_model
from django.utils import timezone
from django.db.models import Sum

User = get_user_model()

from products.models import Product
from orders.models import Order, OrderAftersale, Payment, OrderExpress
from merchants.models import Merchant

# ── 获取已有数据 ──
print('=== 准备数据 ===')
test_users = list(User.objects.filter(username__startswith='customer_'))
if not test_users:
    test_users = list(User.objects.filter(is_superuser=False)[:5])
admin = User.objects.filter(is_superuser=True).first() or User.objects.first()
products = list(Product.objects.all()[:10])
orders = list(Order.objects.all()[:10])
merchants = list(Merchant.objects.filter(status='approved')[:5])

print(f'  用户: {len(test_users)} 个')
print(f'  商品: {len(products)} 个')
print(f'  订单: {len(orders)} 个')
print(f'  商户: {len(merchants)} 个')

# ============================================================
# P3 - DIY页面
# ============================================================
print('\n--- P3: DIY页面 ---')
from diy.models import DiyPage

diy_pages = [
    ('home', '首页', 'home', [
        {'type': 'banner', 'config': {'images': ['banner1.jpg', 'banner2.jpg'], 'autoPlay': True}},
        {'type': 'product_list', 'config': {'title': '热销推荐', 'limit': 6, 'layout': 'grid'}},
        {'type': 'coupon_card', 'config': {'title': '限时优惠券', 'show_count': 3}},
    ]),
    ('promotion', '促销活动页', 'activity', [
        {'type': 'banner', 'config': {'images': ['promo_banner.jpg'], 'height': 300}},
        {'type': 'countdown', 'config': {'end_time': '2026-06-01T00:00:00Z', 'title': '限时抢购'}},
        {'type': 'product_list', 'config': {'title': '活动商品', 'limit': 12, 'layout': 'list'}},
    ]),
    ('about', '关于我们', 'custom', [
        {'type': 'text', 'config': {'content': '我们是一家专注于本地生活服务的平台', 'align': 'center'}},
        {'type': 'image', 'config': {'src': 'about_us.jpg', 'caption': '团队合影'}},
        {'type': 'contact', 'config': {'phone': '400-888-8888', 'email': 'contact@example.com'}},
    ]),
]

for code, name, ptype, components in diy_pages:
    p, created = DiyPage.objects.get_or_create(
        page_code=code,
        defaults={
            'name': name,
            'page_type': ptype,
            'components': components,
            'status': 'published',
        }
    )
    if created:
        print(f'  创建DIY页面: {p.name} [{p.page_code}]')

# ============================================================
# P3 - 表单设计器
# ============================================================
print('\n--- P3: 表单设计器 ---')
from form.models import FormInput

forms_data = [
    ('contact', '联系我们', [
        {'key': 'name', 'type': 'text', 'label': '姓名', 'required': True, 'placeholder': '请输入姓名'},
        {'key': 'email', 'type': 'email', 'label': '邮箱', 'required': True, 'placeholder': '请输入邮箱'},
        {'key': 'phone', 'type': 'tel', 'label': '电话', 'required': False, 'placeholder': '请输入手机号'},
        {'key': 'message', 'type': 'textarea', 'label': '留言', 'required': True, 'placeholder': '请输入留言内容'},
    ]),
    ('feedback', '意见反馈', [
        {'key': 'type', 'type': 'select', 'label': '反馈类型', 'required': True,
         'options': [{'label': '功能建议', 'value': 'feature'}, {'label': 'Bug反馈', 'value': 'bug'}]},
        {'key': 'content', 'type': 'textarea', 'label': '反馈内容', 'required': True, 'placeholder': '请详细描述您的意见'},
        {'key': 'contact', 'type': 'text', 'label': '联系方式', 'required': False, 'placeholder': '选填'},
    ]),
]

for code, name, fields in forms_data:
    f, created = FormInput.objects.get_or_create(
        form_code=code,
        defaults={
            'name': name,
            'form_type': 'custom',
            'description': f'{name}表单',
            'fields': fields,
            'status': 'active',
        }
    )
    if created:
        print(f'  创建表单: {f.name} [{f.form_code}]')

# ============================================================
# P3 - 插件市场
# ============================================================
print('\n--- P3: 插件市场 ---')
from plugins.models import Plugin

plugins_data = [
    ('sms-notify', '短信通知插件', '1.0.0', 'notification', '短信发送通知功能', 'installed', True),
    ('email-notify', '邮件通知插件', '1.0.0', 'notification', '邮件发送通知功能', 'installed', True),
    ('wechat-pay', '微信支付插件', '2.0.0', 'payment', '微信支付接入', 'installed', True),
    ('ali-pay', '支付宝插件', '2.0.0', 'payment', '支付宝支付接入', 'installed', False),
    ('oss-storage', '阿里云OSS存储', '1.0.0', 'storage', '阿里云对象存储服务', 'installed', False),
    ('seo-tool', 'SEO优化工具', '1.2.0', 'marketing', 'SEO自动优化功能', 'installed', True),
]

for code, name, version, ptype, desc, status, enabled in plugins_data:
    p, created = Plugin.objects.get_or_create(
        plugin_code=code,
        defaults={
            'name': name,
            'version': version,
            'plugin_type': ptype,
            'description': desc,
            'status': status,
        }
    )
    if created:
        print(f'  创建插件: {p.name} [{p.plugin_code}]')

# ============================================================
# P3 - APP导航
# ============================================================
print('\n--- P3: APP导航 ---')
from appnav.models import AppTabbar, AppHomeNav, AppCenterNav

tabbar_items = [
    ('home', '首页', '🏠', 'path', '/home', True, 1),
    ('category', '分类', '📋', 'path', '/category', True, 2),
    ('cart', '购物车', '🛒', 'path', '/cart', True, 3),
    ('user', '我的', '👤', 'path', '/user', True, 4),
]

for name, label, icon, ttype, target, active, sort in tabbar_items:
    t, created = AppTabbar.objects.get_or_create(
        name=name,
        defaults={
            'icon': icon,
            'target_type': ttype,
            'target_path': target,
            'is_active': active,
            'sort_order': sort,
        }
    )
    if created:
        print(f'  创建Tabbar: {t.name}')

home_navs = [
    ('热销', '🔥', 'path', '/hot', True, 1),
    ('新品', '✨', 'path', '/new', True, 2),
    ('优惠', '💰', 'path', '/coupon', True, 3),
    ('秒杀', '⚡', 'path', '/seckill', False, 4),
]

for name, icon, ttype, target, active, sort in home_navs:
    n, created = AppHomeNav.objects.get_or_create(
        nav_name=name,
        defaults={
            'icon': icon,
            'target_type': ttype,
            'target_path': target,
            'is_active': active,
            'sort_order': sort,
        }
    )
    if created:
        print(f'  创建HomeNav: {n.nav_name}')

center_navs = [
    ('我的订单', '📦', 'path', '/orders', True, 1, False),
    ('收货地址', '📍', 'path', '/address', True, 2, True),
    ('优惠券', '🎫', 'path', '/coupons', True, 3, True),
    ('积分商城', '💎', 'path', '/integral', True, 4, True),
    ('系统设置', '⚙️', 'path', '/settings', True, 5, False),
]

for name, icon, ttype, target, active, sort, need_login in center_navs:
    n, created = AppCenterNav.objects.get_or_create(
        nav_name=name,
        defaults={
            'icon': icon,
            'target_type': ttype,
            'target_path': target,
            'is_active': active,
            'sort_order': sort,
            'need_login': need_login,
        }
    )
    if created:
        print(f'  创建CenterNav: {n.nav_name}')

# ============================================================
# P3 - 多语言
# ============================================================
print('\n--- P3: 多语言 ---')
from users.models_p3 import Language, TranslationKey, Translation

languages = [
    ('zh-CN', '简体中文', True, True, 1),
    ('en-US', 'English (US)', False, True, 2),
    ('zh-TW', '繁體中文', False, True, 3),
    ('ja-JP', '日本語', False, False, 4),
]

for code, name, is_default, is_active, sort in languages:
    lang, created = Language.objects.get_or_create(
        code=code,
        defaults={
            'name': name,
            'is_default': is_default,
            'is_active': is_active,
            'sort_order': sort,
        }
    )
    if created:
        print(f'  创建语言: {lang.name} ({lang.code})')

translation_keys = [
    ('nav.home', '首页'),
    ('nav.products', '商品'),
    ('nav.cart', '购物车'),
    ('nav.orders', '订单'),
    ('nav.user', '我的'),
    ('nav.settings', '设置'),
    ('common.search', '搜索'),
    ('common.login', '登录'),
    ('common.register', '注册'),
    ('common.logout', '退出'),
    ('product.add_to_cart', '加入购物车'),
    ('product.buy_now', '立即购买'),
    ('product.out_of_stock', '已售罄'),
    ('order.confirm', '确认订单'),
    ('order.pay', '去支付'),
]

for key, zh_value in translation_keys:
    tk, created = TranslationKey.objects.get_or_create(key=key)
    if created:
        Translation.objects.create(
            key=tk,
            language=Language.objects.get(code='zh-CN'),
            value=zh_value,
        )
        print(f'  创建翻译key: {key}')

en_translations = {
    'nav.home': 'Home',
    'nav.products': 'Products',
    'nav.cart': 'Cart',
    'nav.orders': 'Orders',
    'nav.user': 'My Account',
    'nav.settings': 'Settings',
    'common.search': 'Search',
    'common.login': 'Login',
    'common.register': 'Register',
    'common.logout': 'Logout',
    'product.add_to_cart': 'Add to Cart',
    'product.buy_now': 'Buy Now',
    'product.out_of_stock': 'Out of Stock',
    'order.confirm': 'Confirm Order',
    'order.pay': 'Pay Now',
}

en_lang = Language.objects.get(code='en-US')
for key, en_value in en_translations.items():
    tk = TranslationKey.objects.get(key=key)
    Translation.objects.get_or_create(
        key=tk,
        language=en_lang,
        defaults={'value': en_value},
    )

# ============================================================
# P3 - 文件存储
# ============================================================
print('\n--- P3: 文件存储 ---')
from storage.models import File

file_data = [
    ('banner_01.jpg', 'banner/banner_01.jpg', 'local', 245760, 'image/jpeg', '/media/banner_01.jpg'),
    ('banner_02.jpg', 'banner/banner_02.jpg', 'local', 198400, 'image/jpeg', '/media/banner_02.jpg'),
    ('product_01.jpg', 'products/product_01.jpg', 'local', 102400, 'image/jpeg', '/media/product_01.jpg'),
    ('product_02.jpg', 'products/product_02.jpg', 'local', 95232, 'image/jpeg', '/media/product_02.jpg'),
    ('default_avatar.png', 'avatars/default.png', 'local', 8192, 'image/png', '/media/default_avatar.png'),
    ('user_guide.pdf', 'docs/user_guide.pdf', 'local', 524288, 'application/pdf', '/media/user_guide.pdf'),
]

for name, path, stype, size, mime, url in file_data:
    f, created = File.objects.get_or_create(
        name=name,
        defaults={
            'original_name': name,
            'storage_type': stype,
            'file_path': path,
            'file_size': size,
            'mime_type': mime,
            'url': url,
        }
    )
    if created:
        print(f'  创建文件记录: {f.name} ({f.file_size} bytes)')

# ============================================================
# P4 - 优惠券
# ============================================================
print('\n--- P4: 优惠券 ---')
from coupon.models import Coupon, CouponUser, CouponUsageLog

coupons_data = [
    ('新人券', 'NEWUSER2026', 'discount', '10.00', 500, Decimal('100'), True),
    ('满减券50', 'SAVE50', 'discount', '50.00', 200, Decimal('300'), True),
    ('满减券100', 'SAVE100', 'discount', '100.00', 100, Decimal('500'), True),
    ('8折券', 'OFF20', 'percentage', '20.00', 300, Decimal('200'), True),
    ('满200减30', 'MINUS30', 'discount', '30.00', 150, Decimal('200'), True),
    ('包邮券', 'FREESHIP', 'free_shipping', '0', 1000, Decimal('0'), True),
    ('9折券', 'OFF10', 'percentage', '10.00', 500, Decimal('150'), True),
]

now = timezone.now()
for name, code, ctype, value, total, threshold, active in coupons_data:
    days = 30
    c, created = Coupon.objects.get_or_create(
        code=code,
        defaults={
            'name': name,
            'type': ctype,
            'value': value,
            'total_count': total,
            'used_count': random.randint(10, total // 3),
            'min_order_amount': threshold,
            'status': 'active' if active else 'inactive',
            'start_at': now - timedelta(days=days // 2),
            'end_at': now + timedelta(days=days // 2),
            'description': f'{name}',
        }
    )
    if created:
        print(f'  创建优惠券: {c.name} [{c.code}]')

# 发放部分优惠券给用户
for user in test_users[:3]:
    for coupon in Coupon.objects.filter(status='active')[:3]:
        cu, created = CouponUser.objects.get_or_create(
            user=user,
            coupon=coupon,
            defaults={
                'status': 'unused',
                'used_at': None,
                'created_at': timezone.now() - timedelta(days=random.randint(1, 15)),
            }
        )
        if created:
            print(f'  发放: {user.username} 获得 {coupon.name}')

# ============================================================
# P4 - 友情链接
# ============================================================
print('\n--- P4: 友情链接 ---')
from link.models import Link

links_data = [
    ('百度', 'https://www.baidu.com', 'https://www.baidu.com/favicon.ico', True, 1),
    ('Google', 'https://www.google.com', 'https://www.google.com/favicon.ico', True, 2),
    ('GitHub', 'https://github.com', 'https://github.com/favicon.ico', True, 3),
    ('Django', 'https://www.djangoproject.com', 'https://www.djangoproject.com/favicon.ico', True, 4),
    ('Ant Design', 'https://ant.design', 'https://ant.design/favicon.ico', False, 5),
    ('Vite', 'https://vitejs.dev', 'https://vitejs.dev/favicon.ico', True, 6),
]

for name, url, icon, active, sort in links_data:
    l, created = Link.objects.get_or_create(
        name=name,
        defaults={
            'url': url,
            'icon': icon,
            'is_active': active,
            'sort_order': sort,
            'description': f'{name}官网',
        }
    )
    if created:
        print(f'  创建友情链接: {l.name}')

# ============================================================
# P4 - 价格筛选
# ============================================================
print('\n--- P4: 价格筛选 ---')
from screening.models import ScreeningPrice

price_ranges = [
    ('0-50元', 0, 50, 1, True),
    ('50-100元', 50, 100, 2, True),
    ('100-200元', 100, 200, 3, True),
    ('200-500元', 200, 500, 4, True),
    ('500-1000元', 500, 1000, 5, True),
    ('1000元以上', 1000, None, 6, True),
]

for label, min_p, max_p, sort, active in price_ranges:
    p, created = ScreeningPrice.objects.get_or_create(
        label=label,
        defaults={
            'min_price': Decimal(str(min_p)) if min_p is not None else None,
            'max_price': Decimal(str(max_p)) if max_p is not None else None,
            'sort_order': sort,
            'is_active': active,
        }
    )
    if created:
        print(f'  创建价格区间: {p.label}')

# ============================================================
# P5 - 品牌
# ============================================================
print('\n--- P5: 品牌 ---')
from brand.models import Brand, BrandCategory

brand_cats = [
    ('电子产品', 'electronics'),
    ('服装', 'clothing'),
    ('食品', 'food'),
    ('家居', 'home'),
    ('运动', 'sports'),
]
for cat_name, slug in brand_cats:
    bc, created = BrandCategory.objects.get_or_create(
        slug=slug,
        defaults={'name': cat_name}
    )
    if created:
        print(f'  创建品牌分类: {bc.name}')

brands_data = [
    ('Apple', 'apple', '电子产品', '全球知名科技公司', 'US'),
    ('华为', 'huawei', '电子产品', '中国领先科技公司', 'CN'),
    ('小米', 'xiaomi', '电子产品', '智能手机和IoT设备', 'CN'),
    ('Nike', 'nike', '运动', '全球运动品牌巨头', 'US'),
    ('Adidas', 'adidas', '运动', '德国运动品牌', 'DE'),
    ('优衣库', 'uniqlo', '服装', '日本快时尚品牌', 'JP'),
    ('三只松鼠', 'three_squirrels', '食品', '中国坚果零食品牌', 'CN'),
    ('无印良品', 'muji', '家居', '日本生活方式品牌', 'JP'),
]

for name, slug, cat, desc, country in brands_data:
    bc = BrandCategory.objects.get(name=cat)
    b, created = Brand.objects.get_or_create(
        name=name,
        defaults={
            'slug': slug,
            'category': bc,
            'description': desc,
            'country': country,
            'logo': f'https://logo.example.com/{slug}.png',
            'website': f'https://www.{slug}.com',
            'is_active': True,
        }
    )
    if created:
        print(f'  创建品牌: {b.name}')

# ============================================================
# P5 - 仓库
# ============================================================
print('\n--- P5: 仓库 ---')
from warehouse.models import Warehouse

warehouses_data = [
    ('成都主仓', 'WH-CD-001', '四川省', '成都市', '龙泉驿区', '物流大道88号', 'main', '张三', '13800001001', True, True),
    ('北京分仓', 'WH-BJ-001', '北京市', '北京市', '大兴区', '物流园A区', 'branch', '李四', '13800001002', True, False),
    ('上海分仓', 'WH-SH-001', '上海市', '上海市', '嘉定区', '物流园B区', 'branch', '王五', '13800001003', True, False),
    ('广州分仓', 'WH-GZ-001', '广东省', '广州市', '白云区', '物流园C区', 'branch', '赵六', '13800001004', False, False),
]

for name, code, province, city, district, address, wh_type, contact, phone, active, is_default in warehouses_data:
    w, created = Warehouse.objects.get_or_create(
        code=code,
        defaults={
            'name': name,
            'type': wh_type,
            'province': province,
            'city': city,
            'district': district,
            'address': address,
            'contact': contact,
            'phone': phone,
            'is_active': active,
            'is_default': is_default,
        }
    )
    if created:
        print(f'  创建仓库: {w.name}')

# ============================================================
# P5 - 快递公司
# ============================================================
print('\n--- P5: 快递公司 ---')
from express.models import Express

express_data = [
    ('SF Express', '顺丰速运', 'https://www.sf-express.com', True, 1),
    ('ZTO', '中通快递', 'https://www.zto.com', True, 2),
    ('YTO', '圆通速递', 'https://www.yto.net.cn', True, 3),
    ('STO', '申通快递', 'https://www.sto.cn', True, 4),
    ('YUNDA', '韵达快递', 'https://www.yundaex.com', True, 5),
    ('JD', '京东物流', 'https://www.jdl.cn', True, 6),
    ('EMS', '中国邮政速递', 'https://www.ems.com.cn', True, 7),
]

for code, name, website, active, sort in express_data:
    e, created = Express.objects.get_or_create(
        code=code,
        defaults={
            'name': name,
            'logo': f'https://logo.example.com/express/{code}.png',
            'website': website,
            'tracking_url_template': f'https://track.example.com/{{tracking_no}}',
            'phone': '400-000-0000',
            'is_active': active,
            'sort_order': sort,
        }
    )
    if created:
        print(f'  创建快递公司: {e.name}')

# ============================================================
# P5 - 支付记录
# ============================================================
print('\n--- P5: 支付记录 ---')
from orders.models import Payment

completed_orders = list(Order.objects.filter(status__in=['confirmed', 'completed']))
payment_methods = ['wechat', 'alipay', 'balance', 'bank_transfer']

for order in completed_orders[:10]:
    p, created = Payment.objects.get_or_create(
        order=order,
        defaults={
            'amount': order.final_amount,
            'payment_method': random.choice(payment_methods),
            'transaction_id': f'TXN{order.id}{random.randint(1000, 9999)}',
            'status': 'success',
            'paid_at': order.created_at + timedelta(hours=random.randint(0, 24)),
        }
    )
    if created:
        print(f'  支付记录: 订单#{order.id} ¥{p.amount} [{p.payment_method}]')

# ============================================================
# P5 - 快递记录
# ============================================================
print('\n--- P5: 快递记录 ---')
from orders.models import OrderExpress

express_companies = list(Express.objects.all())
for order in orders[:8]:
    if OrderExpress.objects.filter(order=order).exists():
        continue
    if not express_companies:
        break
    ec = random.choice(express_companies)
    tracking_no = f'{ec.code}{random.randint(1000000000, 9999999999)}'
    OrderExpress.objects.create(
        order=order,
        express=ec,
        tracking_no=tracking_no,
        sender_name='仓库管理员',
        sender_phone='13800009999',
        shipped_at=order.created_at + timedelta(days=random.randint(1, 3)),
    )
    print(f'  快递记录: 订单#{order.id} [{ec.name}] {tracking_no}')

# ============================================================
# P5 - 积分日志
# ============================================================
print('\n--- P5: 积分日志 ---')
from users.models_p1 import UserIntegralLog, UserAddress

integral_sources = [
    ('register', '注册奖励', 100),
    ('signin', '签到奖励', 5),
    ('order', '订单奖励', 50),
    ('review', '评价奖励', 20),
]

for user in test_users:
    balance = 0
    for source, reason, base_amount in integral_sources:
        count = random.randint(1, 3)
        for _ in range(count):
            amount = base_amount + random.randint(-5, 20)
            if amount <= 0:
                amount = base_amount
            balance += amount
            created = timezone.now() - timedelta(days=random.randint(1, 60))
            UserIntegralLog.objects.create(
                user=user,
                type='earn',
                source=source,
                amount=amount,
                balance=balance,
                reason=reason,
                created_at=created,
            )
    print(f'  {user.username}: {UserIntegralLog.objects.filter(user=user).count()} 条, 余额={balance}')

# ============================================================
# P5 - 用户地址
# ============================================================
print('\n--- P5: 用户地址 ---')
address_data = [
    ('四川省', '成都市', '武侯区', '人民南路四段1号', '张三', '13800001001', True),
    ('四川省', '成都市', '锦江区', '春熙路100号', '张三', '13800001002', False),
    ('北京市', '北京市', '朝阳区', '建国路88号', '李四', '13900001001', True),
    ('上海市', '上海市', '浦东新区', '世纪大道1号', '王五', '13700001001', True),
    ('广东省', '广州市', '天河区', '天河路200号', '赵六', '13600001001', True),
    ('广东省', '深圳市', '南山区', '科技园南路1号', '孙七', '13500001001', True),
]

for i, (province, city, district, detail, name, phone, default) in enumerate(address_data):
    user = test_users[i % len(test_users)]
    ua, created = UserAddress.objects.get_or_create(
        user=user,
        name=name,
        phone=phone,
        defaults={
            'province': province,
            'city': city,
            'district': district,
            'detail': detail,
            'is_default': default,
            'is_active': True,
        }
    )
    if created:
        print(f'  创建地址: {user.username} - {city}{district}{detail}')

# ============================================================
# P5 - 售后服务
# ============================================================
print('\n--- P5: 售后服务 ---')
from orders.models import OrderAftersale

aftersale_reasons = ['商品质量问题', '尺码不合适', '与描述不符', '发错商品', '七天无理由']
aftersale_statuses = ['pending', 'approved', 'rejected', 'completed', 'cancelled']

refund_methods = ['original', 'balance', 'manual']
for order in orders[:5]:
    if OrderAftersale.objects.filter(order=order).exists():
        continue
    rm = random.choice(refund_methods)
    OrderAftersale.objects.create(
        order=order,
        user=order.user,
        type=random.choice(['only_refund', 'return_refund']),
        reason=random.choice(aftersale_reasons),
        status=random.choice(aftersale_statuses),
        amount=order.final_amount * Decimal('0.5'),
        images='',
        refund_method=rm,
        refund_method_text='',
    )
    print(f'  售后申请: 订单#{order.id}')

# ============================================================
# 汇总
# ============================================================
print('\n=== 数据汇总 ===')
print(f'DIY页面: {DiyPage.objects.count()}')
print(f'表单: {FormInput.objects.count()}')
print(f'插件: {Plugin.objects.count()}')
print(f'APP Tabbar: {AppTabbar.objects.count()}')
print(f'APP HomeNav: {AppHomeNav.objects.count()}')
print(f'APP CenterNav: {AppCenterNav.objects.count()}')
print(f'语言: {Language.objects.count()}')
print(f'翻译Keys: {TranslationKey.objects.count()}')
print(f'翻译记录: {Translation.objects.count()}')
print(f'文件: {File.objects.count()}')
print(f'品牌分类: {BrandCategory.objects.count()}')
print(f'品牌: {Brand.objects.count()}')
print(f'仓库: {Warehouse.objects.count()}')
print(f'快递公司: {Express.objects.count()}')
print(f'优惠券: {Coupon.objects.count()}')
print(f'用户优惠券: {CouponUser.objects.count()}')
print(f'友情链接: {Link.objects.count()}')
print(f'价格区间: {ScreeningPrice.objects.count()}')
print(f'支付记录: {Payment.objects.count()}')
print(f'快递记录: {OrderExpress.objects.count()}')
print(f'积分记录: {UserIntegralLog.objects.count()}')
print(f'用户地址: {UserAddress.objects.count()}')
print(f'售后申请: {OrderAftersale.objects.count()}')
print('\n✅ P3/P4/P5 测试数据插入完成!')
