"""M3-7 订阅：SLA、类型、起租、周期/交付计费开票、赔付抵扣、暂停/恢复/取消、API。"""
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from django.utils import timezone
from rest_framework.test import APIClient

from finance.models import Receivable

from . import subscription_services as services
from .models import (
    ServiceLevelPlan,
    Subscription,
    SubscriptionBilling,
    SubscriptionDelivery,
    SubscriptionType,
)
from .tests import SalesBase


def _aware(day):
    return timezone.make_aware(datetime.combine(day, time.min))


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

class ServiceLevelPlanTest(SubscriptionBase):
    def make_sla(self, **kwargs):
        defaults = {
            'name': '金牌 SLA', 'response_hours': 4, 'resolve_hours': 8,
            'uptime_percent': Decimal('99.9'), 'credit_percent': 10,
            'operator': self.admin,
        }
        defaults.update(kwargs)
        return services.create_service_level_plan(**defaults)

    def test_create_plan_and_code(self):
        plan = self.make_sla()
        self.assertTrue(plan.code.startswith('SLA'))
        self.assertEqual(plan.allowed_downtime_hours(30), Decimal('0.72'))
        self.assertEqual(plan.allowed_downtime_hours(0), Decimal('0.00'))
        plan.uptime_percent = 0
        self.assertIsNone(plan.allowed_downtime_hours(30))

    def test_plan_validation(self):
        with self.assertRaisesMessage(ValueError, '名称不能为空'):
            self.make_sla(name=' ')
        with self.assertRaisesMessage(ValueError, '可用率'):
            self.make_sla(uptime_percent=101)
        with self.assertRaisesMessage(ValueError, '违约赔付比例'):
            self.make_sla(credit_percent=-1)
        with self.assertRaisesMessage(ValueError, '响应时限'):
            self.make_sla(response_hours=-1)
        with self.assertRaisesMessage(ValueError, '服务时段'):
            self.make_sla(coverage='nope')

    def test_duplicate_name_and_update(self):
        plan = self.make_sla()
        with self.assertRaisesMessage(ValueError, '名称已存在'):
            self.make_sla()
        plan = services.update_service_level_plan(
            plan, name='金牌 SLA v2', credit_percent=Decimal('20'),
        )
        self.assertEqual(plan.name, '金牌 SLA v2')
        self.assertEqual(plan.credit_percent, Decimal('20.00'))

    def test_delete_guard_when_referenced(self):
        plan = self.make_sla()
        services.create_type(
            name='引用 SLA 的类型', product=self.product, price=10, sla=plan,
            operator=self.admin,
        )
        with self.assertRaisesMessage(ValueError, '已被订阅类型或订阅引用'):
            services.delete_service_level_plan(plan)

    def test_type_billing_basis_and_subscription_override(self):
        plan = self.make_sla()
        stype = services.create_type(
            name='按交付类型', product=self.product, price=10,
            billing_basis=SubscriptionType.BillingBasis.DELIVERY, sla=plan,
            operator=self.admin,
        )
        self.assertEqual(stype.billing_basis, SubscriptionType.BillingBasis.DELIVERY)
        subscription = self.make_subscription(subscription_type=stype)
        self.assertEqual(subscription.effective_sla, plan)
        other = self.make_sla(name='银牌 SLA', credit_percent=5)
        subscription = services.update_subscription(subscription, sla=other)
        self.assertEqual(subscription.effective_sla, other)
        subscription = services.update_subscription(subscription, sla=None)
        self.assertEqual(subscription.effective_sla, plan)


