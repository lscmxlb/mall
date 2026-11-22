"""M5-1 优惠券：领取/可用匹配/核销/退单返还。

覆盖：
- 领取：重复领取、领完上限、失效券拦截、可领列表排除已领取
- 我的券：状态筛选、读取自动过期
- 订单：预览返回可用券与自动最优、显式选券金额联动、无效券 400
- 核销：下单置已用并写日志/累加 used_count
- 返还：取消订单、退款订单均回退为未使用并回减 used_count（幂等）
"""
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from coupon.models import Coupon, CouponUsageLog, CouponUser
from listings.models import MallListing
from orders.models import Order
from orders.services import pay_order, refund_order
from products.models import Product, Sku
from warehouse.models import Warehouse
from warehouse.services import record_movement

User = get_user_model()

RECEIVER = {
    'name': '券测试', 'phone': '13800000000',
    'province': '广东省', 'city': '深圳市', 'district': '南山区', 'detail': '券测试路 1 号',
}


def _warehouse():
    wh = Warehouse.objects.filter(is_active=True).order_by('-is_default', 'id').first()
    if wh is None:
        wh = Warehouse.objects.create(code='COUPON-WH', name='券测试仓', is_active=True)
    return wh


def _catalog(price='10.00', stock=100):
    product = Product.objects.create(
        title='券测试商品', status='published', has_specs=False, material_type='finished',
    )
    sku = Sku.objects.create(
        product=product, code=f'COUPON-{product.pk}-S1',
        price=Decimal(price), is_active=True,
    )
    MallListing.objects.filter(product=product).update(status='on_sale')
    if stock:
        record_movement(sku, _warehouse(), 'adjust', quantity=stock, remark='券测试期初')
    return product, sku


class CouponClaimTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='couponuser', password='test123')
        self.other = User.objects.create_user(username='couponother', password='test123')
        self.client = APIClient()
        self._auth(self.user)

    def _auth(self, user):
        token, _ = Token.objects.get_or_create(user=user)
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')

    def _coupon(self, code, total_count=0, start=None, end=None, **kwargs):
        now = timezone.now()
        return Coupon.objects.create(
            name=f'券-{code}', code=code, type=kwargs.pop('type', 'discount'),
            value=kwargs.pop('value', Decimal('5.00')),
            start_at=start or now - timedelta(hours=1),
            end_at=end or now + timedelta(days=7),
            total_count=total_count, **kwargs,
        )

    def test_claim_and_duplicate(self):
        coupon = self._coupon('C-CLAIM-1')
        res = self.client.post(f'/api/coupons/{coupon.pk}/claim/')
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data['coupon_user']['coupon_name'], coupon.name)

        res = self.client.post(f'/api/coupons/{coupon.pk}/claim/')
        self.assertEqual(res.status_code, 400)
        self.assertIn('已领取', res.data['error'])

        res = self.client.get('/api/coupons/')
        ids = [row['id'] for row in res.data['results']]
        self.assertNotIn(coupon.pk, ids)

        res = self.client.get('/api/coupons/my/?status=unused')
        self.assertEqual(res.data['count'], 1)
        self.assertEqual(res.data['results'][0]['status'], 'unused')

    def test_claim_total_count_limit(self):
        coupon = self._coupon('C-LIMIT-1', total_count=1)
        self.assertEqual(self.client.post(f'/api/coupons/{coupon.pk}/claim/').status_code, 201)

        self._auth(self.other)
        res = self.client.post(f'/api/coupons/{coupon.pk}/claim/')
        self.assertEqual(res.status_code, 400)
        self.assertIn('已领完', res.data['error'])
        self.assertEqual(self.client.get('/api/coupons/').data['count'], 0)

    def test_claim_expired_coupon_rejected(self):
        coupon = self._coupon(
            'C-EXPIRED-1', start=timezone.now() - timedelta(days=2),
            end=timezone.now() - timedelta(days=1),
        )
        res = self.client.post(f'/api/coupons/{coupon.pk}/claim/')
        self.assertEqual(res.status_code, 400)
        self.assertIn('过期', res.data['error'])

    def test_my_coupons_auto_expire(self):
        coupon = self._coupon(
            'C-EXPIRE-MY', start=timezone.now() - timedelta(days=2),
            end=timezone.now() - timedelta(days=1),
        )
        CouponUser.objects.create(user=self.user, coupon=coupon)

        res = self.client.get('/api/coupons/my/')
        self.assertEqual(res.data['count'], 1)
        self.assertEqual(res.data['results'][0]['status'], 'expired')
        self.assertEqual(CouponUser.objects.get(coupon=coupon).status, 'expired')


class CouponOrderTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='couponorder', password='test123')
        self.other = User.objects.create_user(username='couponorder2', password='test123')
        self.product, self.sku = _catalog(price='10.00')
        self.client = APIClient()
        self._auth(self.user)

    def _auth(self, user):
        token, _ = Token.objects.get_or_create(user=user)
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')

    def _coupon_user(self, code, value='3.00', min_amount='0.00', *,
                     coupon_type='discount', max_discount=None, user=None):
        now = timezone.now()
        coupon = Coupon.objects.create(
            name=f'券-{code}', code=code, type=coupon_type, value=Decimal(value),
            min_order_amount=Decimal(min_amount), max_discount=max_discount,
            start_at=now - timedelta(hours=1), end_at=now + timedelta(days=7),
        )
        return CouponUser.objects.create(user=user or self.user, coupon=coupon)

    def _items(self):
        return [{'product_id': self.product.pk, 'sku_id': self.sku.pk, 'quantity': 1}]

    def _create(self, coupon_user_id=None):
        payload = {
            'order_type': 'product', 'payment_method': 'wechat',
            'receiver': dict(RECEIVER), 'items': self._items(),
        }
        if coupon_user_id:
            payload['coupon_user_id'] = coupon_user_id
        return self.client.post('/api/orders/create/', payload, format='json')

    def test_preview_matches_usable_coupons_and_auto_best(self):
        cheap = self._coupon_user('C-PREVIEW-3', value='3.00')
        self._coupon_user('C-PREVIEW-THRESHOLD', value='9.00', min_amount='100.00')
        free = self._coupon_user(
            'C-PREVIEW-FREE', value='0.00', coupon_type='free_shipping',
        )
        best = self._coupon_user(
            'C-PREVIEW-BEST', value='0.50', coupon_type='percentage',
            max_discount=Decimal('4.00'),
        )

        res = self.client.post('/api/orders/preview/', {'items': self._items()}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['discount_amount'], 0)
        self.assertEqual(res.data['auto_coupon_id'], best.pk)
        self.assertEqual(
            {row['id'] for row in res.data['coupon_candidates']},
            {cheap.pk, best.pk, free.pk},
        )

        res = self.client.post(
            '/api/orders/preview/',
            {'items': self._items(), 'coupon_user_id': cheap.pk}, format='json',
        )
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['discount_amount'], 3.0)
        self.assertEqual(res.data['final_amount'], 7.0)
        self.assertEqual(res.data['coupon']['id'], cheap.pk)

        res = self.client.post(
            '/api/orders/preview/',
            {'items': self._items(), 'coupon_user_id': 999999}, format='json',
        )
        self.assertEqual(res.status_code, 200)
        self.assertIn('error', res.data['coupon'])

    def test_create_consumes_coupon_and_cancel_restores(self):
        coupon_user = self._coupon_user('C-USE-1')
        res = self._create(coupon_user.pk)
        self.assertEqual(res.status_code, 201, res.data)
        order = Order.objects.get(pk=res.data['id'])
        self.assertEqual(order.discount_amount, Decimal('3.00'))
        self.assertEqual(order.final_amount, Decimal('7.00'))

        coupon_user.refresh_from_db()
        coupon_user.coupon.refresh_from_db()
        self.assertEqual(coupon_user.status, 'used')
        self.assertEqual(coupon_user.order_id, order.pk)
        self.assertEqual(coupon_user.coupon.used_count, 1)
        self.assertEqual(
            CouponUsageLog.objects.get(coupon_user=coupon_user, order=order).amount,
            Decimal('3.00'),
        )

        res = self.client.put(f'/api/orders/{order.pk}/cancel/')
        self.assertEqual(res.status_code, 200, res.data)
        coupon_user.refresh_from_db()
        coupon_user.coupon.refresh_from_db()
        self.assertEqual(coupon_user.status, 'unused')
        self.assertIsNone(coupon_user.order_id)
        self.assertIsNone(coupon_user.used_at)
        self.assertEqual(coupon_user.coupon.used_count, 0)

    def test_refund_restores_coupon(self):
        coupon_user = self._coupon_user('C-REFUND-1')
        res = self._create(coupon_user.pk)
        self.assertEqual(res.status_code, 201, res.data)
        order = Order.objects.get(pk=res.data['id'])
        pay_order(order, payment_method='wechat', operator=self.user)
        refund_order(order, operator=self.user, reason='券退款返还')

        coupon_user.refresh_from_db()
        coupon_user.coupon.refresh_from_db()
        self.assertEqual(order.status, 'refunded')
        self.assertEqual(coupon_user.status, 'unused')
        self.assertIsNone(coupon_user.order_id)
        self.assertEqual(coupon_user.coupon.used_count, 0)

    def test_create_rejects_invalid_or_foreign_coupon(self):
        foreign = self._coupon_user('C-FOREIGN-1', user=self.other)
        res = self._create(foreign.pk)
        self.assertEqual(res.status_code, 400)
        self.assertEqual(Order.objects.count(), 0)

        expired = self._coupon_user('C-EXPIRED-CREATE')
        CouponUser.objects.filter(pk=expired.pk).update(status='expired')
        res = self._create(expired.pk)
        self.assertEqual(res.status_code, 400)

    def test_discount_capped_by_order_amount(self):
        coupon_user = self._coupon_user('C-CAP-1', value='99.00')
        res = self._create(coupon_user.pk)
        self.assertEqual(res.status_code, 201, res.data)
        order = Order.objects.get(pk=res.data['id'])
        self.assertEqual(order.discount_amount, Decimal('10.00'))
        self.assertEqual(order.final_amount, Decimal('0.00'))