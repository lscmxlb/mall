from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from orders.models import Channel, Order

from . import services
from .models import (
    AmountMode,
    CompanyBalance,
    DepositCustody,
    SplitAccount,
    SplitOrderStatus,
    SplitRecord,
    SplitRefundLog,
    SplitRule,
    SplitRuleItem,
    YsepayBankStatement,
    YsepayDivLog,
)

User = get_user_model()


class SplitTestBase(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='customer', password='x')
        self.channel = Channel.objects.create(code='water', name='水业务')
        self.order = Order.objects.create(
            user=self.user, channel=self.channel, order_number='O202611230001',
            total_amount=Decimal('100.00'), final_amount=Decimal('100.00'),
            payment_method='wechat',
        )
        services.ensure_fund_pools()
        self.company_a = SplitAccount.objects.create(
            account_name='A贸易公司', account_type=1, withdraw_fee_rate=Decimal('0.0100'),
        )
        self.company_b = SplitAccount.objects.create(
            account_name='B配送公司', account_type=1, withdraw_fee_rate=Decimal('0.0100'),
        )
        self.person_c = SplitAccount.objects.create(
            account_name='业务员C', account_type=2, withdraw_fee_rate=Decimal('0.0000'),
        )
        self.rule = SplitRule.objects.create(rule_name='默认水业务规则')
        SplitRuleItem.objects.create(
            rule=self.rule, account=self.company_a, fund_pool_code='water_fee',
            amount_mode=AmountMode.PERCENT, amount_value=Decimal('50'), sort=1,
        )
        SplitRuleItem.objects.create(
            rule=self.rule, account=self.company_b, fund_pool_code='water_fee',
            amount_mode=AmountMode.PERCENT, amount_value=Decimal('50'), sort=2,
        )
        SplitRuleItem.objects.create(
            rule=self.rule, account=self.person_c, fund_pool_code='delivery_fee',
            amount_mode=AmountMode.FIXED, amount_value=Decimal('10'), sort=3,
        )
        SplitRuleItem.objects.create(
            rule=self.rule, account=self.company_a, fund_pool_code='deposit',
            amount_mode=AmountMode.PERCENT, amount_value=Decimal('100'),
            is_custody=True, sort=4,
        )

    def make_split(self):
        split_order, created = services.create_split_order(
            order=self.order, total_amount=Decimal('100.00'),
            pool_amounts={'water_fee': 80, 'delivery_fee': 10, 'deposit': 10},
            rule=self.rule,
        )
        self.assertTrue(created)
        return split_order


