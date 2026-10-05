"""P4-4 结算与抽佣测试：费率解析 / 佣金计算 / 台账钩子 / 结算单聚合 / 状态机 / API 权限。"""
from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from content.models import Category
from coupon.models import Coupon, CouponUser
from listings.models import MallListing
from merchants.services import approve_merchant, create_merchant, delete_merchant, MerchantError
from orders.models import Channel, Order
from orders.services import complete_order, create_order, pay_order, refund_order
from products.models import Product, Sku
from settlement.models import CommissionRule, Settlement, SettlementEntry
from settlement.services import (
    SettlementError,
    compute_order_commission,
    confirm_settlement,
    create_commission_rule,
    generate_settlement,
    pay_settlement,
    record_refund_entries,
    record_sale_entries,
    resolve_rate,
    update_commission_rule,
)

User = get_user_model()

RECEIVER = {
    'name': '张三', 'phone': '13800000000', 'province': '北京市', 'city': '北京市',
    'district': '朝阳区', 'detail': '望京SOHO T1',
}


def _category(name, parent=None):
    return Category.objects.create(name=name, parent=parent)


def _product(title, price, category=None, merchant=None):
    product = Product.objects.create(title=title, content='<p>x</p>', status='published')
    sku = Sku.objects.create(product=product, price=Decimal(price))
    if category is not None:
        product.categories.add(category)
    if merchant is not None:
        MallListing.objects.filter(product=product).update(merchant=merchant)
    return product, sku


def _buy(user, items, coupon_user_id=None):
    """items: [(product, sku, qty)]；重新取商品实例避免反向一对一缓存。"""
    Channel.objects.get_or_create(code='mall', defaults={'name': '商城'})
    validated = [
        {'product': Product.objects.get(pk=p.pk), 'sku': sku, 'quantity': qty}
        for p, sku, qty in items
    ]
    return create_order(
        user=user, validated_items=validated, channel_code='mall',
        receiver=RECEIVER, payment_method='alipay', coupon_user_id=coupon_user_id,
    )


def _deliver(order):
    pay_order(order)
    complete_order(order)
    return Order.objects.get(pk=order.pk)


class CommissionRuleServiceTest(TestCase):
    def test_create_default_rule(self):
        rule = create_commission_rule(name='默认规则', rate=Decimal('0.03'))
        self.assertIsNone(rule.category)
        self.assertTrue(rule.is_active)

    def test_create_category_rule(self):
        category = _category('数码')
        rule = create_commission_rule(name='数码规则', category=category, rate=Decimal('0.05'))
        self.assertEqual(rule.category_id, category.pk)

    def test_duplicate_category_rejected(self):
        category = _category('数码')
        create_commission_rule(name='规则一', category=category, rate=Decimal('0.05'))
        with self.assertRaisesMessage(SettlementError, '已存在'):
            create_commission_rule(name='规则二', category=category, rate=Decimal('0.08'))

    def test_duplicate_default_rejected(self):
        create_commission_rule(name='默认一', rate=Decimal('0.03'))
        with self.assertRaises(SettlementError):
            create_commission_rule(name='默认二', rate=Decimal('0.04'))

    def test_update_rule_keeps_own_category(self):
        category = _category('数码')
        rule = create_commission_rule(name='规则', category=category, rate=Decimal('0.05'))
        updated = update_commission_rule(rule, rate=Decimal('0.06'))
        self.assertEqual(updated.rate, Decimal('0.06'))

    def test_update_rule_to_occupied_category_rejected(self):
        cat_a = _category('类目A')
        cat_b = _category('类目B')
        create_commission_rule(name='A规则', category=cat_a, rate=Decimal('0.05'))
        rule_b = create_commission_rule(name='B规则', category=cat_b, rate=Decimal('0.05'))
        with self.assertRaises(SettlementError):
            update_commission_rule(rule_b, category=cat_a)


