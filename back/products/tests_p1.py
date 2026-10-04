"""Phase 2 P1 测试 - 所有13个P1功能"""
from django.test import TestCase
from django.contrib.auth import get_user_model

User = get_user_model()


def _create_user(username='testuser', password='testpass'):
    """Create user without 'name' field (Django default User model)."""
    return User.objects.create_user(username=username, password=password)


# ============================================================
# 一、品牌管理测试 (brand)
# ============================================================
class BrandModelTest(TestCase):
    def test_brand_creation(self):
        from brand.models import Brand, BrandCategory
        cat = BrandCategory.objects.create(name='国际品牌', slug='international')
        brand = Brand.objects.create(
            name='Apple', slug='apple', category=cat,
            country='美国', is_active=True
        )
        self.assertEqual(str(brand), 'Apple')
        self.assertTrue(brand.is_active)
        self.assertEqual(cat.brands.count(), 1)

    def test_brand_category_ordering(self):
        from brand.models import BrandCategory
        c1 = BrandCategory.objects.create(name='B', slug='b', sort_order=2)
        c2 = BrandCategory.objects.create(name='A', slug='a', sort_order=1)
        self.assertEqual(list(BrandCategory.objects.all()[:1])[0], c2)


# ============================================================
# 二、仓库管理测试 (warehouse)
# ============================================================
class WarehouseModelTest(TestCase):
    def test_warehouse_creation(self):
        from warehouse.models import Warehouse
        w = Warehouse.objects.create(
            name='主仓库', code='WH001', type='self',
            contact='张三', phone='13800000000',
            province='广东', city='深圳', district='南山', address='科技园',
            is_default=True
        )
        self.assertTrue(w.is_default)
        self.assertEqual(str(w), '主仓库 (WH001)')

    def test_warehouse_default_switch(self):
        from warehouse.models import Warehouse
        w1 = Warehouse.objects.create(
            name='仓库1', code='WH001', type='self',
            contact='A', phone='1', province='广东', city='深圳', district='南山', address='A'
        )
        w2 = Warehouse.objects.create(
            name='仓库2', code='WH002', type='self',
            contact='B', phone='2', province='广东', city='深圳', district='南山', address='B',
            is_default=True
        )
        w1.refresh_from_db()
        self.assertFalse(w1.is_default)
        self.assertTrue(w2.is_default)

    def test_warehouse_goods(self):
        from warehouse.models import Warehouse, WarehouseGoods
        from products.models import Product
        w = Warehouse.objects.create(
            name='仓库', code='WH001', type='self',
            contact='A', phone='1', province='广东', city='深圳', district='南山', address='A'
        )
        p = Product.objects.create(
            title='测试商品', slug='test-product'
        )
        wg = WarehouseGoods.objects.create(warehouse=w, product=p, quantity=100, min_quantity=10)
        self.assertEqual(str(wg), '仓库 - 测试商品 x 100')
        self.assertEqual(wg.quantity, 100)


# ============================================================
# 三、快递公司测试 (express)
# ============================================================
class ExpressModelTest(TestCase):
    def test_express_creation(self):
        from express.models import Express
        e = Express.objects.create(
            name='顺丰速运', code='SF', is_active=True
        )
        self.assertEqual(str(e), '顺丰速运 (SF)')
        self.assertTrue(e.is_active)


# ============================================================
# 四、通知日志测试 (notifications)
# ============================================================
class NotificationModelTest(TestCase):
    def test_sms_log_creation(self):
        from notifications.models import SMSLog
        log = SMSLog.objects.create(
            phone='13800000000', template='verify_code',
            content='您的验证码是123456', status='success'
        )
        self.assertEqual(str(log), '短信 13800000000 - 发送成功')

    def test_email_log_creation(self):
        from notifications.models import EmailLog
        log = EmailLog.objects.create(
            to_email='test@example.com', subject='测试邮件',
            content='邮件内容', status='success'
        )
        self.assertEqual(str(log), '邮件 test@example.com - 测试邮件')


