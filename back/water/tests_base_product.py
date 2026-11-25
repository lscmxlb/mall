"""基础水种与促销套餐归属：账户归集、押金/配送继承、后台校验。"""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from orders.models import Channel, Order, OrderItem
from products.models import Product, Sku
from water.models import TicketAccount, WaterProductConfig
from water.pricing import quote_water_order
from water_orders.services import handle_order_paid

User = get_user_model()


def _product(title):
    return Product.objects.create(
        title=title, status='published', has_specs=False, material_type='finished',
    )


class BaseProductModelTests(TestCase):
    def setUp(self):
        self.base = _product('18.9L 基础水')
        self.base_config = WaterProductConfig.objects.create(
            product=self.base, water_type=1,
            is_bucket_deposit=True, deposit_price=Decimal('30.00'),
            delivery_fee=Decimal('5.00'), expire_days=180,
        )
        self.package = _product('买 10 赠 2 套餐')
        self.package_config = WaterProductConfig.objects.create(
            product=self.package, water_type=2, base_product=self.base,
            buy_count=10, give_buckets=2, total_buckets=12,
            deposit_price=Decimal('0.00'), delivery_fee=Decimal('0.00'),
        )

    def test_package_resolves_to_base_product(self):
        self.assertEqual(self.package_config.ticket_product, self.base)

    def test_quote_inherits_base_deposit_and_delivery(self):
        quote = quote_water_order(
            None, [{'product': self.package, 'quantity': 1}], delivery_type=2, deposit_count=0,
        )
        self.assertTrue(quote['is_water'])
        self.assertEqual(quote['needed_deposit_buckets'], 12)
        self.assertEqual(quote['delivery_fee'], Decimal('5.00'))
        self.assertEqual(quote['items'][0]['deposit_price'], '30.00')
        self.assertEqual(quote['items'][0]['expire_days'], 180)

    def test_ticket_account_is_created_on_base_product(self):
        user = User.objects.create_user(username='basebuyer', password='test123')
        channel = Channel.objects.create(code='base-test', name='基础水种测试')
        order = Order.objects.create(
            user=user, channel=channel, order_number='BASE-TICKET-1',
            total_amount=Decimal('12.00'), final_amount=Decimal('12.00'),
            payment_method='wechat',
        )
        sku = Sku.objects.create(
            product=self.package, code='BASE-TICKET-SKU', price=Decimal('12.00'),
        )
        OrderItem.objects.create(
            order=order, product=self.package, sku=sku, base_product=self.base,
            quantity=1, unit_price=Decimal('12.00'), total_price=Decimal('12.00'),
            sku_code=sku.code, product_name=self.package.title,
        )

        handle_order_paid(order)

        account = TicketAccount.objects.get(user=user)
        self.assertEqual(account.product, self.base)
        self.assertEqual(account.total_buckets, 12)


class BaseProductConfigApiTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(username='water-config-admin', password='test123')
        self.client = APIClient()
        token, _ = Token.objects.get_or_create(user=self.admin)
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')
        self.base = _product('基础水票')
        WaterProductConfig.objects.create(product=self.base, water_type=1)
        self.package = _product('无归属套餐')

    def test_package_requires_base_product(self):
        res = self.client.post('/api/water/product-configs/', {
            'product': self.package.pk, 'water_type': 2,
        }, format='json')
        self.assertEqual(res.status_code, 400, res.data)
        self.assertIn('base_product', res.data)

    def test_package_accepts_water_ticket_base(self):
        res = self.client.post('/api/water/product-configs/', {
            'product': self.package.pk, 'water_type': 2, 'base_product': self.base.pk,
            'buy_count': 5, 'give_buckets': 1,
        }, format='json')
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data['base_product'], self.base.pk)
        self.assertEqual(res.data['total_buckets'], 6)

    def test_base_product_cannot_be_ordinary_config(self):
        ordinary = _product('普通商品')
        WaterProductConfig.objects.create(product=ordinary, water_type=0)
        res = self.client.post('/api/water/product-configs/', {
            'product': self.package.pk, 'water_type': 2, 'base_product': ordinary.pk,
        }, format='json')
        self.assertEqual(res.status_code, 400, res.data)
        self.assertIn('base_product', res.data)