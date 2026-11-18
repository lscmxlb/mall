"""M3 遗留第 6 项：商城已收款订单交付后生成应收并自动核销。

覆盖：交付生成应收并核销、未收款不生成、幂等、部分/整单退款冲减、
拆单只在主单挂一条、C 端归集往来单位唯一，以及 GL 不重复过账（凭证仍只有收款制那一张）。
"""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from accounting.models import Fact
from finance.models import Receivable
from finance.services import mall_receivable_partner, sync_mall_delivery_receivable
from orders.models import Refund
from orders.services import (
    complete_order, create_order, pay_order, refund_order, transition_order,
)
from products.models import Product, Sku
from warehouse.models import Warehouse
from warehouse.services import record_movement

User = get_user_model()

RECEIVER = {
    'name': '商城应收测试', 'phone': '13900000000',
    'province': '广东省', 'city': '深圳市', 'district': '南山区', 'detail': '测试路 2 号',
}


def _warehouse():
    wh = Warehouse.objects.filter(is_active=True).order_by('-is_default', 'id').first()
    return wh or Warehouse.objects.create(code='AR-WH', name='应收测试仓', is_active=True)


def _product_with_sku(title, price, stock=100):
    product = Product.objects.create(
        title=title, status='published', has_specs=False, material_type='finished',
    )
    sku = Sku.objects.create(
        product=product, code=f'AR-{product.pk}-S1', price=Decimal(price), is_active=True,
    )
    if stock:
        record_movement(sku, _warehouse(), 'adjust', quantity=stock, remark='应收测试期初')
    return product, sku


class MallReceivableTestBase(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='ar_buyer', password='test123')
        self.product, self.sku = _product_with_sku('商城应收商品', '120.00')

    def _items(self, quantity=2, product=None, sku=None):
        return [{
            'product': product or self.product,
            'sku': sku or self.sku,
            'quantity': quantity,
        }]

    def _create(self, quantity=2, user=None, items=None):
        return create_order(
            user=user or self.user, validated_items=items or self._items(quantity),
            channel_code='mall', receiver=dict(RECEIVER), payment_method='wechat',
        )

    def _paid_delivered(self, quantity=2):
        order = self._create(quantity=quantity)
        pay_order(order, operator=self.user)
        complete_order(order, operator=self.user)
        order.refresh_from_db()
        return order


