"""D16 线下门店渠道：门店 listing → 门店自提订单 → 备货/核销 全流程测试。"""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from listings.models import StoreListing
from orders.models import Order, StoreOrder
from orders.services import cancel_order, pay_order
from products.models import Product, Sku
from store.models import Store
from warehouse.models import StockMovement, Warehouse
from warehouse.services import record_movement

User = get_user_model()


def _warehouse():
    wh = Warehouse.objects.filter(is_active=True).order_by('-is_default', 'id').first()
    if wh is None:
        wh = Warehouse.objects.create(code='STORE-WH', name='门店测试仓', is_active=True)
    return wh


def _product(title, price='20.00', stock=50):
    product = Product.objects.create(
        title=title, status='published', has_specs=False, material_type='finished',
    )
    sku = Sku.objects.create(
        product=product, code=f'STORE-{product.pk}-S1',
        price=Decimal(price), is_active=True,
    )
    record_movement(sku, _warehouse(), 'adjust', quantity=stock, remark='门店测试期初')
    return product, sku


def _store(**kwargs):
    defaults = dict(
        name='深圳南山自提店', code='SZ-NS-001', phone='0755-88880000',
        province='广东省', city='深圳市', district='南山区',
        address='科技园路 1 号', business_hours='09:00-21:00',
        status='open', is_pickup_point=True,
    )
    defaults.update(kwargs)
    return Store.objects.create(**defaults)


class StoreChannelBase(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='storebuyer', password='test123')
        self.admin = User.objects.create_superuser(
            username='storeadmin', password='test123', email='admin@example.com',
        )
        self.store = _store()
        self.product, self.sku = _product('门店自提商品')
        self.public_client = APIClient()
        self.client = APIClient()
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {Token.objects.create(user=self.user).key}')
        self.admin_client = APIClient()
        self.admin_client.credentials(
            HTTP_AUTHORIZATION=f'Token {Token.objects.create(user=self.admin).key}',
        )

    def _toggle(self, status='on_sale'):
        return self.admin_client.post(
            f'/api/store/admin/{self.store.pk}/listings/toggle/',
            {'product_id': self.product.pk, 'status': status}, format='json',
        )

    def _create_payload(self, **overrides):
        payload = {
            'channel_code': 'store',
            'store_id': self.store.pk,
            'order_type': 'product',
            'payment_method': 'wechat',
            'contact_name': '李四',
            'contact_phone': '13800001111',
            'pickup_remark': '傍晚来取',
            'items': [{'product_id': self.product.pk, 'sku_id': self.sku.pk, 'quantity': 2}],
        }
        payload.update(overrides)
        return payload

    def _create_order(self, **overrides):
        self._toggle('on_sale')
        response = self.client.post(
            '/api/orders/create/', self._create_payload(**overrides), format='json',
        )
        self.assertEqual(response.status_code, 201, response.data)
        return Order.objects.get(pk=response.data['id'])