class SplitOrderTests(SplitTestBase):
    def test_split_records_and_balances(self):
        split_order = self.make_split()
        self.assertEqual(split_order.records.count(), 4)
        record_a = split_order.records.get(account=self.company_a, fund_pool_code='water_fee')
        self.assertEqual(record_a.gross_amount, Decimal('40.0000'))
        self.assertEqual(record_a.fee_amount, Decimal('0.4000'))
        self.assertEqual(record_a.net_amount, Decimal('39.6000'))
        custody = split_order.records.get(fund_pool_code='deposit')
        self.assertTrue(custody.is_custody)
        self.assertEqual(custody.fee_amount, Decimal('0'))

        balance_a = CompanyBalance.objects.get(account=self.company_a)
        self.assertEqual(balance_a.balance, Decimal('39.60'))
        balance_c = CompanyBalance.objects.get(account=self.person_c)
        self.assertEqual(balance_c.balance, Decimal('10.00'))

        duplicate, created = services.create_split_order(
            order=self.order, total_amount=Decimal('100.00'), pool_amounts={}, rule=self.rule,
        )
        self.assertFalse(created)
        self.assertEqual(duplicate.pk, split_order.pk)

    def test_settle_and_refund(self):
        split_order = self.make_split()
        logs, created = services.settle_split_order(split_order, operator='admin')
        self.assertTrue(created)
        self.assertEqual(len(logs), 3)
        split_order.refresh_from_db()
        self.assertEqual(split_order.status, SplitOrderStatus.SETTLED)
        self.assertFalse(split_order.records.filter(settle_status=0, is_custody=False).exists())
        balance_a = CompanyBalance.objects.get(account=self.company_a)
        self.assertEqual(balance_a.total_settled, Decimal('39.60'))
        self.assertEqual(balance_a.balance, Decimal('0.00'))

        _, created = services.settle_split_order(split_order, operator='admin')
        self.assertFalse(created)

        log, created = services.refund_split_order(split_order, refund_price=Decimal('50.00'), refund_id=1)
        self.assertTrue(created)
        self.assertEqual(log.cum_ratio, Decimal('0.500000'))
        balance_a.refresh_from_db()
        self.assertEqual(balance_a.total_settled, Decimal('19.80'))

        log2, created = services.refund_split_order(split_order, refund_price=Decimal('50.00'), refund_id=2)
        self.assertTrue(created)
        self.assertTrue(log2.is_full)
        split_order.refresh_from_db()
        self.assertEqual(split_order.status, SplitOrderStatus.REFUNDED)
        self.assertEqual(SplitRefundLog.objects.filter(split_order=split_order).count(), 2)

        log3, created = services.refund_split_order(split_order, refund_price=Decimal('50.00'), refund_id=2)
        self.assertFalse(created)
        self.assertEqual(log3.pk, log2.pk)

    def test_daily_report(self):
        self.make_split()
        reports = services.build_daily_report(timezone.localdate())
        self.assertGreaterEqual(len(reports), 1)
        aggregate = [r for r in reports if r.region_key == 0][0]
        self.assertEqual(aggregate.order_count, 1)
        self.assertEqual(aggregate.split_amount, Decimal('100.00'))
        self.assertIn('A贸易公司', aggregate.payload)


class DepositCustodyTests(SplitTestBase):
    def test_custody_and_partial_refund(self):
        custody, created = services.record_deposit_custody(
            account=self.company_a, user=self.user, order=self.order,
            deposit_count=1, deposit_amount=Decimal('30.00'),
        )
        self.assertTrue(created)
        custody, created = services.record_deposit_custody(
            account=self.company_a, user=self.user, order=self.order,
            deposit_count=1, deposit_amount=Decimal('30.00'),
        )
        self.assertFalse(created)
        self.assertEqual(DepositCustody.objects.count(), 1)

        custody, _ = services.refund_deposit_custody(custody, amount=Decimal('10.00'))
        self.assertEqual(custody.returned_amount, Decimal('10.00'))
        self.assertEqual(custody.status, DepositCustody.Status.CUSTODY)
        custody, _ = services.refund_deposit_custody(custody, amount=Decimal('30.00'))
        self.assertEqual(custody.returned_amount, Decimal('30.00'))
        self.assertEqual(custody.status, DepositCustody.Status.RETURNED)


class YsepayTests(SplitTestBase):
    def test_bank_import(self):
        batch, statements = services.import_bank_statements(
            merc_id='826000000000001', period='2026-11',
            rows=[
                {'trade_date': '2026-11-22', 'direction': 1, 'amount': 10000, 'fee': 25, 'net_amount': 9975},
                {'trade_date': '2026-11-22', 'direction': 2, 'amount': 3000, 'fee': 0, 'net_amount': 3000},
            ],
        )
        self.assertEqual(batch.row_total, 2)
        self.assertEqual(batch.income_count, 1)
        self.assertEqual(batch.income_amount, 10000)
        self.assertEqual(batch.expense_amount, 3000)
        self.assertEqual(YsepayBankStatement.objects.count(), 2)

    def test_div_log(self):
        split_order = self.make_split()
        div, created = services.register_div_log(
            split_order, out_order_id='YS202611230001', payee_merc_id='826000000000001',
            shop_date='20261123',
        )
        self.assertTrue(created)
        self.assertGreater(div.div_total, 0)
        services.mark_div_result(div, status=3, sub_code='0000', sub_msg='成功')
        div.refresh_from_db()
        self.assertEqual(div.status, 3)