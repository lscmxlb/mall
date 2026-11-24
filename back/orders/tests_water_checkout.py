"""P0 桶装水结算：试算配送/自提、押金、起送桶数与下单落库。"""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from listings.models import MallListing
from orders.models import Order
from orders.services import pay_order
from products.models import Product, Sku
from store.models import Store
from water.models import BucketDeposit, TicketAccount, WaterProductConfig
from water_delivery.models import DeliveryOrder
from water_orders.models import WaterOrderDetail
from warehouse.models import Warehouse
from warehouse.services import record_movement

User = get_user_model()

RECEIVER = {
    'name': '水测试', 'phone': '13800000000',
    'province': '浙江省', 'city': '杭州市', 'district': '西湖区', 'detail': '文一西路 1 号',
}


def _warehouse():
    wh = Warehouse.objects.filter(is_active=True).order_by('-is_default', 'id').first()
    if wh is None:
        wh = Warehouse.objects.create(code='WATER-CHECKOUT-WH', name='水结算测试仓', is_active=True)
    return wh


def _catalog(price='10.00', stock=100, **config):
    product = Product.objects.create(
        title='18.9L 桶装水', status='published', has_specs=False, material_type='finished',
    )
    sku = Sku.objects.create(
        product=product, code=f'WATER-{product.pk}-S1', price=Decimal(price), is_active=True,
    )
    MallListing.objects.filter(product=product).update(status='on_sale')
    if stock:
        record_movement(sku, _warehouse(), 'adjust', quantity=stock, remark='水结算测试期初')
    defaults = {
        'water_type': 2, 'buy_count': 10, 'give_buckets': 2, 'total_buckets': 12,
        'expire_days': 365, 'is_bucket_deposit': True, 'deposit_price': Decimal('30.00'),
        'delivery_fee': Decimal('5.00'), 'min_delivery_buckets': 0, 'allow_pickup': True,
    }
    defaults.update(config)
    cfg = WaterProductConfig.objects.create(product=product, **defaults)
    return product, sku, cfg


class WaterCheckoutTestBase(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='waterbuyer', password='test123')
        self.admin = User.objects.create_superuser(username='wateradmin', password='test123')
        self.client = APIClient()
        token, _ = Token.objects.get_or_create(user=self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')
        self.store = Store.objects.create(
            name='城东水站', code='WATER-ST-1', phone='057100000009',
            province='浙江省', city='杭州市', district='西湖区', address='文三路 1 号',
        )

    def _preview(self, product, **extra):
        payload = {
            'items': [{'product_id': product.pk, 'quantity': 1}],
            'delivery_type': 2,
        }
        payload.update(extra)
        return self.client.post('/api/orders/preview/', payload, format='json')

    def _create(self, product, **extra):
        payload = {
            'order_type': 'product',
            'payment_method': 'wechat',
            'items': [{'product_id': product.pk, 'quantity': 1}],
            'delivery_type': 2,
            'receiver': dict(RECEIVER),
        }
        payload.update(extra)
        return self.client.post('/api/orders/create/', payload, format='json')


class WaterPreviewTests(WaterCheckoutTestBase):
    def test_delivery_quote_includes_fee_and_full_deposit(self):
        product, _, _ = _catalog()
        res = self._preview(product)
        self.assertEqual(res.status_code, 200, res.data)
        self.assertTrue(res.data['water']['is_water'])
        self.assertEqual(res.data['water']['total_buckets'], 12)
        self.assertEqual(res.data['water']['needed_deposit_buckets'], 12)
        self.assertEqual(res.data['delivery_fee'], 5.0)
        self.assertEqual(res.data['deposit_amount'], 360.0)
        self.assertEqual(res.data['pay_amount'], 375.0)

    def test_deposit_count_is_clamped(self):
        product, _, _ = _catalog()
        res = self._preview(product, deposit_count=2)
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['water']['deposit_count'], 2)
        self.assertEqual(res.data['deposit_amount'], 60.0)
        self.assertEqual(res.data['pay_amount'], 75.0)

        res = self._preview(product, deposit_count=99)
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['water']['deposit_count'], 12)
        self.assertEqual(res.data['deposit_amount'], 360.0)

    def test_pickup_quote_has_no_fee_or_deposit(self):
        product, _, _ = _catalog()
        res = self._preview(product, delivery_type=1)
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['delivery_fee'], 0.0)
        self.assertEqual(res.data['deposit_amount'], 0.0)
        self.assertEqual(res.data['water']['deposit_count'], 0)
        self.assertEqual(res.data['pay_amount'], 10.0)

    def test_min_delivery_buckets_blocks_delivery_but_not_pickup(self):
        product, _, _ = _catalog(min_delivery_buckets=15)
        res = self._preview(product)
        self.assertEqual(res.status_code, 400)
        self.assertIn('15', res.data['errors'][0])

        res = self._preview(product, delivery_type=1)
        self.assertEqual(res.status_code, 200, res.data)

    def test_pickup_disabled_is_rejected(self):
        product, _, _ = _catalog(allow_pickup=False)
        res = self._preview(product, delivery_type=1)
        self.assertEqual(res.status_code, 400)
        self.assertIn('不支持网点自提', res.data['errors'][0])

    def test_invalid_delivery_type_returns_400(self):
        product, _, _ = _catalog()
        res = self._preview(product, delivery_type='abc')
        self.assertEqual(res.status_code, 400)
        self.assertIn('履约方式', res.data['errors'][0])

    def test_ordinary_product_has_no_water_quote(self):
        product = Product.objects.create(
            title='普通商品', status='published', has_specs=False, material_type='finished',
        )
        Sku.objects.create(product=product, code=f'PLAIN-{product.pk}', price=Decimal('8.00'))
        record_movement(
            product.skus.first(), _warehouse(), 'adjust', quantity=10, remark='普通商品期初',
        )
        MallListing.objects.filter(product=product).update(status='on_sale')
        res = self._preview(product)
        self.assertEqual(res.status_code, 200, res.data)
        self.assertFalse(res.data['water']['is_water'])
        self.assertEqual(res.data['pay_amount'], 8.0)


