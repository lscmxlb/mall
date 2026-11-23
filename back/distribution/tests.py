from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from products.models import Product

from . import services
from .models import (
    BrokerageLog,
    BrokerageLogType,
    BrokerageMode,
    BrokerageRule,
    SalesmanRecordType,
)

User = get_user_model()


class DistributionServiceTests(TestCase):
    def setUp(self):
        self.staff = User.objects.create_user(username='staff', password='x', is_staff=True)
        self.u1 = User.objects.create_user(username='u1', password='x')
        self.u2 = User.objects.create_user(username='u2', password='x')
        self.u3 = User.objects.create_user(username='u3', password='x')
        self.customer = User.objects.create_user(username='customer', password='x')
        self.product = Product.objects.create(title='17L 桶装水', content='test', created_by=self.staff)

    def rule(self, *, target_type=1, target_id=0, mode=BrokerageMode.UNIFORM, product=None, **kwargs):
        return BrokerageRule.objects.create(
            division_uid=10, target_type=target_type, target_id=target_id,
            base_product=product, brokerage_mode=mode,
            brokerage_per_bucket=kwargs.get('per_bucket', 0),
            brokerage_new=kwargs.get('new', 0),
            brokerage_repeat=kwargs.get('repeat', 0),
            brokerage_percent=kwargs.get('percent', 0),
        )

    def test_spread_bind_cycle_and_idempotent(self):
        relation, created = services.bind_spread(self.u1, self.u2)
        self.assertTrue(created)
        same, created_again = services.bind_spread(self.u1, self.u2)
        self.assertFalse(created_again)
        self.assertEqual(same.pk, relation.pk)
        with self.assertRaises(ValueError):
            services.bind_spread(self.u1, self.u3)
        with self.assertRaises(ValueError):
            services.bind_spread(self.u1, self.u1)
        services.bind_spread(self.u2, self.u3)
        with self.assertRaises(ValueError):
            services.bind_spread(self.u3, self.u1)
        self.assertEqual([u.pk for u in services.spread_chain(self.u1, 3)], [self.u2.pk, self.u3.pk])

    def test_rule_resolution_priority_and_calculation(self):
        default_rule = self.rule(mode=BrokerageMode.PERCENT, percent=10)
        member_rule = self.rule(target_type=2, target_id=self.u2.pk, per_bucket=2)
        level_rule = self.rule(target_type=1, target_id=5, per_bucket=3)
        product_rule = self.rule(target_type=2, target_id=self.u2.pk, per_bucket=4, product=self.product)

        self.assertEqual(
            services.resolve_brokerage_rule(10, product=self.product, member_uid=self.u2.pk).pk,
            product_rule.pk,
        )
        self.assertEqual(
            services.resolve_brokerage_rule(10, product=self.product, member_uid=self.u3.pk).pk,
            default_rule.pk,
        )
        self.assertEqual(
            services.resolve_brokerage_rule(10, member_uid=self.u3.pk, level_id=5).pk,
            level_rule.pk,
        )
        self.assertEqual(services.calculate_commission(member_rule, buckets=5), Decimal('10.00'))
        new_repeat = self.rule(mode=BrokerageMode.NEW_REPEAT, new=2, repeat=1)
        self.assertEqual(services.calculate_commission(new_repeat, buckets=5, is_new=True), Decimal('10.00'))
        self.assertEqual(services.calculate_commission(new_repeat, buckets=5, is_new=False), Decimal('5.00'))
        self.assertEqual(services.calculate_commission(default_rule, base_amount=200), Decimal('20.00'))

    def test_accrue_freeze_release_and_summary(self):
        log, created = services.accrue_commission(
            self.u2, 10, source_type='order', source_id=100, title='订单佣金',
        )
        self.assertTrue(created)
        self.assertEqual(log.balance, Decimal('10.00'))
        later = timezone.now() + timedelta(days=3)
        frozen_log, created = services.accrue_commission(
            self.u2, 30, source_type='order', source_id=101, frozen_until=later,
        )
        self.assertTrue(created)
        self.assertEqual(services.available_balance(self.u2), Decimal('10.00'))
        self.assertEqual(services.frozen_balance(self.u2), Decimal('30.00'))
        self.assertEqual(services.total_balance(self.u2), Decimal('40.00'))

        self.assertEqual(services.release_frozen(now=later + timedelta(seconds=1)), 1)
        frozen_log.refresh_from_db()
        self.assertIsNone(frozen_log.frozen_time)
        self.assertEqual(services.available_balance(self.u2), Decimal('40.00'))
        self.assertEqual(services.frozen_balance(self.u2), Decimal('0.00'))

    def test_clawback_partial_and_debt_repay(self):
        services.accrue_commission(self.u3, 20, source_type='order', source_id=200)
        log, debt = services.clawback_commission(
            self.u3, 25, order_sn='SO200', refund_ref='R200', refund_id=200,
        )
        self.assertEqual(log.number, Decimal('-20.00'))
        self.assertEqual(debt.debt_amount, Decimal('5.00'))
        self.assertEqual(services.available_balance(self.u3), Decimal('0.00'))

        same_log, same_debt = services.clawback_commission(
            self.u3, 25, order_sn='SO200', refund_ref='R200', refund_id=200,
        )
        self.assertEqual(same_log.pk, log.pk)
        self.assertEqual(same_debt.debt_amount, Decimal('5.00'))
        self.assertEqual(BrokerageLog.objects.filter(user=self.u3, log_type=BrokerageLogType.REFUND).count(), 1)

        debt = services.repay_brokerage_debt(debt, 5)
        self.assertEqual(debt.status, 1)
        self.assertEqual(debt.repaid_amount, Decimal('5.00'))

    def test_apply_order_commission_idempotent(self):
        self.rule(target_type=2, target_id=self.u2.pk, per_bucket=2)
        log, created = services.apply_order_commission(
            self.u2, self.product, buckets=5, division_uid=10,
            order_sn='WD001', order_id=301,
        )
        self.assertTrue(created)
        self.assertEqual(log.number, Decimal('10.00'))
        same, created_again = services.apply_order_commission(
            self.u2, self.product, buckets=5, division_uid=10,
            order_sn='WD001', order_id=301,
        )
        self.assertFalse(created_again)
        self.assertEqual(same.pk, log.pk)

        none, created_none = services.apply_order_commission(
            self.customer, self.product, buckets=5, division_uid=99,
            order_sn='WD002', order_id=302,
        )
        self.assertIsNone(none)
        self.assertFalse(created_none)

    def test_salesman_gift_and_recovery_idempotent(self):
        gift, created = services.record_salesman_gift(
            self.u2, order_sn='SO1', order_id=11, customer=self.customer,
            customer_name='客户甲', bucket_num=3, promo_fee=6,
        )
        self.assertTrue(created)
        self.assertEqual(gift.record_type, SalesmanRecordType.GIFT)
        self.assertEqual(gift.debt_bucket, 3)
        same, created_again = services.record_salesman_gift(
            self.u2, order_sn='SO1', order_id=11, customer=self.customer,
            customer_name='客户甲', bucket_num=3, promo_fee=6,
        )
        self.assertFalse(created_again)
        self.assertEqual(same.pk, gift.pk)

        recovery, created = services.record_salesman_recovery(
            self.u2, refund_ref='BR1', refund_id=22, customer=self.customer,
            customer_name='客户甲', debt_bucket=2,
        )
        self.assertTrue(created)
        self.assertEqual(recovery.debt_bucket, -2)

    def test_apply_flow_and_leader_chain(self):
        spread_apply = services.submit_spread_apply(
            self.u1, real_name='张三', phone='13800000000', apply_leader=True,
            leader_area='南山区',
        )
        apply, leader_apply = services.audit_spread_apply(
            spread_apply, approve=True, auditor=self.staff,
        )
        self.assertEqual(apply.status, 1)
        self.assertIsNotNone(leader_apply)
        self.assertEqual(leader_apply.applicant, self.u1)

        apply2 = services.submit_leader_apply(
            self.u2, name='李四', phone='13900000000', area='福田区', supervisor=self.staff,
        )
        apply2 = services.audit_leader_apply(apply2, approve=False, auditor=self.staff, remark='区域已满')
        self.assertEqual(apply2.status, 2)
        self.assertEqual(apply2.audit_remark, '区域已满')

        group = services.submit_group_leader_apply(self.u3, apply_type=1, payload={'name': '网点A'})
        group = services.audit_group_leader_apply(group, approve=True, auditor=self.staff)
        self.assertEqual(group.status, 1)

        with self.assertRaises(ValueError):
            services.submit_group_leader_apply(self.u3, apply_type=2)