class DeliveryBase(SubscriptionBase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.sla = services.create_service_level_plan(
            name='金牌 SLA', response_hours=4, resolve_hours=8,
            uptime_percent=Decimal('99.9'), credit_percent=10,
            operator=cls.admin,
        )
        cls.stype.sla = cls.sla
        cls.stype.save(update_fields=['sla'])

    def make_delivery(self, subscription, **kwargs):
        defaults = {
            'period_start': date(2035, 1, 1),
            'period_end': date(2035, 1, 31),
            'quantity': Decimal('1'),
            'operator': self.admin,
        }
        defaults.update(kwargs)
        return services.create_delivery(subscription=subscription, **defaults)


class SubscriptionDeliveryTest(DeliveryBase):
    def test_create_delivery_defaults_and_seq(self):
        subscription = self.make_subscription()
        first = self.make_delivery(subscription, quantity=Decimal('2'))
        second = self.make_delivery(subscription)
        self.assertEqual(first.seq, 1)
        self.assertEqual(second.seq, 2)
        self.assertEqual(first.sla, self.sla)
        self.assertEqual(first.sla_state, SubscriptionDelivery.SlaState.PENDING)
        self.assertEqual(first.status, SubscriptionDelivery.Status.PENDING)
        self.assertEqual(first.quantity, Decimal('2.0000'))

    def test_create_delivery_rejects_paused_and_invalid_period(self):
        subscription = self.make_subscription()
        services.pause_subscription(subscription)
        with self.assertRaisesMessage(ValueError, '不能登记交付'):
            self.make_delivery(subscription)
        services.resume_subscription(subscription)
        with self.assertRaisesMessage(ValueError, '不能早于开始'):
            self.make_delivery(
                subscription, period_start=date(2035, 1, 31), period_end=date(2035, 1, 1),
            )
        with self.assertRaisesMessage(ValueError, '数量必须大于 0'):
            self.make_delivery(subscription, quantity=0)

    def test_delivery_flow_and_review_breach(self):
        subscription = self.make_subscription()
        delivery = self.make_delivery(subscription)
        start = _aware(date(2035, 1, 1))
        delivery = services.respond_delivery(delivery, response_at=start + timedelta(hours=5))
        delivery = services.resolve_delivery(delivery, resolved_at=start + timedelta(hours=20))
        delivery = services.mark_delivery_delivered(delivery)
        self.assertEqual(delivery.status, SubscriptionDelivery.Status.DELIVERED)
        self.assertIsNotNone(delivery.delivered_at)

        delivery.downtime_hours = Decimal('1.00')
        delivery.save(update_fields=['downtime_hours'])
        delivery = services.review_delivery_sla(
            delivery, now=start + timedelta(days=31),
        )
        self.assertEqual(delivery.sla_state, SubscriptionDelivery.SlaState.BREACHED)
        self.assertIn('响应超时', delivery.breach_reason)
        self.assertIn('解决超时', delivery.breach_reason)
        self.assertIn('中断', delivery.breach_reason)
        self.assertEqual(delivery.credit_amount, Decimal('10.00'))
        self.assertEqual(delivery.credit_outstanding, Decimal('10.00'))

    def test_review_compliant_and_without_sla(self):
        subscription = self.make_subscription()
        delivery = self.make_delivery(subscription)
        start = _aware(date(2035, 1, 1))
        services.respond_delivery(delivery, response_at=start + timedelta(hours=2))
        services.resolve_delivery(delivery, resolved_at=start + timedelta(hours=5))
        services.mark_delivery_delivered(delivery)
        delivery = services.review_delivery_sla(
            delivery, now=start + timedelta(days=31),
        )
        self.assertEqual(delivery.sla_state, SubscriptionDelivery.SlaState.OK)
        self.assertEqual(delivery.breach_reason, '')
        self.assertEqual(delivery.credit_amount, Decimal('0.00'))

        plain_type = services.create_type(
            name='无 SLA 类型', product=self.product, price=10,
            operator=self.admin,
        )
        plain_sub = self.make_subscription(subscription_type=plain_type)
        plain_delivery = self.make_delivery(plain_sub)
        self.assertIsNone(plain_delivery.sla)
        plain_delivery = services.review_delivery_sla(plain_delivery)
        self.assertEqual(plain_delivery.sla_state, SubscriptionDelivery.SlaState.NONE)

    def test_cancel_and_delete_guards(self):
        subscription = self.make_subscription()
        delivery = self.make_delivery(subscription)
        services.cancel_delivery(delivery)
        delivery.refresh_from_db()
        self.assertEqual(delivery.status, SubscriptionDelivery.Status.CANCELLED)
        with self.assertRaisesMessage(ValueError, '不能取消'):
            services.cancel_delivery(delivery)
        services.delete_delivery(delivery)
        self.assertFalse(SubscriptionDelivery.objects.filter(pk=delivery.pk).exists())


class SubscriptionDeliveryBillingTest(DeliveryBase):
    def test_breach_credit_applied_on_next_billing(self):
        subscription = self.make_subscription()
        jan = services.bill_subscription(subscription, doc_date=date(2035, 1, 1))
        self.assertEqual(jan.credit_amount, Decimal('0.00'))
        self.assertEqual(jan.amount, Decimal('100.00'))

        delivery = self.make_delivery(subscription)
        start = _aware(date(2035, 1, 1))
        services.respond_delivery(delivery, response_at=start + timedelta(hours=5))
        services.resolve_delivery(delivery, resolved_at=start + timedelta(hours=20))
        services.mark_delivery_delivered(delivery)
        delivery = services.review_delivery_sla(delivery, now=start + timedelta(days=31))
        self.assertEqual(delivery.credit_amount, Decimal('10.00'))

        subscription.refresh_from_db()
        feb = services.bill_subscription(subscription, doc_date=date(2035, 2, 1))
        self.assertEqual(feb.gross_amount, Decimal('100.00'))
        self.assertEqual(feb.credit_amount, Decimal('10.00'))
        self.assertEqual(feb.amount, Decimal('90.00'))
        self.assertEqual(feb.tax_amount, Decimal('11.70'))
        self.assertEqual(feb.total_amount, Decimal('101.70'))
        self.assertIsNotNone(feb.invoice_id)
        self.assertEqual(feb.invoice.net_amount, Decimal('90.00'))

        delivery.refresh_from_db()
        self.assertIsNotNone(delivery.credit_applied_at)
        self.assertEqual(delivery.billing_id, feb.id)
        self.assertEqual(delivery.credit_outstanding, Decimal('0'))

        subscription.refresh_from_db()
        mar = services.bill_subscription(subscription, doc_date=date(2035, 3, 1))
        self.assertEqual(mar.credit_amount, Decimal('0.00'))
        self.assertEqual(mar.amount, Decimal('100.00'))

    def test_full_credit_skips_zero_value_invoice(self):
        plan = services.create_service_level_plan(
            name='全额赔付', response_hours=1, credit_percent=100,
            operator=self.admin,
        )
        stype = services.create_type(
            name='全额赔付类型', product=self.product, price=100,
            tax_rate=Decimal('0.13'), sla=plan, operator=self.admin,
        )
        subscription = self.make_subscription(subscription_type=stype)
        services.bill_subscription(subscription, doc_date=date(2035, 1, 1))
        delivery = self.make_delivery(subscription)
        start = _aware(date(2035, 1, 1))
        services.mark_delivery_delivered(delivery)
        delivery = services.review_delivery_sla(delivery, now=start + timedelta(days=31))
        self.assertEqual(delivery.credit_amount, Decimal('100.00'))

        subscription.refresh_from_db()
        feb = services.bill_subscription(subscription, doc_date=date(2035, 2, 1))
        self.assertEqual(feb.gross_amount, Decimal('100.00'))
        self.assertEqual(feb.credit_amount, Decimal('100.00'))
        self.assertEqual(feb.amount, Decimal('0.00'))
        self.assertEqual(feb.tax_amount, Decimal('0.00'))
        self.assertEqual(feb.total_amount, Decimal('0.00'))
        self.assertIsNone(feb.invoice_id)
        self.assertEqual(feb.status, SubscriptionBilling.Status.INVOICED)

    def test_delivery_basis_requires_and_invoices_deliveries(self):
        stype = services.create_type(
            name='按交付计费类型', product=self.product,
            billing_basis=SubscriptionType.BillingBasis.DELIVERY,
            price=50, tax_rate=Decimal('0.13'), operator=self.admin,
        )
        subscription = self.make_subscription(subscription_type=stype)
        with self.assertRaisesMessage(ValueError, '没有已交付记录'):
            services.bill_subscription(subscription, doc_date=date(2035, 1, 1))

        delivery = self.make_delivery(subscription, quantity=Decimal('2'))
        with self.assertRaisesMessage(ValueError, '没有已交付记录'):
            services.bill_subscription(subscription, doc_date=date(2035, 1, 1))
        services.mark_delivery_delivered(delivery)

        billing = services.bill_subscription(subscription, doc_date=date(2035, 1, 1))
        self.assertEqual(billing.gross_amount, Decimal('100.00'))
        self.assertEqual(billing.amount, Decimal('100.00'))
        self.assertEqual(billing.invoice.lines.get().quantity, Decimal('2.0000'))
        self.assertEqual(billing.invoice.lines.get().unit_price, Decimal('50.000000'))
        delivery.refresh_from_db()
        self.assertEqual(delivery.status, SubscriptionDelivery.Status.INVOICED)
        self.assertEqual(delivery.invoice_id, billing.invoice_id)
        self.assertEqual(delivery.billing_id, billing.id)


class SubscriptionSlaApiTest(DeliveryBase):
    def setUp(self):
        self.api = APIClient()

    def auth(self, user='admin'):
        token = self.admin_token if user == 'admin' else self.plain_token
        self.api.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')

    def test_sla_crud_api_and_permission(self):
        response = self.api.get('/api/sales/service-level-plans/')
        self.assertEqual(response.status_code, 401)
        self.auth('plain')
        response = self.api.get('/api/sales/service-level-plans/')
        self.assertEqual(response.status_code, 403)

        self.auth()
        response = self.api.post('/api/sales/service-level-plans/create/', {
            'name': 'API SLA', 'coverage': 'full_24x7', 'response_hours': '2.00',
            'resolve_hours': '4.00', 'uptime_percent': '99.95',
            'credit_percent': '15.00',
        }, format='json')
        self.assertEqual(response.status_code, 201, response.content)
        sla_id = response.json()['id']
        self.assertEqual(response.json()['coverage_display'], '7×24')

        response = self.api.get('/api/sales/service-level-plans/?is_active=true')
        self.assertEqual(response.status_code, 200)
        self.assertGreaterEqual(response.json()['count'], 2)

        response = self.api.put(
            f'/api/sales/service-level-plans/{sla_id}/update/',
            {'credit_percent': '20.00', 'is_active': False}, format='json',
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['credit_percent'], '20.00')

        response = self.api.delete(f'/api/sales/service-level-plans/{sla_id}/delete/')
        self.assertEqual(response.status_code, 204)

    def test_delivery_api_flow(self):
        subscription = self.make_subscription()
        self.auth()
        response = self.api.post(
            f'/api/sales/subscriptions/{subscription.id}/deliveries/create/',
            {
                'period_start': '2035-01-01', 'period_end': '2035-01-31',
                'quantity': '2', 'description': '1 月巡检',
            }, format='json',
        )
        self.assertEqual(response.status_code, 201, response.content)
        delivery_id = response.json()['id']
        self.assertEqual(response.json()['sla'], self.sla.id)

        response = self.api.get(f'/api/sales/subscriptions/{subscription.id}/deliveries/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['count'], 1)

        for action in ('deliver', 'respond', 'resolve'):
            response = self.api.post(f'/api/sales/deliveries/{delivery_id}/{action}/')
            self.assertEqual(response.status_code, 200, response.content)
        response = self.api.post(f'/api/sales/deliveries/{delivery_id}/review/')
        self.assertEqual(response.status_code, 200, response.content)
        self.assertIn(response.json()['status'], ('delivered', 'invoiced'))
        self.assertIn(response.json()['sla_state'], ('ok', 'breached'))

        second = self.api.post(
            f'/api/sales/subscriptions/{subscription.id}/deliveries/create/',
            {'period_start': '2035-02-01', 'period_end': '2035-02-28'},
            format='json',
        )
        self.assertEqual(second.status_code, 201)
        response = self.api.post(
            f"/api/sales/deliveries/{second.json()['id']}/cancel/",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['status'], 'cancelled')

    def test_subscription_type_and_override_api(self):
        self.auth()
        response = self.api.post('/api/sales/subscription-types/create/', {
            'name': 'API 交付类型', 'product_id': self.product.id,
            'billing_basis': 'delivery', 'sla_id': self.sla.id,
            'price': '30.00',
        }, format='json')
        self.assertEqual(response.status_code, 201, response.content)
        type_id = response.json()['id']
        self.assertEqual(response.json()['billing_basis'], 'delivery')
        self.assertEqual(response.json()['sla_name'], '金牌 SLA')

        response = self.api.post('/api/sales/subscriptions/create/', {
            'partner_id': self.customer.id,
            'subscription_type_id': type_id,
            'start_date': '2035-01-01',
            'sla_id': self.sla.id,
        }, format='json')
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()['effective_sla'], self.sla.id)

        response = self.api.post(
            f"/api/sales/subscriptions/{response.json()['id']}/bill/",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn('没有已交付记录', response.json()['error'])