class StoreListingTest(StoreChannelBase):
    def test_public_store_list(self):
        _store(name='停业店', code='SZ-NS-099', status='closed')
        response = self.public_client.get('/api/store/list/')
        self.assertEqual(response.status_code, 200)
        names = [row['name'] for row in response.data['results']]
        self.assertIn(self.store.name, names)
        self.assertNotIn('停业店', names)

    def test_default_listing_off_sale_and_hidden_from_public(self):
        self.assertFalse(
            StoreListing.objects.filter(store=self.store, product=self.product).exists(),
        )

        response = self.public_client.get(f'/api/store/{self.store.pk}/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['products'], [])

    def test_toggle_on_sale_and_public_products(self):
        response = self._toggle('on_sale')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['status'], 'on_sale')

        response = self.public_client.get(f'/api/store/{self.store.pk}/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data['products']), 1)
        row = response.data['products'][0]
        self.assertEqual(row['product_id'], self.product.pk)
        self.assertEqual(row['listing_status'], 'on_sale')
        self.assertEqual(row['skus'][0]['stock'], 50)

        # 门店商品详情
        response = self.public_client.get(
            f'/api/store/{self.store.pk}/products/{self.product.pk}/',
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['product']['id'], self.product.pk)

    def test_unpublished_product_cannot_be_listed(self):
        self.product.status = 'draft'
        self.product.save()
        response = self._toggle('on_sale')
        self.assertEqual(response.status_code, 400)
        self.assertIn('未发布', response.data['error'])

    def test_closed_store_rejected(self):
        other = _store(name='停业店', code='SZ-NS-002', status='closed')
        response = self.public_client.get(f'/api/store/{other.pk}/')
        self.assertEqual(response.status_code, 404)
        self._toggle('on_sale')
        response = self.client.post(
            '/api/orders/create/',
            self._create_payload(store_id=other.pk), format='json',
        )
        self.assertEqual(response.status_code, 400)


class StoreOrderFlowTest(StoreChannelBase):
    def test_create_store_order(self):
        order = self._create_order()
        self.assertEqual(order.channel.code, 'store')
        self.assertFalse(hasattr(order, 'mall'))

        ext = StoreOrder.objects.get(order=order)
        self.assertEqual(ext.store_id, self.store.pk)
        self.assertEqual(ext.contact_name, '李四')
        self.assertEqual(ext.pickup_status, 'pending')
        self.assertEqual(len(ext.pickup_code), 6)
        self.assertEqual(order.final_amount, Decimal('40.00'))

        # 下单锁定库存
        self.assertEqual(
            StockMovement.objects.filter(
                biz_ref=order.order_number, biz_type='sale_lock',
            ).count(), 1,
        )

        # C 端详情返回门店自提信息
        response = self.client.get(f'/api/orders/{order.pk}/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['channel_code'], 'store')
        self.assertEqual(response.data['store']['store_id'], self.store.pk)
        self.assertEqual(response.data['store']['pickup_code'], ext.pickup_code)
        self.assertIsNone(response.data['receiver'])

    def test_item_not_listed_in_store_rejected(self):
        response = self.client.post(
            '/api/orders/create/', self._create_payload(), format='json',
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn('未在该门店上架', str(response.data))

    def test_contact_required(self):
        self._toggle('on_sale')
        payload = self._create_payload(contact_name='', contact_phone='')
        response = self.client.post('/api/orders/create/', payload, format='json')
        self.assertEqual(response.status_code, 400)

    def test_pay_ready_pickup_flow(self):
        order = self._create_order()
        pay_order(order, payment_method='wechat', operator=self.user)
        order.refresh_from_db()
        self.assertEqual(order.status, 'confirmed')

        response = self.admin_client.post(f'/api/orders/{order.pk}/store/ready/', {}, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        ext = StoreOrder.objects.get(order=order)
        self.assertEqual(ext.pickup_status, 'ready')
        self.assertIsNotNone(ext.ready_at)
        order.refresh_from_db()
        self.assertEqual(order.status, 'shipped')
        self.assertEqual(
            StockMovement.objects.filter(
                biz_ref=order.order_number, biz_type='sale_out',
            ).count(), 1,
        )

        response = self.admin_client.post(f'/api/orders/{order.pk}/store/pickup/', {}, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        order.refresh_from_db()
        self.assertEqual(order.status, 'delivered')
        ext.refresh_from_db()
        self.assertEqual(ext.pickup_status, 'picked_up')
        self.assertIsNotNone(ext.picked_up_at)
        self.assertEqual(ext.picked_up_by_id, self.admin.pk)

    def test_ready_requires_paid_order(self):
        order = self._create_order()
        response = self.admin_client.post(f'/api/orders/{order.pk}/store/ready/', {}, format='json')
        self.assertEqual(response.status_code, 400)

    def test_cancel_releases_stock_and_marks_cancelled(self):
        order = self._create_order()
        cancel_order(order, operator=self.user)
        order.refresh_from_db()
        self.assertEqual(order.status, 'cancelled')
        ext = StoreOrder.objects.get(order=order)
        self.assertEqual(ext.pickup_status, 'cancelled')
        self.assertEqual(
            StockMovement.objects.filter(
                biz_ref=order.order_number, biz_type='sale_unlock',
            ).count(), 1,
        )

    def test_admin_store_orders_list(self):
        order = self._create_order()
        response = self.admin_client.get(
            '/api/store/admin/orders/', {'store': self.store.pk},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 1)
        row = response.data['results'][0]
        self.assertEqual(row['order_number'], order.order_number)
        self.assertEqual(row['store_name'], self.store.name)
        self.assertEqual(row['pickup_status'], 'pending')

    def test_non_admin_cannot_ready(self):
        order = self._create_order()
        pay_order(order, payment_method='wechat', operator=self.user)
        response = self.client.post(f'/api/orders/{order.pk}/store/ready/', {}, format='json')
        self.assertIn(response.status_code, (401, 403))
