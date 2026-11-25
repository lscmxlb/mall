"""历史订单可见性与快照展示：订单行不依赖现行商品/账号。"""
from decimal import Decimal
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from orders.models import Channel, MallOrder, Order, OrderItem

User = get_user_model()


class HistoricalOrderTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(username='history-admin', password='test123')
        self.client = APIClient()
        token, _ = Token.objects.get_or_create(user=self.admin)
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')
        self.channel = Channel.objects.create(code='legacy-test', name='旧系统测试')

    def _order(self, number, user=None):
        return Order.objects.create(
            user=user, channel=self.channel, order_number=number,
            total_amount=Decimal('100.00'), final_amount=Decimal('100.00'),
            payment_method='wechat',
        )

    def test_detail_renders_snapshot_only_item(self):
        order = self._order('LEGACY-SNAPSHOT-1')
        OrderItem.objects.create(
            order=order, product=None, sku=None, quantity=2,
            unit_price=Decimal('25.00'), total_price=Decimal('50.00'),
            sku_code='', product_name='旧系统已删除商品',
            specs_snapshot={'legacy_product_id': 168, 'product_attr': '18.9L'},
            water_snapshot={'water_type': 2, 'base_product_name': '基础 18.9L'},
        )

        res = self.client.get(f'/api/orders/{order.pk}/')

        self.assertEqual(res.status_code, 200, res.data)
        item = res.data['items'][0]
        self.assertIsNone(item['product'])
        self.assertEqual(item['product_name'], '旧系统已删除商品')
        self.assertEqual(item['water_snapshot']['base_product_name'], '基础 18.9L')

    def test_list_returns_customer_and_receiver_fallback(self):
        customer = User.objects.create_user(username='13800001111', password='test123')
        own = self._order('LEGACY-USER-1', user=customer)
        anonymous = self._order('LEGACY-USER-2')
        MallOrder.objects.create(
            order=anonymous, receiver_name='旧客户', receiver_phone='13900002222',
        )

        res = self.client.get('/api/orders/')

        self.assertEqual(res.status_code, 200, res.data)
        rows = {row['order_number']: row for row in res.data['results']}
        self.assertEqual(rows[own.order_number]['user']['username'], '13800001111')
        self.assertIsNone(rows[anonymous.order_number]['user'])
        self.assertEqual(rows[anonymous.order_number]['receiver_name'], '旧客户')
        self.assertEqual(rows[anonymous.order_number]['receiver_phone'], '13900002222')

    def test_list_filters_by_customer_keyword(self):
        customer = User.objects.create_user(username='history-search', password='test123')
        self._order('LEGACY-FILTER-1', user=customer)
        self._order('LEGACY-FILTER-2')

        res = self.client.get('/api/orders/', {'user': 'history-search'})

        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['count'], 1)
        self.assertEqual(res.data['results'][0]['order_number'], 'LEGACY-FILTER-1')

    def test_diagnostic_command_reports_historical_gaps(self):
        self._order('LEGACY-DIAG-1')
        out = StringIO()

        call_command('diagnose_order_history', '--limit', '3', stdout=out)

        text = out.getvalue()
        self.assertIn('订单总数: 1', text)
        self.assertIn('无下单用户: 1', text)
        self.assertIn('无商品明细: 1', text)
        self.assertIn('LEGACY-DIAG-1', text)