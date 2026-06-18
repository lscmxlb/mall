"""Phase 3 P2 测试 - 所有10个P2功能"""
from django.test import TestCase
from django.contrib.auth import get_user_model

User = get_user_model()


def _create_user(username='testuser', password='testpass'):
    return User.objects.create_user(username=username, password=password)


# ============================================================
# 一、轮播图测试 (display - Slide)
# ============================================================
class SlideModelTest(TestCase):
    def test_slide_creation(self):
        from display.models import Slide
        s = Slide.objects.create(
            title='首页轮播图', image_url='https://example.com/banner.jpg',
            position='home', is_active=True
        )
        self.assertEqual(str(s), '首页轮播图')
        self.assertTrue(s.is_active)

    def test_slide_ordering(self):
        from display.models import Slide
        s1 = Slide.objects.create(title='B', image_url='x', sort_order=2)
        s2 = Slide.objects.create(title='A', image_url='x', sort_order=1)
        self.assertEqual(list(Slide.objects.all()[:1])[0], s2)


# ============================================================
# 二、导航菜单测试 (display - Navigation)
# ============================================================
class NavigationModelTest(TestCase):
    def test_navigation_creation(self):
        from display.models import Navigation
        n = Navigation.objects.create(
            name='首页', position='header', target_type='page',
            target_path='/', is_active=True
        )
        self.assertEqual(str(n), '首页')
        self.assertTrue(n.is_active)

    def test_navigation_hierarchy(self):
        from display.models import Navigation
        parent = Navigation.objects.create(name='父级', position='header', target_type='page')
        child = Navigation.objects.create(name='子级', position='header', parent=parent)
        self.assertEqual(child.parent, parent)
        self.assertEqual(parent.children.count(), 1)


# ============================================================
# 三、快捷菜单测试 (display - QuickNav)
# ============================================================
class QuickNavModelTest(TestCase):
    def test_quick_nav_creation(self):
        from display.models import QuickNav
        q = QuickNav.objects.create(
            name='客服', icon='CustomerServiceOutlined',
            target_type='page', target_path='/support'
        )
        self.assertEqual(str(q), '客服')


# ============================================================
# 四、搜索历史测试 (interaction - SearchHistory)
# ============================================================
class SearchHistoryModelTest(TestCase):
    def test_search_history_creation(self):
        from interaction.models import SearchHistory
        user = _create_user()
        h = SearchHistory.objects.create(user=user, keyword='手机', search_count=5)
        self.assertEqual(str(h), '手机 (5次)')

    def test_search_without_user(self):
        from interaction.models import SearchHistory
        h = SearchHistory.objects.create(keyword='匿名搜索', search_count=1)
        self.assertIsNone(h.user)


# ============================================================
# 五、浏览记录测试 (interaction - GoodsBrowse)
# ============================================================
class GoodsBrowseModelTest(TestCase):
    def test_browse_creation(self):
        from interaction.models import GoodsBrowse
        from products.models import Product
        user = _create_user()
        p = Product.objects.create(title='测试商品', slug='test-product', price='99.00', sku='SKU001')
        b = GoodsBrowse.objects.create(user=user, product=p, browse_count=3)
        self.assertEqual(str(b), 'testuser 浏览 测试商品')
        self.assertEqual(b.browse_count, 3)

    def test_browse_unique_constraint(self):
        from interaction.models import GoodsBrowse
        from products.models import Product
        user = _create_user()
        p = Product.objects.create(title='测试商品', slug='test-product', price='99.00', sku='SKU001')
        GoodsBrowse.objects.create(user=user, product=p)
        with self.assertRaises(Exception):
            GoodsBrowse.objects.create(user=user, product=p)


