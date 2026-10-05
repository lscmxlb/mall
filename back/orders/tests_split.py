"""P4-3 订单自动拆单测试：多商家购物车拆主单+子单、折扣分摊、支付/取消/履约聚合。

覆盖：
- 分组规则：单组不拆（自营/单商家保持原行为）、多组拆主单+子单
- 金额：子单合计 = 主单；折扣按组小计比例分摊、尾差归末组
- 库存：sale_lock/sale_out/sale_unlock/refund_in 均按子单编号落流水
- 履约：子单发货/送达齐步后主单聚合推进；主单支付/取消/退款连带子单
- 接口：子单不可单独支付/取消；主单详情拍平商品并返回子单数组；C 端列表只见主单
"""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from coupon.models import Coupon, CouponUser
from merchants.services import approve_merchant, assign_listing_merchant, create_merchant
from orders.models import Order, Payment
from orders.services import cancel_order, create_order, pay_order, refund_order, return_order_stock
from products.models import Product, Sku
from warehouse.models import StockMovement, Warehouse
from warehouse.services import record_movement

User = get_user_model()

RECEIVER = {
    'name': '拆单张三', 'phone': '13800000000',
    'province': '广东省', 'city': '深圳市', 'district': '南山区', 'detail': '测试路 1 号',
}


def _warehouse():
    wh = Warehouse.objects.filter(is_active=True).order_by('-is_default', 'id').first()
    if wh is None:
        wh = Warehouse.objects.create(code='SPLIT-WH', name='拆单测试仓', is_active=True)
    return wh


def _product_with_sku(title, price, stock=100):
    product = Product.objects.create(
        title=title, status='published', has_specs=False, material_type='finished',
    )
    sku = Sku.objects.create(product=product, code=f'SPLIT-{product.pk}-S1',
                             price=Decimal(price), is_active=True)
    if stock:
        record_movement(sku, _warehouse(), 'adjust', quantity=stock, remark='拆单测试期初')
    return product, sku


def _items(*pairs):
    return [{'product': p, 'sku': s, 'quantity': q} for p, s, q in pairs]


class SplitOrderTestBase(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='splituser', password='test123')
        self.wa = _warehouse()
        self.wh = self.wa
        self.merchant_a = create_merchant(name='拆单商家甲')
        approve_merchant(self.merchant_a)
        self.merchant_b = create_merchant(name='拆单商家乙')
        approve_merchant(self.merchant_b)

    def _merchant_product(self, merchant, title, price, stock=100):
        product, sku = _product_with_sku(title, price, stock)
        assign_listing_merchant([product], merchant)
        return product, sku

    def _create(self, items, **kwargs):
        return create_order(
            user=self.user, validated_items=items, channel_code='mall',
            receiver=dict(RECEIVER), payment_method='wechat', **kwargs,
        )

    def _subs(self, main):
        return list(main.sub_orders.order_by('id'))


