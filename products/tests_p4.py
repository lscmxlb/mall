"""Phase 4 P4 测试 - P4高级电商功能"""
from django.test import TestCase
from django.contrib.auth import get_user_model
from django.utils import timezone
from datetime import timedelta

User = get_user_model()


def _create_user(username='testuser', password='testpass'):
    return User.objects.create_user(username=username, password=password)


# ============================================================
# 一、优惠券测试 (coupon - Coupon, CouponUser, CouponUsageLog)
# ============================================================
class CouponModelTest(TestCase):
    def test_coupon_creation(self):
        from coupon.models import Coupon
        c = Coupon.objects.create(
            name='满减100', code='SAVE100', type='discount', value='10.00',
            min_order_amount='50.00', total_count=1000, status='active',
            start_at=timezone.now() - timedelta(days=1),
            end_at=timezone.now() + timedelta(days=30),
        )
        self.assertEqual(str(c), '满减100 (SAVE100)')
        self.assertEqual(c.type, 'discount')

    def test_percentage_coupon(self):
        from coupon.models import Coupon
        c = Coupon.objects.create(
            name='8折券', code='DISCOUNT80', type='percentage', value='0.80',
            max_discount='50.00', status='active',
            start_at=timezone.now() - timedelta(days=1),
            end_at=timezone.now() + timedelta(days=30),
        )
        self.assertEqual(c.type, 'percentage')
        self.assertEqual(float(c.value), 0.80)

    def test_free_shipping_coupon(self):
        from coupon.models import Coupon
        c = Coupon.objects.create(
            name='包邮券', code='FREESHIP', type='free_shipping', value='0',
            status='active',
            start_at=timezone.now() - timedelta(days=1),
            end_at=timezone.now() + timedelta(days=30),
        )
        self.assertEqual(c.type, 'free_shipping')


class CouponUserModelTest(TestCase):
    def test_coupon_user_creation(self):
        from coupon.models import Coupon, CouponUser
        user = _create_user()
        coupon = Coupon.objects.create(
            name='测试券', code='TEST001', type='discount', value='5.00',
            status='active',
            start_at=timezone.now() - timedelta(days=1),
            end_at=timezone.now() + timedelta(days=30),
        )
        cu = CouponUser.objects.create(user=user, coupon=coupon, status='unused')
        self.assertIn('测试券', str(cu))
        self.assertEqual(cu.status, 'unused')


# ============================================================
# 二、友情链接测试 (link - Link)
# ============================================================
class LinkModelTest(TestCase):
    def test_link_creation(self):
        from link.models import Link
        l = Link.objects.create(
            name='GitHub', url='https://github.com', is_active=True, sort_order=1
        )
        self.assertEqual(str(l), 'GitHub')
        self.assertTrue(l.is_active)


# ============================================================
# 三、价格筛选测试 (screening - ScreeningPrice)
# ============================================================
class ScreeningPriceModelTest(TestCase):
    def test_screening_creation(self):
        from screening.models import ScreeningPrice
        s = ScreeningPrice.objects.create(
            label='0-50元', min_price=0, max_price=50, sort_order=1
        )
        self.assertEqual(str(s), '0-50元')

    def test_unlimited_max_price(self):
        from screening.models import ScreeningPrice
        s = ScreeningPrice.objects.create(
            label='500元以上', min_price=500, max_price=None, sort_order=5
        )
        self.assertIsNone(s.max_price)


# ============================================================
# 四、Product P4 字段测试
# ============================================================
class ProductP4FieldsTest(TestCase):
    def test_video_url_field(self):
        from products.models import Product
        p = Product.objects.create(
            title='视频商品', slug='video-product', price='99.00', sku='VID001',
            video_url='https://example.com/video.mp4',
            share_image_url='https://example.com/share.jpg',
        )
        self.assertEqual(p.video_url, 'https://example.com/video.mp4')

    def test_origin_manufacturer_fields(self):
        from products.models import Product
        p = Product.objects.create(
            title='药品商品', slug='drug-product', price='29.00', sku='DRUG001',
            origin='广东深圳', manufacturer='某某制药', approval_number='国药准字H123456',
            batch_number='BATCH20260523',
        )
        self.assertEqual(p.origin, '广东深圳')
        self.assertEqual(p.manufacturer, '某某制药')
        self.assertEqual(p.approval_number, '国药准字H123456')

    def test_inventory_deduct_at(self):
        from products.models import Product
        p = Product.objects.create(
            title='库存商品', slug='inv-product', price='19.00', sku='INV001',
            inventory_deduct_at='pay',
        )
        self.assertEqual(p.inventory_deduct_at, 'pay')