class ResolveRateTest(TestCase):
    def setUp(self):
        self.root = _category('服饰')
        self.child = _category('童装', parent=self.root)
        self.product, _ = _product('卫衣', '100.00', category=self.child)

    def test_merchant_override_wins(self):
        create_commission_rule(name='服饰规则', category=self.root, rate=Decimal('0.05'))
        merchant = create_merchant(name='商家', commission_rate=Decimal('0.02'))
        self.assertEqual(resolve_rate(self.product, merchant), Decimal('0.02'))

    def test_category_chain_hit(self):
        create_commission_rule(name='服饰规则', category=self.root, rate=Decimal('0.05'))
        self.assertEqual(resolve_rate(self.product), Decimal('0.05'))

    def test_child_rule_beats_parent(self):
        create_commission_rule(name='服饰规则', category=self.root, rate=Decimal('0.05'))
        create_commission_rule(name='童装规则', category=self.child, rate=Decimal('0.08'))
        self.assertEqual(resolve_rate(self.product), Decimal('0.08'))

    def test_default_rule_fallback(self):
        create_commission_rule(name='默认规则', rate=Decimal('0.03'))
        self.assertEqual(resolve_rate(self.product), Decimal('0.03'))

    def test_no_rule_returns_zero(self):
        self.assertEqual(resolve_rate(self.product), Decimal('0'))

    def test_inactive_rule_skipped(self):
        create_commission_rule(name='服饰规则', category=self.root, rate=Decimal('0.05'), is_active=False)
        create_commission_rule(name='默认规则', rate=Decimal('0.03'))
        self.assertEqual(resolve_rate(self.product), Decimal('0.03'))

    def test_merchant_without_override_falls_back_to_category(self):
        create_commission_rule(name='服饰规则', category=self.root, rate=Decimal('0.05'))
        merchant = create_merchant(name='无覆盖商家')
        self.assertEqual(resolve_rate(self.product, merchant), Decimal('0.05'))


class CommissionComputeTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='buyer', password='x')

    def test_weighted_by_category_share(self):
        cat_a = _category('甲类目')
        cat_b = _category('乙类目')
        create_commission_rule(name='甲规则', category=cat_a, rate=Decimal('0.05'))
        create_commission_rule(name='乙规则', category=cat_b, rate=Decimal('0.10'))
        p1, s1 = _product('甲商品', '30.00', category=cat_a)
        p2, s2 = _product('乙商品', '10.00', category=cat_b)
        order = _buy(self.user, [(p1, s1, 1), (p2, s2, 1)])
        commission, rate = compute_order_commission(order)
        self.assertEqual(commission, Decimal('2.50'))  # 30*5% + 10*10%
        self.assertEqual(rate, Decimal('0.0625'))

    def test_discounted_base_allocated_by_share(self):
        cat_a = _category('甲类目')
        cat_b = _category('乙类目')
        create_commission_rule(name='甲规则', category=cat_a, rate=Decimal('0.05'))
        create_commission_rule(name='乙规则', category=cat_b, rate=Decimal('0.10'))
        p1, s1 = _product('甲商品', '30.00', category=cat_a)
        p2, s2 = _product('乙商品', '10.00', category=cat_b)
        now = timezone.now()
        coupon = Coupon.objects.create(
            name='满减6元', code='E2E-P44-C6', type='discount', value=Decimal('6.00'),
            min_order_amount=Decimal('0'), status='active',
            start_at=now - timedelta(days=1), end_at=now + timedelta(days=7),
        )
        cou = CouponUser.objects.create(user=self.user, coupon=coupon)
        order = _buy(self.user, [(p1, s1, 1), (p2, s2, 1)], coupon_user_id=cou.pk)
        self.assertEqual(order.final_amount, Decimal('34.00'))
        commission, _ = compute_order_commission(order)
        # 折后分摊 25.50 / 8.50 → 1.28 + 0.85
        self.assertEqual(commission, Decimal('2.13'))

    def test_merchant_override_uses_single_rate(self):
        cat_a = _category('甲类目')
        cat_b = _category('乙类目')
        create_commission_rule(name='甲规则', category=cat_a, rate=Decimal('0.05'))
        create_commission_rule(name='乙规则', category=cat_b, rate=Decimal('0.10'))
        merchant = create_merchant(name='覆盖商家', commission_rate=Decimal('0.02'))
        p1, s1 = _product('甲商品', '30.00', category=cat_a, merchant=merchant)
        p2, s2 = _product('乙商品', '10.00', category=cat_b, merchant=merchant)
        order = _buy(self.user, [(p1, s1, 1), (p2, s2, 1)])
        commission, rate = compute_order_commission(order)
        self.assertEqual(commission, Decimal('0.80'))  # 40 * 2%
        self.assertEqual(rate, Decimal('0.02'))

    def test_no_rule_commission_zero(self):
        p1, s1 = _product('无规则商品', '50.00')
        order = _buy(self.user, [(p1, s1, 1)])
        commission, rate = compute_order_commission(order)
        self.assertEqual(commission, Decimal('0'))
        self.assertEqual(rate, Decimal('0'))


class LedgerHookTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='buyer', password='x')
        self.merchant = approve_merchant(create_merchant(name='入驻商甲'))
        self.category = _category('甲类目')
        create_commission_rule(name='甲规则', category=self.category, rate=Decimal('0.05'))

    def test_delivered_records_sale_entry(self):
        product, sku = _product('甲商品', '20.00', category=self.category, merchant=self.merchant)
        order = _deliver(_buy(self.user, [(product, sku, 2)]))
        entry = SettlementEntry.objects.get(order=order, type='sale')
        self.assertEqual(entry.merchant_id, self.merchant.pk)
        self.assertEqual(entry.amount, Decimal('40.00'))
        self.assertEqual(entry.commission, Decimal('2.00'))
        self.assertEqual(entry.rate_snapshot, Decimal('0.0500'))
        self.assertEqual(entry.order_number, order.order_number)
        self.assertIsNone(entry.settlement)

    def test_self_operated_delivered_no_entry(self):
        product, sku = _product('自营商品', '20.00', category=self.category)
        order = _deliver(_buy(self.user, [(product, sku, 1)]))
        self.assertFalse(SettlementEntry.objects.filter(order=order).exists())

    def test_record_sale_idempotent(self):
        product, sku = _product('甲商品', '20.00', category=self.category, merchant=self.merchant)
        order = _deliver(_buy(self.user, [(product, sku, 1)]))
        self.assertIsNone(record_sale_entries(order))
        self.assertEqual(SettlementEntry.objects.filter(order=order, type='sale').count(), 1)

    def test_split_order_only_merchant_sub_orders_recorded(self):
        other = approve_merchant(create_merchant(name='入驻商乙'))
        p1, s1 = _product('甲商品', '20.00', category=self.category, merchant=self.merchant)
        p2, s2 = _product('乙商品', '30.00', category=self.category, merchant=other)
        p3, s3 = _product('自营商品', '10.00', category=self.category)
        order = _buy(self.user, [(p1, s1, 1), (p2, s2, 1), (p3, s3, 1)])
        pay_order(order)
        self.assertEqual(len(order.sub_orders.all()), 3)
        for sub in order.sub_orders.all():
            complete_order(sub)
        self.assertEqual(SettlementEntry.objects.filter(order=order).count(), 0)
        entries = SettlementEntry.objects.filter(order__parent_order=order)
        self.assertEqual(entries.count(), 2)
        self.assertSetEqual(
            set(entries.values_list('merchant_id', flat=True)),
            {self.merchant.pk, other.pk},
        )

    def test_refund_after_deliver_negates_sale(self):
        product, sku = _product('甲商品', '20.00', category=self.category, merchant=self.merchant)
        order = _deliver(_buy(self.user, [(product, sku, 1)]))
        refund_order(order)
        refund_entry = SettlementEntry.objects.get(order=order, type='refund')
        self.assertEqual(refund_entry.amount, Decimal('-20.00'))
        self.assertEqual(refund_entry.commission, Decimal('-1.00'))
        self.assertEqual(refund_entry.rate_snapshot, Decimal('0.0500'))

    def test_refund_without_sale_records_nothing(self):
        product, sku = _product('甲商品', '20.00', category=self.category, merchant=self.merchant)
        order = _buy(self.user, [(product, sku, 1)])
        pay_order(order)
        refund_order(order)
        self.assertFalse(SettlementEntry.objects.filter(order=order).exists())

    def test_record_refund_idempotent(self):
        product, sku = _product('甲商品', '20.00', category=self.category, merchant=self.merchant)
        order = _deliver(_buy(self.user, [(product, sku, 1)]))
        refund_order(order)
        self.assertIsNone(record_refund_entries(order))
        self.assertEqual(SettlementEntry.objects.filter(order=order, type='refund').count(), 1)


class GenerateSettlementTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='buyer', password='x')
        self.admin = User.objects.create_superuser(username='boss', password='x')
        self.merchant = approve_merchant(create_merchant(name='入驻商甲'))
        self.category = _category('甲类目')
        create_commission_rule(name='甲规则', category=self.category, rate=Decimal('0.05'))
        self.today = timezone.localdate()

    def _seed_order(self, price='20.00', qty=1):
        product, sku = _product(f'商品{price}', price, category=self.category, merchant=self.merchant)
        return _deliver(_buy(self.user, [(product, sku, qty)]))

    def test_generate_aggregates_and_attaches(self):
        self._seed_order('20.00', 2)
        settlement = generate_settlement(self.merchant, self.today, self.today, operator=self.admin)
        self.assertTrue(settlement.number.startswith('ST'))
        self.assertEqual(settlement.total_sales, Decimal('40.00'))
        self.assertEqual(settlement.platform_commission, Decimal('2.00'))
        self.assertEqual(settlement.refund_amount, Decimal('0'))
        self.assertEqual(settlement.settlement_amount, Decimal('38.00'))
        self.assertEqual(settlement.status, 'pending')
        self.assertEqual(settlement.created_by_id, self.admin.pk)
        entry = SettlementEntry.objects.get(order__settlement_entries__settlement=settlement, type='sale')
        self.assertEqual(entry.settlement_id, settlement.pk)

    def test_generate_duplicate_period_rejected(self):
        self._seed_order()
        generate_settlement(self.merchant, self.today, self.today)
        with self.assertRaisesMessage(SettlementError, '已存在结算单'):
            generate_settlement(self.merchant, self.today, self.today)

    def test_generate_without_entries_rejected(self):
        with self.assertRaisesMessage(SettlementError, '没有未结算台账'):
            generate_settlement(self.merchant, self.today, self.today)

    def test_generate_invalid_period_rejected(self):
        self._seed_order()
        with self.assertRaisesMessage(SettlementError, '不合法'):
            generate_settlement(self.merchant, self.today, self.today - timedelta(days=1))

    def test_refund_rolls_into_next_period(self):
        order = self._seed_order('20.00', 1)
        sale = SettlementEntry.objects.get(order=order, type='sale')
        SettlementEntry.objects.filter(pk=sale.pk).update(created_at=timezone.now() - timedelta(days=5))
        first = generate_settlement(self.merchant, self.today - timedelta(days=6), self.today - timedelta(days=1))
        self.assertEqual(first.total_sales, Decimal('20.00'))
        refund_order(order)
        refund_entry = SettlementEntry.objects.get(order=order, type='refund')
        self.assertIsNone(refund_entry.settlement_id)
        second = generate_settlement(self.merchant, self.today, self.today)
        self.assertEqual(second.total_sales, Decimal('0'))
        self.assertEqual(second.refund_amount, Decimal('20.00'))
        self.assertEqual(second.platform_commission, Decimal('-1.00'))
        self.assertEqual(second.settlement_amount, Decimal('-19.00'))

    def test_settled_entries_not_picked_again(self):
        self._seed_order()
        generate_settlement(self.merchant, self.today, self.today)
        with self.assertRaises(SettlementError):
            generate_settlement(self.merchant, self.today, self.today + timedelta(days=1))

    def test_status_machine(self):
        self._seed_order()
        settlement = generate_settlement(self.merchant, self.today, self.today)
        with self.assertRaises(SettlementError):
            pay_settlement(settlement)
        confirmed = confirm_settlement(settlement)
        self.assertEqual(confirmed.status, 'confirmed')
        self.assertIsNotNone(confirmed.confirmed_at)
        with self.assertRaises(SettlementError):
            confirm_settlement(confirmed)
        paid = pay_settlement(confirmed)
        self.assertEqual(paid.status, 'paid')
        self.assertIsNotNone(paid.paid_at)