class MallReceivableTest(MallReceivableTestBase):
    def test_delivery_creates_ar_and_auto_settles(self):
        order = self._paid_delivered()
        ar = Receivable.objects.get(mall_order=order)
        self.assertEqual(ar.amount, order.final_amount)
        self.assertEqual(ar.received_amount, order.final_amount)
        self.assertEqual(ar.status, Receivable.Status.PAID)
        self.assertEqual(ar.open_amount, Decimal('0'))
        self.assertIsNone(ar.sales_invoice_id, '不建发票，避免收入重复过账')
        self.assertIn(order.order_number, ar.note)

    def test_no_payment_no_ar(self):
        order = self._create()
        transition_order(order, 'confirmed', reason='手工确认（未收款）')
        transition_order(order, 'delivered', reason='未收款交付')
        self.assertFalse(Receivable.objects.filter(mall_order=order).exists())

    def test_sync_is_idempotent(self):
        order = self._paid_delivered()
        first = sync_mall_delivery_receivable(order)
        second = sync_mall_delivery_receivable(order)
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(Receivable.objects.filter(mall_order=order).count(), 1)

    def test_ledger_not_double_posted(self):
        """GL 口径：交付不产生第二张凭证，银行只出现一次收款。"""
        order = self._paid_delivered()
        facts = Fact.objects.filter(doc_type='mall_order', doc_id=order.pk)
        self.assertEqual(facts.count(), 1, list(facts.values_list('posting_type', flat=True)))
        fact = facts.get()
        debits = [
            Decimal(str(line.amount_acct_dr))
            for line in fact.lines.filter(amount_acct_dr__gt=0)
        ]
        self.assertEqual(debits.count(order.final_amount), 1, debits)
        self.assertEqual(sum(debits), sum(
            Decimal(str(line.amount_acct_cr)) for line in fact.lines.filter(amount_acct_cr__gt=0)
        ), '凭证必须平衡')

    def test_partial_refund_reduces_ar(self):
        order = self._paid_delivered()
        Refund.objects.create(
            order=order, amount=Decimal('100.00'), reason='部分退款', status='completed',
        )
        ar = sync_mall_delivery_receivable(order)
        ar.refresh_from_db()
        self.assertEqual(ar.amount, order.final_amount - Decimal('100.00'))
        self.assertEqual(ar.received_amount, order.final_amount - Decimal('100.00'))
        self.assertEqual(ar.status, Receivable.Status.PAID)

    def test_partial_refund_beyond_payment_leaves_open_ar(self):
        order = self._paid_delivered()
        Refund.objects.create(
            order=order, amount=Decimal('1.00'), reason='多退一块', status='completed',
        )
        order.payments.filter(status='success').update(amount=order.final_amount - Decimal('1.00'))
        ar = sync_mall_delivery_receivable(order)
        ar.refresh_from_db()
        self.assertEqual(ar.amount, order.final_amount - Decimal('1.00'))
        self.assertEqual(ar.received_amount, order.final_amount - Decimal('2.00'))
        self.assertEqual(ar.status, Receivable.Status.PARTIAL)

    def test_full_refund_deletes_ar(self):
        order = self._paid_delivered()
        refund_order(order, operator=self.user, reason='整单退款')
        self.assertFalse(Receivable.objects.filter(mall_order=order).exists())

    def test_split_order_ar_on_main_only(self):
        """拆单：收款在主单，应收也只挂主单一条。"""
        from merchants.services import (
            approve_merchant, assign_listing_merchant, create_merchant,
        )

        product_b, sku_b = _product_with_sku('商城应收商品乙', '80.00')
        merchant = create_merchant(name='应收测试商家')
        approve_merchant(merchant)
        assign_listing_merchant([product_b], merchant)
        main = self._create(items=self._items(1) + self._items(1, product=product_b, sku=sku_b))
        subs = list(main.sub_orders.all())
        self.assertEqual(len(subs), 2, '前置：本单应已拆单')
        pay_order(main, operator=self.user)
        for sub in main.sub_orders.all():
            transition_order(sub, 'delivered', reason='子单送达')
        main.refresh_from_db()
        self.assertEqual(main.status, 'delivered')
        ar = Receivable.objects.get(mall_order=main)
        self.assertEqual(ar.amount, main.final_amount)
        self.assertEqual(ar.received_amount, main.final_amount)
        self.assertEqual(Receivable.objects.filter(mall_order__in=subs).count(), 0)

    def test_c_end_buyers_aggregate_on_single_partner(self):
        first = self._paid_delivered()
        buyer2 = User.objects.create_user(username='ar_buyer2', password='test123')
        second = self._create(quantity=1, user=buyer2)
        pay_order(second, operator=buyer2)
        complete_order(second, operator=buyer2)
        ar1 = Receivable.objects.get(mall_order=first)
        ar2 = Receivable.objects.get(mall_order=second)
        self.assertEqual(ar1.partner_id, ar2.partner_id)
        self.assertEqual(ar1.partner.name, mall_receivable_partner().name)
        self.assertIn('商城 C 端应收归集往来单位', ar1.partner.note)


class MallReceivableApiTest(MallReceivableTestBase):
    """应收台账复用既有应收接口展示，不新增端点，避免与 B2B 应收两套口径。"""

    def setUp(self):
        super().setUp()
        self.admin = User.objects.create_superuser('ar_admin', 'ar@test.com', 'pwd12345')
        self.token = Token.objects.create(user=self.admin)
        self.client = APIClient()
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {self.token.key}')

    def test_ar_visible_in_receivable_list(self):
        order = self._paid_delivered()
        ar = Receivable.objects.get(mall_order=order)
        response = self.client.get('/api/finance/receivables/')
        self.assertEqual(response.status_code, 200, response.content)
        self.assertIn(ar.code, response.content.decode())

    def test_ar_detail_readable(self):
        order = self._paid_delivered()
        ar = Receivable.objects.get(mall_order=order)
        response = self.client.get(f'/api/finance/receivables/{ar.pk}/')
        self.assertEqual(response.status_code, 200, response.content)
        body = response.json()
        self.assertEqual(Decimal(str(body['amount'])), order.final_amount)
        self.assertEqual(body['status'], 'paid')