class WaterOrderCreateTests(WaterCheckoutTestBase):
    def test_delivery_order_persists_fees_and_water_detail(self):
        product, sku, _ = _catalog()
        res = self._create(product, deposit_count=2)
        self.assertEqual(res.status_code, 201, res.data)
        order = Order.objects.get(pk=res.data['id'])
        self.assertEqual(order.total_amount, Decimal('10.00'))
        self.assertEqual(order.delivery_fee, Decimal('5.00'))
        self.assertEqual(order.deposit_amount, Decimal('60.00'))
        self.assertEqual(order.final_amount, Decimal('75.00'))

        detail = WaterOrderDetail.objects.get(order=order)
        self.assertEqual(detail.product, product)
        self.assertEqual(detail.delivery_type, 2)
        self.assertEqual(detail.total_buckets, 12)
        self.assertEqual(detail.deposit_count, 2)
        self.assertEqual(detail.deposit_amount, Decimal('60.00'))
        self.assertEqual(detail.delivery_fee, Decimal('5.00'))
        self.assertEqual(detail.address_name, RECEIVER['name'])

    def test_pickup_order_uses_store_and_no_receiver(self):
        product, _, _ = _catalog()
        res = self._create(
            product, delivery_type=1, pickup_store_id=self.store.pk, deposit_count=2,
        )
        self.assertEqual(res.status_code, 201, res.data)
        order = Order.objects.get(pk=res.data['id'])
        self.assertEqual(order.delivery_fee, Decimal('0.00'))
        self.assertEqual(order.deposit_amount, Decimal('0.00'))
        self.assertEqual(order.final_amount, Decimal('10.00'))
        detail = WaterOrderDetail.objects.get(order=order)
        self.assertEqual(detail.delivery_type, 1)
        self.assertEqual(detail.store, self.store)
        self.assertEqual(detail.deposit_count, 0)

    def test_pickup_requires_open_pickup_store(self):
        product, _, _ = _catalog()
        self.store.status = 'closed'
        self.store.save(update_fields=['status'])
        res = self._create(
            product, delivery_type=1, pickup_store_id=self.store.pk,
        )
        self.assertEqual(res.status_code, 400)
        self.assertIn('自提网点', str(res.data))

    def test_paid_order_issues_tickets_deposit_and_delivery(self):
        product, _, _ = _catalog()
        res = self._create(product, deposit_count=2)
        self.assertEqual(res.status_code, 201, res.data)
        order = Order.objects.get(pk=res.data['id'])

        pay_order(order)

        account = TicketAccount.objects.get(user=self.user, product=product)
        self.assertEqual(account.total_buckets, 12)
        deposit = BucketDeposit.objects.get(user=self.user, order_id=order.pk)
        self.assertEqual(deposit.deposit_count, 2)
        self.assertEqual(deposit.deposit_amount, Decimal('60.00'))
        self.assertEqual(DeliveryOrder.objects.filter(order=order).count(), 1)

    def test_delivery_fee_product_does_not_issue_tickets(self):
        product, _, _ = _catalog(
            water_type=3, buy_count=0, give_buckets=0, total_buckets=0,
            delivery_fee=Decimal('5.00'), is_bucket_deposit=False,
        )
        res = self._create(product)
        self.assertEqual(res.status_code, 201, res.data)
        order = Order.objects.get(pk=res.data['id'])
        self.assertFalse(WaterOrderDetail.objects.filter(order=order).exists())

        pay_order(order)
        self.assertFalse(TicketAccount.objects.filter(user=self.user, product=product).exists())


class ProductWaterConfigTests(TestCase):
    def setUp(self):
        self.product, _, self.config = _catalog()
        self.anon = APIClient()
        self.staff = User.objects.create_superuser(username='staffwater', password='test123')
        self.staff_client = APIClient()
        token, _ = Token.objects.get_or_create(user=self.staff)
        self.staff_client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')

    def test_detail_contains_water_config(self):
        res = self.anon.get(f'/api/products/{self.product.pk}/')
        self.assertEqual(res.status_code, 200, res.data)
        payload = res.data['water_config']
        self.assertEqual(payload['water_type'], 2)
        self.assertEqual(payload['total_buckets'], 12)
        self.assertEqual(payload['deposit_price'], '30.00')

    def test_disabled_config_hidden_from_public_but_visible_to_staff(self):
        self.config.status = False
        self.config.save(update_fields=['status'])
        self.assertIsNone(self.anon.get(f'/api/products/{self.product.pk}/').data['water_config'])
        res = self.staff_client.get(f'/api/products/{self.product.pk}/')
        self.assertIsNotNone(res.data['water_config'])

    def test_list_filter_by_water_type(self):
        res = self.anon.get('/api/products/', {'water_type': 2})
        ids = [row['id'] for row in res.data['results']]
        self.assertIn(self.product.pk, ids)

        res = self.anon.get('/api/products/', {'water_type': 3})
        ids = [row['id'] for row in res.data['results']]
        self.assertNotIn(self.product.pk, ids)