class SplitCreationTest(SplitOrderTestBase):
    def test_single_group_self_operated_not_split(self):
        p1, s1 = _product_with_sku('自营甲', '10.00')
        p2, s2 = _product_with_sku('自营乙', '5.00')
        order = self._create(_items((p1, s1, 2), (p2, s2, 1)))
        self.assertIsNone(order.parent_order_id)
        self.assertFalse(order.sub_orders.exists())
        self.assertIsNone(order.merchant_id)
        self.assertEqual(order.total_amount, Decimal('25.00'))
        self.assertEqual(order.items.count(), 2)
        self.assertEqual(
            StockMovement.objects.filter(biz_ref=order.order_number, biz_type='sale_lock').count(), 2,
        )

    def test_single_merchant_not_split(self):
        p1, s1 = self._merchant_product(self.merchant_a, '甲商品一', '10.00')
        p2, s2 = self._merchant_product(self.merchant_a, '甲商品二', '5.00')
        order = self._create(_items((p1, s1, 2), (p2, s2, 1)))
        self.assertFalse(order.sub_orders.exists())
        self.assertEqual(order.merchant_id, self.merchant_a.pk)
        self.assertEqual(order.items.count(), 2)

    def test_multi_merchant_split_main_and_subs(self):
        p_self, s_self = _product_with_sku('自营商品', '10.00')
        p_a, s_a = self._merchant_product(self.merchant_a, '甲商品', '20.00')
        main = self._create(_items((p_self, s_self, 2), (p_a, s_a, 1)))

        self.assertIsNone(main.parent_order_id)
        self.assertIsNone(main.merchant_id)
        self.assertEqual(main.total_amount, Decimal('40.00'))
        self.assertEqual(main.final_amount, Decimal('40.00'))
        self.assertEqual(main.items.count(), 0)

        subs = self._subs(main)
        self.assertEqual(len(subs), 2)
        self.assertEqual(subs[0].merchant_id, None)
        self.assertEqual(subs[1].merchant_id, self.merchant_a.pk)
        self.assertEqual(subs[0].total_amount, Decimal('20.00'))
        self.assertEqual(subs[1].total_amount, Decimal('20.00'))
        self.assertEqual(subs[0].items.count(), 1)
        self.assertEqual(subs[1].items.count(), 1)
        self.assertTrue(all(sub.parent_order_id == main.pk for sub in subs))
        self.assertEqual(subs[0].order_number != subs[1].order_number, True)

        for sub in subs:
            self.assertEqual(
                StockMovement.objects.filter(biz_ref=sub.order_number, biz_type='sale_lock').count(), 1,
            )

    def test_two_merchants_split(self):
        p_a, s_a = self._merchant_product(self.merchant_a, '甲商品', '20.00')
        p_b, s_b = self._merchant_product(self.merchant_b, '乙商品', '30.00')
        main = self._create(_items((p_a, s_a, 1), (p_b, s_b, 1)))
        subs = self._subs(main)
        self.assertEqual([s.merchant_id for s in subs], [self.merchant_a.pk, self.merchant_b.pk])
        self.assertEqual(main.final_amount, Decimal('50.00'))

    def test_split_discount_allocated_proportionally(self):
        p_self, s_self = _product_with_sku('自营商品', '10.00')
        p_a, s_a = self._merchant_product(self.merchant_a, '甲商品', '20.00')
        coupon = Coupon.objects.create(
            name='拆单满减', code='SPLIT-C1', type='discount', value=Decimal('3.33'),
            start_at=timezone.now(), end_at=timezone.now() + timezone.timedelta(days=7),
        )
        cu = CouponUser.objects.create(user=self.user, coupon=coupon)
        main = self._create(_items((p_self, s_self, 1), (p_a, s_a, 1)), coupon_user_id=cu.pk)

        self.assertEqual(main.discount_amount, Decimal('3.33'))
        self.assertEqual(main.final_amount, Decimal('26.67'))
        subs = self._subs(main)
        self.assertEqual(subs[0].discount_amount, Decimal('1.11'))
        self.assertEqual(subs[1].discount_amount, Decimal('2.22'))
        self.assertEqual(
            sum(sub.discount_amount for sub in subs), main.discount_amount,
        )
        self.assertEqual(
            sum(sub.final_amount for sub in subs), main.final_amount,
        )
        self.assertEqual(subs[0].final_amount, Decimal('8.89'))
        self.assertEqual(subs[1].final_amount, Decimal('17.78'))


class SplitPaymentTest(SplitOrderTestBase):
    def _split_order(self):
        p_self, s_self = _product_with_sku('自营商品', '10.00')
        p_a, s_a = self._merchant_product(self.merchant_a, '甲商品', '20.00')
        return self._create(_items((p_self, s_self, 1), (p_a, s_a, 1)))

    def test_pay_main_confirms_subs_and_writes_out_movements(self):
        main = self._split_order()
        pay_order(main, operator=self.user)
        main.refresh_from_db()
        self.assertEqual(main.status, 'confirmed')
        self.assertEqual(Payment.objects.filter(order=main).count(), 1)
        self.assertEqual(Payment.objects.get(order=main).amount, main.final_amount)

        for sub in self._subs(main):
            sub.refresh_from_db()
            self.assertEqual(sub.status, 'confirmed')
            self.assertEqual(Payment.objects.filter(order=sub).count(), 0)
            self.assertEqual(
                StockMovement.objects.filter(biz_ref=sub.order_number, biz_type='sale_out').count(), 1,
            )

    def test_pay_sub_order_rejected(self):
        main = self._split_order()
        sub = self._subs(main)[0]
        with self.assertRaisesMessage(ValueError, '子订单不可单独支付'):
            pay_order(sub, operator=self.user)

    def test_cancel_main_cancels_subs_and_unlocks(self):
        main = self._split_order()
        cancel_order(main, operator=self.user, reason='测试取消')
        main.refresh_from_db()
        self.assertEqual(main.status, 'cancelled')
        for sub in self._subs(main):
            sub.refresh_from_db()
            self.assertEqual(sub.status, 'cancelled')
            self.assertEqual(
                StockMovement.objects.filter(biz_ref=sub.order_number, biz_type='sale_unlock').count(), 1,
            )

    def test_cancel_sub_order_rejected(self):
        main = self._split_order()
        sub = self._subs(main)[0]
        with self.assertRaisesMessage(ValueError, '子订单不可单独取消'):
            cancel_order(sub)


