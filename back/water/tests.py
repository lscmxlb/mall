from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase

from products.models import Product

from . import bucket_services, services
from .models import (
    BucketCredit,
    BucketDeposit,
    BucketInstance,
    BucketLeaseBilling,
    BucketLeaseCompany,
    BucketLeaseContract,
    BucketState,
    DepositLog,
    LeaseBillingStatus,
    TicketAccount,
    TicketLog,
)

User = get_user_model()


class WaterTestBase(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='water-user', password='x')
        self.product = Product.objects.create(
            title='17L 桶装水', content='test', created_by=self.user,
        )


class TicketLedgerTests(WaterTestBase):
    def test_buy_gift_verify_keep_equation(self):
        services.buy_ticket(self.user, self.product, 10, order_id=1, amount=100)
        services.gift_ticket(self.user, self.product, 10, order_id=1)
        services.verify_ticket(self.user, self.product, 3, order_id=2)

        account = TicketAccount.objects.get(user=self.user, product=self.product)
        self.assertEqual(account.total_buckets, 20)
        self.assertEqual(account.used_buckets, 3)
        self.assertEqual(account.remaining_buckets, 17)
        self.assertEqual(account.remaining_buckets, account.total_buckets - account.used_buckets)
        self.assertEqual(account.logs.count(), 3)
        self.assertEqual(account.logs.get(type=1).before_buckets, 0)
        self.assertEqual(account.logs.get(type=1).after_buckets, 10)

    def test_negative_remaining_is_allowed(self):
        services.buy_ticket(self.user, self.product, 2, order_id=1)
        services.verify_ticket(self.user, self.product, 5, order_id=2)
        account = TicketAccount.objects.get(user=self.user, product=self.product)
        self.assertEqual(account.remaining_buckets, -3)
        self.assertEqual(account.available_buckets, 0)

    def test_idempotent_source(self):
        services.buy_ticket(self.user, self.product, 5, order_id=1, source_id=99)
        log, created = services.buy_ticket(self.user, self.product, 5, order_id=1, source_id=99)
        self.assertFalse(created)
        self.assertEqual(log.change_buckets, 5)
        account = TicketAccount.objects.get(user=self.user, product=self.product)
        self.assertEqual(account.remaining_buckets, 5)
        self.assertEqual(TicketLog.objects.filter(source_type=1, source_id=99).count(), 1)

    def test_recompute_matches_ledger(self):
        services.buy_ticket(self.user, self.product, 10, order_id=1)
        services.verify_ticket(self.user, self.product, 4, order_id=2)
        account = TicketAccount.objects.get(user=self.user, product=self.product)
        diff = services.account_diff(account)
        self.assertEqual(diff['diff'], {
            'total_buckets': 0, 'used_buckets': 0, 'remaining_buckets': 0,
        })


class DepositAndDebtTests(WaterTestBase):
    def test_deposit_payment(self):
        deposit, paid_total = services.record_deposit_payment(
            self.user, count=2, amount=Decimal('60.00'), pay_type='weixin',
        )
        self.assertEqual(deposit.status, 1)
        self.assertEqual(paid_total, Decimal('60.00'))

    def test_bucket_debt(self):
        debt = services.record_bucket_debt(
            self.user, order_id=10, delivery_buckets=10, deposit_count=4,
            product=self.product,
        )
        self.assertEqual(debt.debt_buckets, 6)
        self.assertEqual(debt.debt_amount, Decimal('180.00'))
        debt, changed = services.pay_bucket_debt(debt)
        self.assertTrue(changed)
        self.assertEqual(debt.status, 1)
        debt, changed = services.pay_bucket_debt(debt)
        self.assertFalse(changed)
        self.assertTrue(BucketDeposit.objects.filter(
            user=self.user, order_id=10, deposit_count=6,
        ).exists())
        self.assertEqual(
            services.outstanding_deposit_count(self.user)['remaining'], 6,
        )

    def test_deposit_refund_reduces_outstanding(self):
        services.record_deposit_payment(
            self.user, count=3, amount=Decimal('90.00'),
        )
        log = services.refund_deposit(
            self.user, count=1, amount=Decimal('30.00'),
        )
        self.assertEqual(log.bucket_count, -1)
        balance = services.outstanding_deposit_count(self.user)
        self.assertEqual(balance['paid'], 3)
        self.assertEqual(balance['refunded'], 1)
        self.assertEqual(balance['remaining'], 2)
        with self.assertRaises(ValueError):
            services.refund_deposit(self.user, count=3, amount=Decimal('90.00'))

    def test_grant_and_reserve_pool_credit(self):
        pool = services.grant_credit(self.user, 5, self.product)
        self.assertEqual(pool.credit_total, 5)
        result = services.reserve_pool_credit(pool, 3)
        self.assertEqual(result['reserved'], 3)
        self.assertEqual(result['shortfall'], 0)
        pool.refresh_from_db()
        self.assertEqual(pool.credit_used, 3)
        self.assertEqual(services.release_credit(pool, 2), 2)
        pool.refresh_from_db()
        self.assertEqual(pool.credit_used, 1)
        self.assertEqual(pool.available, 4)

    def test_credit_reserve_and_release(self):
        from .models import BucketCredit
        pool = BucketCredit.objects.create(user=self.user, credit_total=5)
        result = services.reserve_credit(self.user, 3, self.product)
        self.assertEqual(result['reserved'], 3)
        pool.refresh_from_db()
        self.assertEqual(pool.credit_used, 3)
        self.assertEqual(services.release_credit(pool, 2), 2)
        pool.refresh_from_db()
        self.assertEqual(pool.credit_used, 1)


class BucketLifecycleTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='bucket-user', password='x')
        self.company = BucketLeaseCompany.objects.create(company_name='租赁公司A')
        self.contract = BucketLeaseContract.objects.create(
            contract_no='C001', lease_company=self.company, bucket_count=3,
            unit_price_daily=Decimal('0.50'), start_date=date.today(), status=1,
        )

    def test_register_and_full_cycle(self):
        buckets = bucket_services.register_bucket_batch(
            self.company, count=3, contract=self.contract,
        )
        self.assertEqual(len(buckets), 3)
        self.assertEqual(len({b.bucket_no for b in buckets}), 3)
        self.company.refresh_from_db()
        self.assertEqual(self.company.current_holding, 3)

        bucket = buckets[0]
        for state in (
            BucketState.FACTORY_STOCK, BucketState.IN_TRANSIT,
            BucketState.STORE_STOCK, BucketState.WITH_CUSTOMER,
            BucketState.STORE_EMPTY, BucketState.RETURN_TRANSIT,
            BucketState.FACTORY_RETURN, BucketState.RETURNED,
        ):
            bucket, _ = bucket_services.transition_bucket(bucket, state, 'test')
        bucket.refresh_from_db()
        self.assertEqual(bucket.current_state, BucketState.RETURNED)
        self.assertEqual(bucket.cycle_count, 1)
        self.assertIsNotNone(bucket.return_to_lease_time)
        self.assertEqual(bucket.lifecycle_logs.count(), 8)

    def test_invalid_transition_rejected(self):
        bucket = bucket_services.register_bucket_batch(self.company, count=1)[0]
        with self.assertRaises(ValueError):
            bucket_services.transition_bucket(bucket, BucketState.WITH_CUSTOMER, 'skip')

    def test_damaged_from_any_state(self):
        bucket = bucket_services.register_bucket_batch(self.company, count=1)[0]
        bucket, _ = bucket_services.mark_damaged(bucket)
        self.assertEqual(bucket.current_state, BucketState.DAMAGED)
        with self.assertRaises(ValueError):
            bucket_services.transition_bucket(bucket, BucketState.FACTORY_STOCK, 'x')

    def test_lease_billing(self):
        bucket_services.register_bucket_batch(self.company, count=3, contract=self.contract)
        billing = bucket_services.generate_lease_billing(
            self.contract, date.today(), date.today(),
        )
        self.assertEqual(billing.leased_count, 3)
        self.assertEqual(billing.billable_days, 1)
        self.assertEqual(billing.amount, Decimal('1.50'))
        billing = bucket_services.update_lease_billing_status(
            billing, LeaseBillingStatus.CONFIRMED, operator='admin',
        )
        self.assertEqual(billing.status, LeaseBillingStatus.CONFIRMED)
        billing = bucket_services.update_lease_billing_status(
            billing, LeaseBillingStatus.PAID, operator='admin',
        )
        self.assertEqual(billing.status, LeaseBillingStatus.PAID)
        with self.assertRaises(ValueError):
            bucket_services.update_lease_billing_status(
                billing, LeaseBillingStatus.VOID, operator='admin',
            )

    def _bucket_to_customer(self, bucket, customer):
        for state in (
            BucketState.FACTORY_STOCK, BucketState.IN_TRANSIT,
            BucketState.STORE_STOCK, BucketState.WITH_CUSTOMER,
        ):
            bucket, _ = bucket_services.transition_bucket(
                bucket, state, 'test', customer=customer if state == BucketState.WITH_CUSTOMER else None,
            )
        return bucket

    def test_batch_empty_return_refunds_deposit(self):
        buckets = bucket_services.register_bucket_batch(self.company, count=2)
        for bucket in buckets:
            self._bucket_to_customer(bucket, self.user)
        services.record_deposit_payment(
            self.user, count=2, amount=Decimal('60.00'),
        )

        result = bucket_services.batch_empty_return(
            [bucket.bucket_no for bucket in buckets], customer=self.user,
            operator=None, refund_deposit=True, refund_unit_price=Decimal('30.00'),
        )
        self.assertEqual(result['refund_count'], 2)
        self.assertIsNotNone(result['deposit_log'])
        self.assertEqual(result['deposit_log'].amount, Decimal('-60.00'))
        for row in result['returned']:
            row['bucket'].refresh_from_db()
            self.assertEqual(row['bucket'].current_state, BucketState.STORE_EMPTY)
            self.assertEqual(row['log'].event, '空桶回收')
        balance = services.outstanding_deposit_count(self.user)
        self.assertEqual(balance['remaining'], 0)

        with self.assertRaises(ValueError):
            bucket_services.batch_empty_return(
                [buckets[0].bucket_no], customer=self.user,
            )

    def test_empty_return_rejects_other_customer(self):
        other = User.objects.create_user(username='other-customer', password='x')
        bucket = bucket_services.register_bucket_batch(self.company, count=1)[0]
        self._bucket_to_customer(bucket, self.user)
        with self.assertRaises(ValueError):
            bucket_services.batch_empty_return(
                [bucket.bucket_no], customer=other,
            )

    def test_find_bucket_by_code(self):
        bucket = bucket_services.register_bucket_batch(self.company, count=1)[0]
        self.assertEqual(bucket_services.find_bucket(bucket.bucket_no).pk, bucket.pk)
        self.assertEqual(bucket_services.find_bucket(bucket.bucket_code).pk, bucket.pk)
        self.assertIsNone(bucket_services.find_bucket('UNKNOWN'))