class SettlementApiTest(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(username='admin', password='x')
        self.plain = User.objects.create_user(username='plain', password='x')
        self.merchant = approve_merchant(create_merchant(name='入驻商甲'))
        self.category = _category('甲类目')
        self.today = timezone.localdate()
        self.client = APIClient()
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {Token.objects.create(user=self.admin).key}')
        self.plain_client = APIClient()
        self.plain_client.credentials(HTTP_AUTHORIZATION=f'Token {Token.objects.create(user=self.plain).key}')

    def test_anonymous_401(self):
        resp = APIClient().get('/api/settlement/commission-rules/')
        self.assertEqual(resp.status_code, 401)

    def test_plain_user_403(self):
        resp = self.plain_client.get('/api/settlement/commission-rules/')
        self.assertEqual(resp.status_code, 403)
        resp = self.plain_client.get('/api/settlement/settlements/')
        self.assertEqual(resp.status_code, 403)
        resp = self.plain_client.get('/api/settlement/transactions/')
        self.assertEqual(resp.status_code, 403)

    def test_rule_crud_via_api(self):
        resp = self.client.post('/api/settlement/commission-rules/', {
            'name': '甲规则', 'category': self.category.pk, 'rate': '0.05',
        }, format='json')
        self.assertEqual(resp.status_code, 201, resp.data)
        rule_id = resp.data['id']
        self.assertEqual(resp.data['category_name'], '甲类目')
        resp = self.client.get('/api/settlement/commission-rules/')
        self.assertEqual(len(resp.data), 1)
        resp = self.client.put(f'/api/settlement/commission-rules/{rule_id}/', {
            'rate': '0.06',
        }, format='json')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['rate'], '0.0600')
        resp = self.client.post('/api/settlement/commission-rules/', {
            'name': '重复规则', 'category': self.category.pk, 'rate': '0.08',
        }, format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('已存在', resp.data['error'])
        resp = self.client.delete(f'/api/settlement/commission-rules/{rule_id}/')
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(CommissionRule.objects.filter(pk=rule_id).exists())

    def test_rule_invalid_rate_400(self):
        resp = self.client.post('/api/settlement/commission-rules/', {
            'name': '超限规则', 'rate': '1.5',
        }, format='json')
        self.assertEqual(resp.status_code, 400)

    def _seed_delivered_order(self):
        buyer = User.objects.create_user(username='buyer', password='x')
        create_commission_rule(name='甲规则', category=self.category, rate=Decimal('0.05'))
        product, sku = _product('甲商品', '20.00', category=self.category, merchant=self.merchant)
        return _deliver(_buy(buyer, [(product, sku, 1)]))

    def test_generate_detail_confirm_pay_flow(self):
        self._seed_delivered_order()
        resp = self.client.post('/api/settlement/settlements/generate/', {
            'merchant_id': self.merchant.pk,
            'period_start': str(self.today), 'period_end': str(self.today),
        }, format='json')
        self.assertEqual(resp.status_code, 201, resp.data)
        settlement_id = resp.data['id']
        self.assertEqual(len(resp.data['entries']), 1)
        self.assertEqual(resp.data['entries'][0]['type'], 'sale')
        resp = self.client.post('/api/settlement/settlements/generate/', {
            'merchant_id': self.merchant.pk,
            'period_start': str(self.today), 'period_end': str(self.today),
        }, format='json')
        self.assertEqual(resp.status_code, 400)
        resp = self.client.put(f'/api/settlement/settlements/{settlement_id}/confirm/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['status'], 'confirmed')
        resp = self.client.put(f'/api/settlement/settlements/{settlement_id}/pay/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['status'], 'paid')
        resp = self.client.put(f'/api/settlement/settlements/{settlement_id}/confirm/')
        self.assertEqual(resp.status_code, 400)
        resp = self.client.get('/api/settlement/settlements/', {'status': 'paid'})
        self.assertEqual(resp.data['count'], 1)

    def test_generate_batch_skips_merchants_without_entries(self):
        self._seed_delivered_order()
        other = approve_merchant(create_merchant(name='入驻商乙'))
        resp = self.client.post('/api/settlement/settlements/generate/', {
            'period_start': str(self.today), 'period_end': str(self.today),
        }, format='json')
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(len(resp.data['created']), 1)
        skipped_names = [s['merchant'] for s in resp.data['skipped']]
        self.assertIn(other.name, skipped_names)

    def test_generate_bad_date_400_and_missing_merchant_404(self):
        resp = self.client.post('/api/settlement/settlements/generate/', {
            'merchant_id': self.merchant.pk, 'period_start': 'not-a-date', 'period_end': 'x',
        }, format='json')
        self.assertEqual(resp.status_code, 400)
        resp = self.client.post('/api/settlement/settlements/generate/', {
            'merchant_id': 999999, 'period_start': str(self.today), 'period_end': str(self.today),
        }, format='json')
        self.assertEqual(resp.status_code, 404)

    def test_transactions_list_filters(self):
        self._seed_delivered_order()
        resp = self.client.get('/api/settlement/transactions/')
        self.assertEqual(resp.data['count'], 1)
        row = resp.data['results'][0]
        self.assertEqual(row['type'], 'sale')
        self.assertEqual(row['type_label'], '销售')
        self.assertIsNone(row['settlement_number'])
        resp = self.client.get('/api/settlement/transactions/', {'settled': 'false'})
        self.assertEqual(resp.data['count'], 1)
        resp = self.client.get('/api/settlement/transactions/', {'settled': 'true'})
        self.assertEqual(resp.data['count'], 0)
        resp = self.client.get('/api/settlement/transactions/', {'type': 'refund'})
        self.assertEqual(resp.data['count'], 0)

    def test_delete_merchant_with_settlement_rejected(self):
        Settlement.objects.create(
            number='ST-TEST-GUARD', merchant=self.merchant,
            period_start=self.today, period_end=self.today,
        )
        with self.assertRaisesMessage(MerchantError, '结算单'):
            delete_merchant(self.merchant)

    def test_settlement_detail_404(self):
        resp = self.client.get('/api/settlement/settlements/999999/')
        self.assertEqual(resp.status_code, 404)
