from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from orders.models import Order, OrderItem
from orders.services import pay_order
from products.models import Product, Sku
from store.models import Store
from water.models import TicketAccount, WaterProductConfig
from water_delivery.models import DeliveryOrder

from .models import WaterOrderDetail

User = get_user_model()


class WaterOrderApiTests(TestCase):
    client_class = APIClient

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(username='api-buyer', password='pass12345')
        cls.other = User.objects.create_user(username='api-other', password='pass12345')
        cls.staff = User.objects.create_user(
            username='api-staff', password='pass12345', is_staff=True,
        )
        from orders.models import Channel

        cls.channel, _ = Channel.objects.get_or_create(
            code='mall', defaults={'name': '商城'},
        )
        cls.product = Product.objects.create(title='API 桶装水')
        cls.sku = Sku.objects.create(product=cls.product, price=Decimal('120.00'))
        WaterProductConfig.objects.create(
            product=cls.product, buy_count=10, give_buckets=2, total_buckets=12,
        )
        cls.store = Store.objects.create(
            name='API 水站', code='ST-API', phone='057100000002',
            province='浙江省', city='杭州市', district='滨江区', address='江南大道 1 号',
        )

    def _login(self, user):
        token, _ = Token.objects.get_or_create(user=user)
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')

    def _create_order(self, user=None, number='SO-API-0001'):
        user = user or self.user
        order = Order.objects.create(
            user=user, channel=self.channel, order_number=number,
            total_amount=Decimal('120.00'), final_amount=Decimal('120.00'),
            payment_method='wechat',
        )
        OrderItem.objects.create(
            order=order, product=self.product, sku=self.sku, quantity=1,
            unit_price=Decimal('120.00'), total_price=Decimal('120.00'),
            sku_code=self.sku.code, product_name=self.product.title,
        )
        return order

    def _payload(self, order):
        return {
            'order': order.pk,
            'product': self.product.pk,
            'store': self.store.pk,
            'delivery_type': 2,
            'total_buckets': 12,
            'address_name': '李四',
            'address_phone': '13900000002',
            'city': '杭州市',
            'address_detail': '滨江路 2 号',
        }

    def test_create_detail_for_own_pending_order(self):
        order = self._create_order()
        self._login(self.user)
        response = self.client.post(
            reverse('water-order-detail-list'), self._payload(order), format='json',
        )
        self.assertEqual(response.status_code, 201, response.data)
        self.assertTrue(response.data['created'])
        self.assertEqual(response.data['order'], order.pk)
        self.assertEqual(response.data['total_buckets'], 12)
        self.assertEqual(response.data['store'], self.store.pk)
        self.assertEqual(response.data['address_name'], '李四')

    def test_create_detail_for_other_user_order_is_not_found(self):
        order = self._create_order()
        self._login(self.other)
        response = self.client.post(
            reverse('water-order-detail-list'), self._payload(order), format='json',
        )
        self.assertEqual(response.status_code, 404)

    def test_create_detail_requires_login(self):
        order = self._create_order()
        response = self.client.post(
            reverse('water-order-detail-list'), self._payload(order), format='json',
        )
        self.assertEqual(response.status_code, 401)

    def test_list_only_returns_own_details(self):
        own = self._create_order()
        foreign = self._create_order(self.other, number='SO-API-0002')
        self._login(self.user)
        self.client.post(reverse('water-order-detail-list'), self._payload(own), format='json')
        self._login(self.other)
        self.client.post(reverse('water-order-detail-list'), self._payload(foreign), format='json')

        self._login(self.user)
        response = self.client.get(reverse('water-order-detail-list'))
        self.assertEqual(response.status_code, 200)
        rows = response.data['results'] if 'results' in response.data else response.data
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['order'], own.pk)

    def test_admin_sync_paid_detail_creates_tickets_and_delivery(self):
        order = self._create_order()
        self._login(self.user)
        created = self.client.post(
            reverse('water-order-detail-list'), self._payload(order), format='json',
        )
        detail_id = created.data['id']

        self._login(self.staff)
        pending_sync = self.client.post(
            reverse('water-order-detail-sync', args=[detail_id]), format='json',
        )
        self.assertEqual(pending_sync.status_code, 400)

        pay_order(order)
        synced = self.client.post(
            reverse('water-order-detail-sync', args=[detail_id]), format='json',
        )
        self.assertEqual(synced.status_code, 200, synced.data)
        self.assertTrue(synced.data['delivery_order_sn'])
        account = TicketAccount.objects.get(user=self.user, product=self.product)
        self.assertEqual(account.remaining_buckets, 12)
        self.assertEqual(DeliveryOrder.objects.filter(order=order).count(), 1)

    def test_non_admin_cannot_sync(self):
        order = self._create_order()
        self._login(self.user)
        created = self.client.post(
            reverse('water-order-detail-list'), self._payload(order), format='json',
        )
        pay_order(order)
        response = self.client.post(
            reverse('water-order-detail-sync', args=[created.data['id']]),
            format='json',
        )
        self.assertEqual(response.status_code, 403)