# ============================================================
# 五、积分系统测试 (users - UserIntegralLog)
# ============================================================
class IntegralModelTest(TestCase):
    def test_integral_log_creation(self):
        from users.models_p1 import UserIntegralLog
        user = _create_user()
        log = UserIntegralLog.objects.create(
            user=user, type='earn', source='register',
            amount=100, balance=100, reason='注册奖励'
        )
        self.assertEqual(log.amount, 100)


# ============================================================
# 六、收货地址测试 (users - UserAddress)
# ============================================================
class AddressModelTest(TestCase):
    def test_address_creation(self):
        from users.models_p1 import UserAddress
        user = _create_user()
        addr = UserAddress.objects.create(
            user=user, name='张三', phone='13800000000',
            province='广东', city='深圳', district='南山', detail='科技园路1号',
            is_default=True
        )
        self.assertTrue(addr.is_default)
        self.assertEqual(str(addr), '广东深圳南山科技园路1号')

    def test_default_address_switch(self):
        from users.models_p1 import UserAddress
        user = _create_user()
        a1 = UserAddress.objects.create(
            user=user, name='A', phone='1',
            province='广东', city='深圳', district='南山', detail='地址A', is_default=True
        )
        a2 = UserAddress.objects.create(
            user=user, name='B', phone='2',
            province='广东', city='深圳', district='福田', detail='地址B', is_default=True
        )
        a1.refresh_from_db()
        self.assertFalse(a1.is_default)
        self.assertTrue(a2.is_default)


# ============================================================
# 七、多平台绑定测试 (users - UserPlatform)
# ============================================================
class PlatformModelTest(TestCase):
    def test_platform_binding(self):
        from users.models_p1 import UserPlatform
        user = _create_user()
        p = UserPlatform.objects.create(
            user=user, platform='wechat', openid='wx_123',
            nickname='微信用户'
        )
        self.assertTrue(p.is_bound)

    def test_platform_unique_constraint(self):
        from users.models_p1 import UserPlatform
        user = _create_user()
        UserPlatform.objects.create(user=user, platform='wechat', openid='wx_123')
        with self.assertRaises(Exception):
            UserPlatform.objects.create(user=user, platform='wechat', openid='wx_123')


# ============================================================
# 八、收藏记录测试 (products - GoodsFavor)
# ============================================================
class FavorModelTest(TestCase):
    def test_favor_creation(self):
        from products.models import GoodsFavor, Product
        user = _create_user()
        p = Product.objects.create(
            title='测试商品', slug='test-product'
        )
        f = GoodsFavor.objects.create(user=user, product=p)
        self.assertEqual(user.favors.count(), 1)

    def test_favor_unique_constraint(self):
        from products.models import GoodsFavor, Product
        user = _create_user()
        p = Product.objects.create(
            title='测试商品', slug='test-product'
        )
        GoodsFavor.objects.create(user=user, product=p)
        with self.assertRaises(Exception):
            GoodsFavor.objects.create(user=user, product=p)


# ============================================================
# 九、规格模板测试 (products - SpecTemplate)
# ============================================================
class SpecTemplateModelTest(TestCase):
    def test_spec_template_creation(self):
        from products.models import SpecTemplate
        t = SpecTemplate.objects.create(
            name='颜色规格', spec_type_name='颜色',
            spec_values='红色\n绿色\n蓝色'
        )
        self.assertEqual(str(t), '颜色规格')
        self.assertEqual(t.spec_values.split('\n'), ['红色', '绿色', '蓝色'])


# ============================================================
# 十、参数模板测试 (products - ParamsTemplate)
# ============================================================
class ParamsTemplateModelTest(TestCase):
    def test_params_template_creation(self):
        from products.models import ParamsTemplate
        t = ParamsTemplate.objects.create(
            name='手机参数',
            params=[{'name': '品牌', 'required': True}, {'name': '型号', 'required': True}]
        )
        self.assertEqual(str(t), '手机参数')
        self.assertEqual(len(t.params), 2)


# ============================================================
# 十一、全局配置测试 (batch - Config)
# ============================================================
class ConfigModelTest(TestCase):
    def test_config_creation(self):
        from batch.models import Config
        c = Config.objects.create(
            key='site_name', group='site', value='我的商城',
            value_type='string', is_public=True
        )
        self.assertIn('site_name', str(c))
        self.assertTrue(c.is_public)


