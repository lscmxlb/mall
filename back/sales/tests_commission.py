"""M3-6 销售员佣金：规则匹配、回款/开票计提、佣金单与应付、API。"""
from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from content.models import Category
from finance.models import Payment, Payable, Receivable
from finance.services import create_payment

from . import commission_services as services
from . import services as sales_services
from .models import CommissionRule, CommissionRun
from .tests import DOC_DATE, SalesBase

User = get_user_model()

PERIOD_START = date(2035, 9, 1)
PERIOD_END = date(2035, 9, 30)


class CommissionBase(SalesBase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.salesperson = User.objects.create_user('rep_alpha', 'rep@test.com', 'pwd12345')
        cls.other_salesperson = User.objects.create_user(
            'rep_beta', 'rep2@test.com', 'pwd12345',
        )
        cls.category = Category.objects.create(name='佣金测试品类')
        cls.other_category = Category.objects.create(name='佣金其他品类')
        cls.product.categories.add(cls.category)

    def make_rule(self, **kwargs):
        defaults = {
            'name': '默认佣金', 'basis': CommissionRule.Basis.COLLECTION,
            'rate': Decimal('5'), 'operator': self.admin,
        }
        defaults.update(kwargs)
        return services.create_rule(**defaults)

    def make_invoice(self, *, salesperson=None, quantity=Decimal('10'), pay=None):
        order = self.make_order(
            salesperson=salesperson or self.salesperson,
            lines=self.lines(quantity=quantity),
        )
        sales_services.confirm_order(order, operator=self.admin)
        item = order.items.get()
        sales_services.deliver_order(
            order, [{'item_id': item.id, 'quantity': quantity}], operator=self.admin,
        )
        invoice = sales_services.create_sales_invoice(
            order, operator=self.admin, doc_date=DOC_DATE,
        )
        receivable = Receivable.objects.get(sales_invoice=invoice)
        if pay is not None:
            create_payment(
                direction=Payment.Direction.RECEIVE,
                partner=self.customer,
                amount=pay,
                doc_date=DOC_DATE,
                operator=self.admin,
                allocations=[{'receivable': receivable, 'amount': pay}],
            )
            receivable.refresh_from_db()
        return order, invoice, receivable

    def make_run(self, *, salesperson=None, basis=CommissionRule.Basis.COLLECTION,
                 start=PERIOD_START, end=PERIOD_END):
        return services.create_run(
            salesperson=salesperson or self.salesperson,
            period_start=start, period_end=end, basis=basis, operator=self.admin,
        )


class CommissionRuleTest(CommissionBase):
    def test_create_and_update_rule(self):
        rule = self.make_rule(
            name='品类佣金', category=self.category, salesperson=self.salesperson,
            priority=5, effective_from=date(2035, 1, 1),
        )
        self.assertEqual(rule.rate, Decimal('5.0000'))
        rule = services.update_rule(rule, rate=Decimal('8.5'), is_active=False)
        self.assertEqual(rule.rate, Decimal('8.5000'))
        self.assertFalse(rule.is_active)

    def test_invalid_rule_rejected(self):
        with self.assertRaisesMessage(ValueError, '0–100'):
            self.make_rule(rate=Decimal('101'))
        with self.assertRaisesMessage(ValueError, '生效日期'):
            self.make_rule(
                effective_from=date(2035, 2, 1), effective_to=date(2035, 1, 1),
            )

    def test_rule_resolution_specificity(self):
        global_rule = self.make_rule(name='全局', rate=Decimal('2'))
        person_rule = self.make_rule(
            name='销售员', salesperson=self.salesperson, rate=Decimal('4'),
        )
        specific = self.make_rule(
            name='销售员+品类', salesperson=self.salesperson,
            category=self.category, rate=Decimal('10'),
        )
        self.assertEqual(
            services.resolve_rule(
                self.salesperson, self.category, DOC_DATE, CommissionRule.Basis.COLLECTION,
            ).pk,
            specific.pk,
        )
        self.assertEqual(
            services.resolve_rule(
                self.salesperson, self.other_category, DOC_DATE,
                CommissionRule.Basis.COLLECTION,
            ).pk,
            person_rule.pk,
        )
        self.assertEqual(
            services.resolve_rule(
                self.other_salesperson, self.other_category, DOC_DATE,
                CommissionRule.Basis.COLLECTION,
            ).pk,
            global_rule.pk,
        )

    def test_effective_window_and_inactive_rule_ignored(self):
        self.make_rule(
            name='过期规则', rate=Decimal('9'),
            effective_to=date(2035, 8, 31),
        )
        self.assertIsNone(
            services.resolve_rule(
                self.salesperson, None, DOC_DATE, CommissionRule.Basis.COLLECTION,
            )
        )


class CommissionCalculationTest(CommissionBase):
    def test_collection_basis_generates_line(self):
        self.make_rule(rate=Decimal('5'))
        self.make_invoice(pay=Decimal('1017.00'))
        run = self.make_run()
        run = services.calculate_run(run, operator=self.admin)
        self.assertEqual(run.status, CommissionRun.Status.CALCULATED)
        self.assertEqual(run.line_count, 1)
        self.assertEqual(run.total_base, Decimal('1017.00'))
        self.assertEqual(run.total_amount, Decimal('50.85'))
        line = run.lines.get()
        self.assertEqual(line.base_amount, Decimal('1017.00'))
        self.assertEqual(line.rate, Decimal('5.0000'))
        self.assertEqual(line.category_id, self.category.id)

    def test_partial_collection_uses_collected_amount(self):
        self.make_rule(rate=Decimal('5'))
        self.make_invoice(pay=Decimal('508.50'))
        run = services.calculate_run(self.make_run(), operator=self.admin)
        self.assertEqual(run.total_base, Decimal('508.50'))
        self.assertEqual(run.total_amount, Decimal('25.43'))

    def test_unpaid_invoice_not_commissioned_on_collection_basis(self):
        self.make_rule(rate=Decimal('5'))
        self.make_invoice(pay=None)
        run = services.calculate_run(self.make_run(), operator=self.admin)
        self.assertEqual(run.line_count, 0)
        self.assertEqual(run.total_amount, Decimal('0'))

    def test_payment_outside_period_not_counted(self):
        self.make_rule(rate=Decimal('5'))
        self.make_invoice(pay=Decimal('1017.00'))
        run = services.calculate_run(
            self.make_run(start=date(2035, 10, 1), end=date(2035, 10, 31)),
            operator=self.admin,
        )
        self.assertEqual(run.line_count, 0)

    def test_category_rule_overrides_global(self):
        self.make_rule(name='全局', rate=Decimal('2'))
        self.make_rule(
            name='品类', category=self.category, rate=Decimal('10'),
        )
        self.make_rule(
            name='其他品类', category=self.other_category, rate=Decimal('30'),
        )
        self.make_invoice(pay=Decimal('1017.00'))
        run = services.calculate_run(self.make_run(), operator=self.admin)
        self.assertEqual(run.total_amount, Decimal('101.70'))

    def test_invoice_basis_uses_net_amount(self):
        self.make_rule(basis=CommissionRule.Basis.INVOICE, rate=Decimal('5'))
        self.make_invoice(pay=None)
        run = services.calculate_run(
            self.make_run(basis=CommissionRule.Basis.INVOICE), operator=self.admin,
        )
        self.assertEqual(run.total_base, Decimal('900.00'))
        self.assertEqual(run.total_amount, Decimal('45.00'))

    def test_only_run_salesperson_counted(self):
        self.make_rule(rate=Decimal('5'))
        self.make_invoice(salesperson=self.salesperson, pay=Decimal('1017.00'))
        self.make_invoice(salesperson=self.other_salesperson, pay=Decimal('1017.00'))
        run = services.calculate_run(self.make_run(), operator=self.admin)
        self.assertEqual(run.total_base, Decimal('1017.00'))
        self.assertEqual(run.line_count, 1)

    def test_no_rule_yields_zero(self):
        self.make_invoice(pay=Decimal('1017.00'))
        run = services.calculate_run(self.make_run(), operator=self.admin)
        self.assertEqual(run.line_count, 0)
        with self.assertRaisesMessage(ValueError, '佣金金额为 0'):
            services.post_run(run, operator=self.admin)

    def test_recalculate_replaces_lines_idempotently(self):
        self.make_rule(rate=Decimal('5'))
        self.make_invoice(pay=Decimal('1017.00'))
        run = services.calculate_run(self.make_run(), operator=self.admin)
        run = services.calculate_run(run, operator=self.admin)
        self.assertEqual(run.lines.count(), 1)
        self.assertEqual(run.total_amount, Decimal('50.85'))


class CommissionRunTest(CommissionBase):
    def test_overlap_and_cancel_reopen(self):
        self.make_rule(rate=Decimal('5'))
        run = self.make_run()
        with self.assertRaisesMessage(ValueError, '已有佣金单'):
            self.make_run()
        services.cancel_run(run, operator=self.admin)
        run.refresh_from_db()
        self.assertEqual(run.status, CommissionRun.Status.CANCELLED)
        reopened = self.make_run()
        self.assertEqual(reopened.status, CommissionRun.Status.DRAFT)

    def test_post_creates_employee_payable(self):
        self.make_rule(rate=Decimal('5'))
        self.make_invoice(pay=Decimal('1017.00'))
        run = services.calculate_run(self.make_run(), operator=self.admin)
        run = services.post_run(run, operator=self.admin)
        self.assertEqual(run.status, CommissionRun.Status.POSTED)
        self.assertIsNotNone(run.payable_id)
        payable = Payable.objects.get(pk=run.payable_id)
        self.assertEqual(payable.amount, Decimal('50.85'))
        self.assertEqual(payable.partner.type, 'employee')
        self.assertEqual(payable.note, f'销售员佣金 {run.code}（rep_alpha）')

        with self.assertRaisesMessage(ValueError, '不能重新计算'):
            services.calculate_run(run, operator=self.admin)
        with self.assertRaisesMessage(ValueError, '已生成应付'):
            services.post_run(run, operator=self.admin)
        with self.assertRaisesMessage(ValueError, '不能取消'):
            services.cancel_run(run, operator=self.admin)

    def test_post_before_calculate_rejected(self):
        self.make_rule(rate=Decimal('5'))
        run = self.make_run()
        with self.assertRaisesMessage(ValueError, '仅已计算'):
            services.post_run(run, operator=self.admin)

    def test_delete_only_draft(self):
        self.make_rule(rate=Decimal('5'))
        draft = self.make_run()
        services.delete_run(draft)
        self.assertFalse(CommissionRun.objects.filter(pk=draft.pk).exists())

        run = self.make_run()
        services.calculate_run(run, operator=self.admin)
        with self.assertRaisesMessage(ValueError, '仅草稿'):
            services.delete_run(run)


class CommissionApiTest(CommissionBase):
    def setUp(self):
        self.api = APIClient()

    def auth(self, token=None):
        self.api.credentials(HTTP_AUTHORIZATION=f'Token {(token or self.admin_token).key}')

    def test_auth_and_permissions(self):
        response = self.api.get('/api/sales/commission-rules/')
        self.assertEqual(response.status_code, 401)
        self.auth(self.plain_token)
        response = self.api.get('/api/sales/commission-rules/')
        self.assertEqual(response.status_code, 403)
        self.auth()
        response = self.api.get('/api/sales/commission-rules/')
        self.assertEqual(response.status_code, 200)

    def test_rule_crud(self):
        self.auth()
        response = self.api.post('/api/sales/commission-rules/create/', {
            'name': 'API 规则', 'salesperson_id': self.salesperson.id,
            'category_id': self.category.id, 'basis': 'collection',
            'rate': '6.5', 'priority': 2,
        }, format='json')
        self.assertEqual(response.status_code, 201, response.content)
        rule_id = response.data['id']
        self.assertEqual(response.data['rate'], '6.5000')

        response = self.api.get(f'/api/sales/commission-rules/{rule_id}/')
        self.assertEqual(response.status_code, 200)
        response = self.api.put(f'/api/sales/commission-rules/{rule_id}/update/', {
            'rate': '7.5', 'is_active': False,
        }, format='json')
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.data['rate'], '7.5000')
        self.assertFalse(response.data['is_active'])
        response = self.api.delete(f'/api/sales/commission-rules/{rule_id}/delete/')
        self.assertEqual(response.status_code, 204)

    def test_run_flow_and_validation(self):
        self.make_rule(rate=Decimal('5'))
        self.make_invoice(pay=Decimal('1017.00'))
        self.auth()
        response = self.api.post('/api/sales/commission-runs/create/', {
            'salesperson_id': self.salesperson.id,
            'period_start': '2035-09-01', 'period_end': '2035-09-30',
        }, format='json')
        self.assertEqual(response.status_code, 201, response.content)
        run_id = response.data['id']
        self.assertTrue(response.data['code'].startswith('CM'))

        response = self.api.post(
            f'/api/sales/commission-runs/{run_id}/calculate/', {}, format='json',
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.data['total_amount'], '50.85')
        self.assertEqual(len(response.data['lines']), 1)

        response = self.api.post(f'/api/sales/commission-runs/{run_id}/post/', {}, format='json')
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.data['status'], 'posted')
        self.assertTrue(response.data['payable_code'].startswith('AP'))

        response = self.api.post(f'/api/sales/commission-runs/{run_id}/post/', {}, format='json')
        self.assertEqual(response.status_code, 400)

        response = self.api.get('/api/sales/commission-runs/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 1)

        response = self.api.post('/api/sales/commission-runs/create/', {
            'salesperson_id': self.salesperson.id,
            'period_start': '2035-09-01', 'period_end': '2035-09-30',
        }, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('已有佣金单', response.data['error'])