class SplitFulfillmentTest(SplitOrderTestBase):
    def _paid_split(self):
        p_self, s_self = _product_with_sku('自营商品', '10.00')
        p_a, s_a = self._merchant_product(self.merchant_a, '甲商品', '20.00')
        main = self._create(_items((p_self, s_self, 1), (p_a, s_a, 1)))
        pay_order(main, operator=self.user)
        return main

    def test_parent_ships_after_all_subs_shipped(self):
        from orders.services import ship_order

        main = self._paid_split()
        sub1, sub2 = self._subs(main)
        ship_order(sub1, operator=self.user)
        main.refresh_from_db()
        self.assertEqual(main.status, 'confirmed')
        sub1.refresh_from_db()
        self.assertEqual(sub1.status, 'shipped')

        ship_order(sub2, operator=self.user)
        main.refresh_from_db()
        self.assertEqual(main.status, 'shipped')

    def test_parent_delivered_after_all_subs_delivered(self):
        from orders.services import complete_order, ship_order

        main = self._paid_split()
        sub1, sub2 = self._subs(main)
        ship_order(sub1, operator=self.user)
        ship_order(sub2, operator=self.user)
        complete_order(sub1, operator=self.user)
        main.refresh_from_db()
        self.assertEqual(main.status, 'shipped')
        complete_order(sub2, operator=self.user)
        main.refresh_from_db()
        self.assertEqual(main.status, 'delivered')

    def test_refund_main_cascades_subs(self):
        main = self._paid_split()
        refund_order(main, operator=self.user, reason='测试整单退款')
        main.refresh_from_db()
        self.assertEqual(main.status, 'refunded')
        for sub in self._subs(main):
            sub.refresh_from_db()
            self.assertEqual(sub.status, 'refunded')

    def test_return_stock_aggregates_sub_items(self):
        main = self._paid_split()
        movements = return_order_stock(main, operator=self.user, reason='测试退货回库')
        self.assertEqual(len(movements), 2)
        for sub in self._subs(main):
            self.assertEqual(
                StockMovement.objects.filter(biz_ref=sub.order_number, biz_type='refund_in').count(), 1,
            )


class SplitApiTest(SplitOrderTestBase):
    def setUp(self):
        super().setUp()
        self.token = Token.objects.create(user=self.user)
        self.client = APIClient()
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {self.token.key}')

        self.admin = User.objects.create_superuser(username='splitadmin', password='test123')
        self.admin_token = Token.objects.create(user=self.admin)
        self.client_admin = APIClient()
        self.client_admin.credentials(HTTP_AUTHORIZATION=f'Token {self.admin_token.key}')

    def _split_order(self):
        p_self, s_self = _product_with_sku('自营商品', '10.00')
        p_a, s_a = self._merchant_product(self.merchant_a, '甲商品', '20.00')
        return self._create(_items((p_self, s_self, 1), (p_a, s_a, 1)))

    def test_detail_flattens_items_and_lists_subs(self):
        main = self._split_order()
        resp = self.client.get(f'/api/orders/{main.pk}/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data['items']), 2)
        self.assertEqual(len(resp.data['sub_orders']), 2)
        sub_data = resp.data['sub_orders'][0]
        self.assertEqual(sub_data['merchant_name'], '自营')
        self.assertEqual(sub_data['status'], 'pending')
        self.assertIn('items_count', sub_data)
        self.assertIn('final_amount', sub_data)

    def test_sub_order_detail_has_parent_order_id(self):
        main = self._split_order()
        sub = self._subs(main)[0]
        resp = self.client.get(f'/api/orders/{sub.pk}/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['parent_order_id'], main.pk)
        self.assertEqual(resp.data['sub_orders'], [])

    def test_user_list_excludes_subs_and_counts_items(self):
        main = self._split_order()
        resp = self.client.get('/api/orders/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['count'], 1)
        row = resp.data['results'][0]
        self.assertEqual(row['id'], main.pk)
        self.assertEqual(row['items_count'], 2)
        self.assertEqual(row['sub_orders_count'], 2)
        self.assertFalse(row['is_sub_order'])

    def test_admin_list_includes_subs(self):
        main = self._split_order()
        resp = self.client_admin.get('/api/orders/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['count'], 3)
        subs = [r for r in resp.data['results'] if r['is_sub_order']]
        self.assertEqual(len(subs), 2)
        self.assertEqual({r['parent_order_id'] for r in subs}, {main.pk})

    def test_api_pay_sub_rejected(self):
        main = self._split_order()
        sub = self._subs(main)[0]
        resp = self.client.post(f'/api/orders/{sub.pk}/pay/', {'payment_method': 'alipay'})
        self.assertEqual(resp.status_code, 400)
        self.assertIn('子订单不可单独支付', resp.data['message'])

    def test_api_cancel_sub_rejected(self):
        main = self._split_order()
        sub = self._subs(main)[0]
        resp = self.client.put(f'/api/orders/{sub.pk}/cancel/')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('子订单不可单独取消', resp.data['message'])

    def test_api_cancel_main_cascades(self):
        main = self._split_order()
        resp = self.client.put(f'/api/orders/{main.pk}/cancel/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['status'], 'cancelled')
        for sub in self._subs(main):
            sub.refresh_from_db()
            self.assertEqual(sub.status, 'cancelled')

    def test_repurchase_collects_sub_items(self):
        main = self._split_order()
        pay_order(main, operator=self.user)
        resp = self.client.post(f'/api/orders/{main.pk}/repurchase/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['added_count'], 2)