# ============================================================
# 十二、库存流水测试 (warehouse - StockMovement)
# ============================================================
class StockMovementModelTest(TestCase):
    def test_stock_movement_via_service(self):
        from products.models import Product
        from products.services import ensure_default_sku
        from warehouse.models import StockMovement, Warehouse, WarehouseGoods
        from warehouse.services import record_movement
        p = Product.objects.create(
            title='测试商品', slug='test-product'
        )
        sku = ensure_default_sku(p, price='10.00')
        wh = Warehouse.objects.create(
            name='仓库', code='WH-T1', contact='A', phone='1',
            province='广东', city='深圳', district='南山', address='A'
        )
        mv = record_movement(sku=sku, warehouse=wh, biz_type='adjust', quantity=100, remark='采购入库')
        self.assertEqual(mv.after_quantity, 100)
        self.assertEqual(StockMovement.objects.filter(sku=sku).count(), 1)
        wg = WarehouseGoods.objects.get(sku=sku, warehouse=wh)
        self.assertEqual(wg.quantity, 100)


# ============================================================
# 十三、支付请求日志测试 (orders - PayRequestLog)
# ============================================================
class PayRequestLogModelTest(TestCase):
    def test_pay_request_log_creation(self):
        from orders.models import PayRequestLog, Order
        from merchants.models import Merchant, MerchantCategory
        cat = MerchantCategory.objects.create(name='测试类目', slug='test')
        owner = _create_user('owner1')
        merchant = Merchant.objects.create(
            name='测试商户', slug='test-merchant',
            category=cat, status='approved', owner=owner
        )
        user = _create_user()
        order = Order.objects.create(
            user=user, merchant=merchant,
            order_number='ORD001', status='pending',
            total_amount='100.00', final_amount='100.00',
            payment_method='wechat',
            shipping_address='深圳', billing_address='深圳'
        )
        log = PayRequestLog.objects.create(
            order=order, request_id='REQ001',
            payment_method='wechat', amount='100.00',
            status='success'
        )
        self.assertEqual(log.status, 'success')


# ============================================================
# 十四、订单详情/地址快照测试 (orders)
# ============================================================
class OrderSnapshotModelTest(TestCase):
    def test_order_detail_creation(self):
        from orders.models import OrderDetail, Order
        from merchants.models import Merchant, MerchantCategory
        cat = MerchantCategory.objects.create(name='测试类目', slug='test2')
        owner = _create_user('owner2')
        merchant = Merchant.objects.create(
            name='测试商户', slug='test-merchant2',
            category=cat, status='approved', owner=owner
        )
        user = _create_user()
        order = Order.objects.create(
            user=user, merchant=merchant,
            order_number='ORD002', status='pending',
            total_amount='100.00', final_amount='100.00',
            payment_method='wechat',
            shipping_address='深圳', billing_address='深圳'
        )
        detail = OrderDetail.objects.create(
            order=order, product_id=1, product_name='测试商品',
            unit_price='50.00', quantity=2, subtotal='100.00'
        )
        self.assertEqual(detail.quantity, 2)

    def test_order_address_creation(self):
        from orders.models import OrderAddress, Order
        from merchants.models import Merchant, MerchantCategory
        cat = MerchantCategory.objects.create(name='测试类目', slug='test3')
        owner = _create_user('owner3')
        merchant = Merchant.objects.create(
            name='测试商户', slug='test-merchant3',
            category=cat, status='approved', owner=owner
        )
        user = _create_user()
        order = Order.objects.create(
            user=user, merchant=merchant,
            order_number='ORD003', status='pending',
            total_amount='100.00', final_amount='100.00',
            payment_method='wechat',
            shipping_address='深圳', billing_address='深圳'
        )
        addr = OrderAddress.objects.create(
            order=order, name='张三', phone='13800000000',
            province='广东', city='深圳', district='南山', detail='科技园路1号'
        )
        self.assertEqual(addr.province, '广东')