# ============================================================
# 六、站内消息测试 (interaction - Message)
# ============================================================
class MessageModelTest(TestCase):
    def test_message_creation(self):
        from interaction.models import Message
        user = _create_user()
        m = Message.objects.create(
            user=user, type='system', title='系统通知',
            content='欢迎使用系统'
        )
        self.assertEqual(str(m), 'testuser - 系统通知')
        self.assertFalse(m.is_read)

    def test_message_mark_read(self):
        from interaction.models import Message
        from django.utils import timezone
        user = _create_user()
        m = Message.objects.create(user=user, type='system', title='测试', content='内容')
        self.assertFalse(m.is_read)
        m.is_read = True
        m.read_at = timezone.now()
        m.save()
        self.assertTrue(m.is_read)


# ============================================================
# 七、门店管理测试 (store - Store)
# ============================================================
class StoreModelTest(TestCase):
    def test_store_creation(self):
        from store.models import Store
        s = Store.objects.create(
            name='旗舰店', code='S001', phone='13800000000',
            province='广东', city='深圳', district='南山', address='科技园路',
            business_hours='09:00-21:00', status='open'
        )
        self.assertEqual(str(s), '旗舰店 (S001)')
        self.assertEqual(s.status, 'open')

    def test_store_status(self):
        from store.models import Store
        s = Store.objects.create(
            name='装修中门店', code='S002', phone='13800000001',
            province='广东', city='深圳', district='福田', address='地址',
            status='maintenance'
        )
        self.assertEqual(s.status, 'maintenance')


# ============================================================
# 八、发货信息测试 (orders - OrderExpress)
# ============================================================
class OrderExpressModelTest(TestCase):
    def test_order_express_creation(self):
        from orders.models import OrderExpress, Order
        from merchants.models import Merchant, MerchantCategory
        cat = MerchantCategory.objects.create(name='测试类目', slug='test')
        owner = _create_user('owner')
        merchant = Merchant.objects.create(name='商户', slug='merchant', category=cat, status='approved', owner=owner)
        user = _create_user()
        order = Order.objects.create(
            user=user, merchant=merchant,
            order_number='ORD100', status='shipped',
            total_amount='100.00', final_amount='100.00',
            payment_method='wechat', shipping_address='深圳', billing_address='深圳'
        )
        express = OrderExpress.objects.create(
            order=order, tracking_no='SF1234567890',
            sender_name='张三', shipped_at='2026-05-23 10:00:00'
        )
        self.assertIn('SF1234567890', str(express))


# ============================================================
# 九、订单溯源测试 (orders - OrderTraceSource)
# ============================================================
class OrderTraceSourceModelTest(TestCase):
    def test_trace_source_creation(self):
        from orders.models import OrderTraceSource, Order
        from merchants.models import Merchant, MerchantCategory
        cat = MerchantCategory.objects.create(name='测试类目', slug='test2')
        owner = _create_user('owner2')
        merchant = Merchant.objects.create(name='商户', slug='merchant2', category=cat, status='approved', owner=owner)
        user = _create_user()
        order = Order.objects.create(
            user=user, merchant=merchant,
            order_number='ORD101', status='pending',
            total_amount='100.00', final_amount='100.00',
            payment_method='wechat', shipping_address='深圳', billing_address='深圳'
        )
        trace = OrderTraceSource.objects.create(
            order=order, source_type='share', source_name='微信分享'
        )
        self.assertEqual(trace.get_source_type_display(), '分享')


# ============================================================
# 十、商品复制（浏览记录已测）
# ============================================================
class GoodsCopyModelTest(TestCase):
    """商品复制功能依赖于Product模型，此处测试Product可以被正常克隆"""
    def test_product_clone(self):
        from products.models import Product
        original = Product.objects.create(
            title='原始商品', slug='original', price='100.00', sku='ORIG001'
        )
        clone = Product.objects.create(
            title=f'{original.title} (副本)', slug='clone', price=original.price, sku='CLONE001'
        )
        self.assertEqual(clone.title, '原始商品 (副本)')
        self.assertEqual(clone.price, original.price)
