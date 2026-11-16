"""M3-7 订阅：类型、起租、周期计费开票、暂停/恢复/取消、批量补计费、API。"""
from datetime import date, timedelta
from decimal import Decimal

from django.utils import timezone
from rest_framework.test import APIClient

from finance.models import Receivable

from . import subscription_services as services
from .models import Subscription, SubscriptionBilling, SubscriptionType
from .tests import SalesBase


class SubscriptionBase(SalesBase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.stype = services.create_type(
            name='云服务月付', product=cls.product,
            period_unit=SubscriptionType.PeriodUnit.MONTH, period_count=1,
            price=Decimal('100'), tax_rate=Decimal('0.13'), operator=cls.admin,
        )

    def make_subscription(self, **kwargs):
        defaults = {
            'partner': self.customer,
            'subscription_type': self.stype,
            'start_date': date(2035, 1, 1),
            'quantity': Decimal('1'),
            'operator': self.admin,
        }
        defaults.update(kwargs)
        return services.create_subscription(**defaults)


class SubscriptionTypeTest(SubscriptionBase):
    def test_create_type(self):
        stype = services.create_type(
            name='年度服务', product=self.product,
            period_unit=SubscriptionType.PeriodUnit.YEAR, period_count=1,
            price=Decimal('1200'), tax_rate=Decimal('0.06'), operator=self.admin,
        )
        self.assertEqual(stype.price, Decimal('1200.00'))
        self.assertEqual(stype.period_unit, SubscriptionType.PeriodUnit.YEAR)

    def test_invalid_type_rejected(self):
        with self.assertRaisesMessage(ValueError, '名称不能为空'):
            services.create_type(name=' ', product=self.product, price=1)
        with self.assertRaisesMessage(ValueError, '单价不能为负'):
            services.create_type(name='负数', product=self.product, price=-1)
        with self.assertRaisesMessage(ValueError, '税率'):
            services.create_type(name='税率', product=self.product, price=1, tax_rate=1)
        with self.assertRaisesMessage(ValueError, '周期数'):
            services.create_type(
                name='周期', product=self.product, price=1, period_count=0,
            )

    def test_duplicate_type_name_rejected(self):
        with self.assertRaisesMessage(ValueError, '名称已存在'):
            services.create_type(name='云服务月付', product=self.product, price=1)

    def test_delete_type_guard(self):
        self.make_subscription()
        with self.assertRaisesMessage(ValueError, '已被订阅引用'):
            services.delete_type(self.stype)


class SubscriptionTest(SubscriptionBase):
    def test_create_subscription_snapshots(self):
        subscription = self.make_subscription(quantity=Decimal('2'))
        self.assertTrue(subscription.code.startswith('SUB'))
        self.assertEqual(subscription.status, Subscription.Status.ACTIVE)
        self.assertEqual(subscription.next_billing_date, date(2035, 1, 1))
        self.assertEqual(subscription.price, Decimal('100.00'))
        self.assertEqual(subscription.tax_rate, Decimal('0.1300'))
        self.assertEqual(subscription.period_amount, Decimal('200.00'))
        self.assertTrue(subscription.auto_renew)

    def test_invalid_subscription_rejected(self):
        with self.assertRaisesMessage(ValueError, '不是客户'):
            self.make_subscription(partner=self.supplier)
        with self.assertRaisesMessage(ValueError, '数量必须大于 0'):
            self.make_subscription(quantity=0)
        with self.assertRaisesMessage(ValueError, '结束日期'):
            self.make_subscription(end_date=date(2034, 12, 31))

    def test_inactive_type_rejected(self):
        subscription_type = services.create_type(
            name='停用类型', product=self.product, price=10, is_active=False,
        )
        with self.assertRaisesMessage(ValueError, '已停用'):
            self.make_subscription(subscription_type=subscription_type)

    def test_bill_creates_invoice_and_receivable(self):
        subscription = self.make_subscription()
        billing = services.bill_subscription(
            subscription, doc_date=date(2035, 1, 1), operator=self.admin,
        )
        self.assertEqual(billing.seq, 1)
        self.assertEqual(billing.period_start, date(2035, 1, 1))
        self.assertEqual(billing.period_end, date(2035, 1, 31))
        self.assertEqual(billing.amount, Decimal('100.00'))
        self.assertEqual(billing.tax_amount, Decimal('13.00'))
        self.assertEqual(billing.total_amount, Decimal('113.00'))
        self.assertEqual(billing.status, SubscriptionBilling.Status.INVOICED)
        self.assertIsNotNone(billing.invoice_id)
        self.assertEqual(billing.invoice.lines.get().product_id, self.product.id)
        self.assertTrue(Receivable.objects.filter(sales_invoice=billing.invoice).exists())

        subscription.refresh_from_db()
        self.assertEqual(subscription.next_billing_date, date(2035, 2, 1))
        self.assertIsNotNone(subscription.last_billed_at)

    def test_month_end_clamp(self):
        subscription = self.make_subscription(start_date=date(2035, 1, 31))
        first = services.bill_subscription(subscription, doc_date=date(2035, 1, 31))
        self.assertEqual(first.period_end, date(2035, 2, 27))
        subscription.refresh_from_db()
        self.assertEqual(subscription.next_billing_date, date(2035, 2, 28))
        second = services.bill_subscription(subscription, doc_date=date(2035, 2, 28))
        self.assertEqual(second.period_start, date(2035, 2, 28))
        self.assertEqual(second.period_end, date(2035, 3, 27))

    def test_duplicate_billing_rejected(self):
        subscription = self.make_subscription()
        services.bill_subscription(subscription, doc_date=date(2035, 1, 1))
        subscription.refresh_from_db()
        subscription.next_billing_date = date(2035, 1, 1)
        subscription.save(update_fields=['next_billing_date'])
        with self.assertRaisesMessage(ValueError, '已生成计费记录'):
            services.bill_subscription(subscription, doc_date=date(2035, 1, 1))

    def test_billing_stops_at_end_date(self):
        subscription = self.make_subscription(end_date=date(2035, 1, 1))
        services.bill_subscription(subscription, doc_date=date(2035, 1, 1))
        subscription.refresh_from_db()
        self.assertEqual(subscription.status, Subscription.Status.EXPIRED)
        with self.assertRaisesMessage(ValueError, '不能计费'):
            services.bill_subscription(subscription, doc_date=date(2035, 2, 1))

    def test_pause_blocks_billing_and_resume(self):
        subscription = self.make_subscription()
        services.pause_subscription(subscription)
        subscription.refresh_from_db()
        self.assertEqual(subscription.status, Subscription.Status.PAUSED)
        with self.assertRaisesMessage(ValueError, '不能计费'):
            services.bill_subscription(subscription)
        services.resume_subscription(subscription)
        subscription.refresh_from_db()
        self.assertEqual(subscription.status, Subscription.Status.ACTIVE)
        with self.assertRaisesMessage(ValueError, '不能恢复'):
            services.resume_subscription(subscription)

    def test_cancel_and_guards(self):
        subscription = self.make_subscription()
        services.cancel_subscription(subscription)
        subscription.refresh_from_db()
        self.assertEqual(subscription.status, Subscription.Status.CANCELLED)
        self.assertIsNotNone(subscription.cancelled_at)
        with self.assertRaisesMessage(ValueError, '不能取消'):
            services.cancel_subscription(subscription)
        with self.assertRaisesMessage(ValueError, '不能修改'):
            services.update_subscription(subscription, note='x')

    def test_delete_subscription_guard(self):
        subscription = self.make_subscription()
        services.bill_subscription(subscription, doc_date=date(2035, 1, 1))
        with self.assertRaisesMessage(ValueError, '不能删除'):
            services.delete_subscription(subscription)

    def test_update_subscription(self):
        subscription = self.make_subscription()
        subscription = services.update_subscription(
            subscription, quantity=Decimal('3'), auto_renew=False, note='扩容',
        )
        self.assertEqual(subscription.period_amount, Decimal('300.00'))
        self.assertFalse(subscription.auto_renew)
        with self.assertRaisesMessage(ValueError, '结束日期不能早于起租日期'):
            services.update_subscription(subscription, end_date=date(2034, 12, 1))


class SubscriptionBatchTest(SubscriptionBase):
    def test_batch_billing_catches_up_periods(self):
        subscription = self.make_subscription(start_date=date(2035, 1, 1))
        result = services.bill_due_subscriptions(today=date(2035, 3, 15))
        self.assertEqual(result['billed'], 3)
        self.assertEqual(result['errors'], [])
        self.assertEqual(subscription.billings.count(), 3)
        self.assertEqual(
            list(
                subscription.billings.order_by('period_start')
                .values_list('period_start', flat=True)
            ),
            [date(2035, 1, 1), date(2035, 2, 1), date(2035, 3, 1)],
        )

    def test_batch_skips_non_renewing_and_manual_still_allowed(self):
        subscription = self.make_subscription(auto_renew=False)
        result = services.bill_due_subscriptions(today=date(2035, 3, 15))
        self.assertEqual(result['billed'], 0)
        billing = services.bill_subscription(subscription, doc_date=date(2035, 3, 15))
        self.assertEqual(billing.seq, 1)

    def test_expire_subscriptions(self):
        expired = self.make_subscription(end_date=date(2035, 1, 1))
        paused = self.make_subscription(
            start_date=date(2035, 2, 1), end_date=date(2035, 2, 1),
        )
        services.pause_subscription(paused)
        count = services.expire_subscriptions(today=date(2035, 2, 1))
        self.assertEqual(count, 1)
        expired.refresh_from_db()
        paused.refresh_from_db()
        self.assertEqual(expired.status, Subscription.Status.EXPIRED)
        self.assertEqual(paused.status, Subscription.Status.PAUSED)

    def test_reminders_once_per_day(self):
        today = timezone.localdate()
        self.make_subscription(start_date=today + timedelta(days=3))
        first = services.send_due_reminders(today=today)
        self.assertEqual(len(first), 1)
        second = services.send_due_reminders(today=today)
        self.assertEqual(second, [])
        subscription = Subscription.objects.get(pk=first[0])
        self.assertIsNotNone(subscription.reminded_at)


class SubscriptionApiTest(SubscriptionBase):
    def setUp(self):
        self.client = APIClient()

    def auth(self, user='admin'):
        token = self.admin_token if user == 'admin' else self.plain_token
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')

    def test_requires_auth_and_permission(self):
        response = self.client.get('/api/sales/subscriptions/')
        self.assertEqual(response.status_code, 401)
        self.auth('plain')
        response = self.client.get('/api/sales/subscriptions/')
        self.assertEqual(response.status_code, 403)

    def test_type_crud_api(self):
        self.auth()
        response = self.client.post('/api/sales/subscription-types/create/', {
            'name': 'API 类型', 'product_id': self.product.id,
            'period_unit': 'month', 'period_count': 1,
            'price': '88.00', 'tax_rate': '0.06',
        }, format='json')
        self.assertEqual(response.status_code, 201)
        type_id = response.json()['id']

        response = self.client.get('/api/sales/subscription-types/')
        self.assertEqual(response.status_code, 200)
        self.assertGreaterEqual(response.json()['count'], 2)

        response = self.client.put(
            f'/api/sales/subscription-types/{type_id}/update/',
            {'price': '99.00', 'is_active': False}, format='json',
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['price'], '99.00')

        response = self.client.delete(f'/api/sales/subscription-types/{type_id}/delete/')
        self.assertEqual(response.status_code, 204)

    def test_subscription_flow_api(self):
        self.auth()
        response = self.client.post('/api/sales/subscriptions/create/', {
            'partner_id': self.customer.id,
            'subscription_type_id': self.stype.id,
            'start_date': '2035-01-01',
            'quantity': '2',
        }, format='json')
        self.assertEqual(response.status_code, 201)
        payload = response.json()
        sub_id = payload['id']
        self.assertTrue(payload['code'].startswith('SUB'))
        self.assertEqual(payload['period_amount'], '200.00')

        response = self.client.get('/api/sales/subscriptions/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['count'], 1)

        response = self.client.post(f'/api/sales/subscriptions/{sub_id}/pause/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['status'], 'paused')
        response = self.client.post(f'/api/sales/subscriptions/{sub_id}/resume/')
        self.assertEqual(response.status_code, 200)

        response = self.client.post(f'/api/sales/subscriptions/{sub_id}/bill/')
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body['billing']['amount'], '200.00')
        self.assertEqual(body['subscription']['next_billing_date'], '2035-02-01')

        response = self.client.post(f'/api/sales/subscriptions/{sub_id}/bill/')
        self.assertEqual(response.status_code, 200)
        response = self.client.get(f'/api/sales/subscriptions/{sub_id}/billings/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['count'], 2)

        response = self.client.delete(f'/api/sales/subscriptions/{sub_id}/delete/')
        self.assertEqual(response.status_code, 400)
        self.assertIn('不能删除', response.json()['error'])

        response = self.client.post(f'/api/sales/subscriptions/{sub_id}/cancel/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['status'], 'cancelled')

    def test_create_subscription_validation_api(self):
        self.auth()
        response = self.client.post('/api/sales/subscriptions/create/', {
            'partner_id': self.supplier.id,
            'subscription_type_id': self.stype.id,
            'start_date': '2035-01-01',
        }, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('不是客户', response.json()['error'])