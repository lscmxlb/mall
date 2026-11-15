"""财务报表 / 期末结账（spec §5.9 §5.10）：试算平衡、资产负债表、利润表、损益结转、年结。"""
from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from accounting import closing, reports, services
from accounting.models import Account, AcctSchema, Invoice, InvoiceLine, Period
from common_doc.doc_status import DocAction
from common_doc.engine import apply_action
from common_doc.exceptions import DocActionError
from common_doc.models import Currency
from core.services import next_number
from partners.models import BusinessPartner
from products.models import Product
from products.services import ensure_default_sku

User = get_user_model()

DOC_DATE = date(2036, 3, 10)


class ReportTestBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.schema = AcctSchema.objects.get(name='主账套')
        cls.cny = Currency.objects.get(code='CNY')
        cls.revenue = Account.objects.get(code='6001')
        cls.customer = BusinessPartner.objects.create(
            name='报表测试客户', type=BusinessPartner.Type.CUSTOMER,
        )
        cls.supplier = BusinessPartner.objects.create(
            name='报表测试供应商', type=BusinessPartner.Type.SUPPLIER,
        )
        cls.product = Product.objects.create(
            title='报表测试商品', slug='report-test-product', content='', status='published',
        )
        cls.sku = ensure_default_sku(cls.product, price='100.00')
        cls.admin = User.objects.create_superuser('report_admin', 'report@test.com', 'pwd12345')
        cls.admin_token = Token.objects.create(user=cls.admin)
        cls.plain = User.objects.create_user('report_plain', 'rplain@test.com', 'pwd12345')
        cls.plain_token = Token.objects.create(user=cls.plain)
        services.ensure_year_periods(DOC_DATE.year)

    def auth(self, token=None):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f'Token {(token or self.admin_token).key}')
        return client

    def make_invoice(self, direction, quantity, price, tax_rate=Decimal('0.13')):
        biz_type = 'purchase_invoice' if direction == 'purchase' else 'sales_invoice'
        invoice = Invoice.objects.create(
            doc_no=next_number(biz_type),
            direction=direction,
            doc_date=DOC_DATE,
            schema=self.schema,
            currency=self.cny,
            conversion_rate=1,
            partner=self.supplier if direction == 'purchase' else self.customer,
        )
        InvoiceLine.objects.create(
            invoice=invoice,
            line_no=1,
            product=self.product,
            sku=self.sku,
            quantity=quantity,
            unit_price=price,
            tax_rate=tax_rate,
        )
        return invoice

    def post(self, direction='sales', quantity=Decimal('2'), price=Decimal('50')):
        invoice = self.make_invoice(direction, quantity, price)
        return apply_action(invoice, DocAction.COMPLETE, operator=self.admin)

    def period(self, month=DOC_DATE.month):
        return Period.objects.get(year=DOC_DATE.year, period_no=month)


class ReportTest(ReportTestBase):
    def setUp(self):
        self.sales = self.post('sales', Decimal('2'), Decimal('50'))
        self.purchase = self.post('purchase', Decimal('10'), Decimal('10'))

    def test_trial_balance_balanced_and_matches_ledger(self):
        period = self.period()
        data = reports.trial_balance(
            self.schema, date_from=period.start_date, date_to=period.end_date,
        )
        self.assertTrue(data['balanced'])
        self.assertEqual(data['totals']['period_debit'], data['totals']['period_credit'])
        self.assertEqual(data['totals']['closing_debit'], data['totals']['closing_credit'])
        codes = {row['code']: row for row in data['rows']}
        self.assertEqual(codes['1122']['period_debit'], '113.00')
        self.assertEqual(codes['6001']['period_credit'], '100.00')
        self.assertEqual(codes['1405']['period_debit'], '100.00')

    def test_income_statement_revenue_and_net_profit(self):
        period = self.period()
        data = reports.income_statement(
            self.schema, date_from=period.start_date, date_to=period.end_date,
        )
        self.assertEqual(data['totals']['revenue'], '100.00')
        self.assertEqual(data['totals']['expense'], '0.00')
        self.assertEqual(data['totals']['net_profit'], '100.00')

    def test_balance_sheet_balanced(self):
        data = reports.balance_sheet(self.schema, DOC_DATE)
        self.assertTrue(data['balanced'])
        self.assertEqual(data['difference'], '0.00')
        self.assertEqual(data['totals']['assets'], '213.00')
        self.assertEqual(data['totals']['liabilities'], '113.00')
        self.assertEqual(data['totals']['equity'], '100.00')
        self.assertEqual(
            data['totals']['liabilities_equity'], data['totals']['assets'],
        )

    def test_close_period_posts_income_summary_and_blocks_posting(self):
        period = self.period()
        result = closing.close_period_with_checks(period, operator=self.admin)
        self.assertTrue(result['balanced'])
        self.assertEqual(result['profit'], '100.00')
        period.refresh_from_db()
        self.assertEqual(period.status, Period.Status.CLOSED)

        after = reports.income_statement(
            self.schema, date_from=period.start_date, date_to=period.end_date,
        )
        self.assertEqual(after['totals']['revenue'], '100.00')
        trial = reports.trial_balance(
            self.schema, date_from=period.start_date, date_to=period.end_date,
        )
        codes = {row['code']: row for row in trial['rows']}
        self.assertEqual(codes['6001']['closing_debit'], '0.00')
        self.assertEqual(codes['6001']['closing_credit'], '0.00')
        self.assertTrue(trial['balanced'])

        invoice = self.make_invoice('sales', Decimal('1'), Decimal('100'))
        with self.assertRaises(DocActionError):
            apply_action(invoice, DocAction.COMPLETE, operator=self.admin)

    def test_reopen_and_reclose_does_not_duplicate_profit(self):
        period = self.period()
        closing.close_period_with_checks(period, operator=self.admin)
        services.reopen_period(Period.objects.get(pk=period.pk))
        self.post('sales', Decimal('1'), Decimal('100'))
        result = closing.close_period_with_checks(
            Period.objects.get(pk=period.pk), operator=self.admin,
        )
        self.assertEqual(result['profit'], '200.00')
        profit = Account.objects.get(code='4103')
        from accounting.reports import _sums

        sums = _sums(self.schema, date_from=None, date_to=period.end_date)[profit.id]
        self.assertEqual(sums['cr'] - sums['dr'], Decimal('200.00'))
        revenue_sums = _sums(self.schema, date_to=period.end_date)[self.revenue.id]
        self.assertEqual(revenue_sums['cr'] - revenue_sums['dr'], Decimal('0.00'))

    def test_year_end_closes_year_and_creates_next_year(self):
        result = closing.year_end_close(DOC_DATE.year, operator=self.admin)
        self.assertTrue(result['balanced'])
        periods = Period.objects.filter(year=DOC_DATE.year)
        self.assertEqual(periods.count(), 12)
        self.assertTrue(all(p.status == Period.Status.CLOSED for p in periods))
        self.assertIsNotNone(result['year_end_journal_id'])
        self.assertEqual(result['next_year_periods'], 12)
        self.assertTrue(Period.objects.filter(year=DOC_DATE.year + 1).exists())
        profit = Account.objects.get(code='4103')
        from accounting.reports import _sums

        sums = _sums(
            self.schema, date_to=date(DOC_DATE.year, 12, 31),
        )[profit.id]
        self.assertEqual(sums['cr'] - sums['dr'], Decimal('0.00'))


class ReportApiTest(ReportTestBase):
    def test_reports_require_permission(self):
        anon = APIClient()
        self.assertEqual(anon.get('/api/accounting/reports/trial-balance/').status_code, 401)
        plain = self.auth(self.plain_token)
        self.assertEqual(
            plain.get('/api/accounting/reports/trial-balance/').status_code, 403,
        )
        admin = self.auth()
        res = admin.get('/api/accounting/reports/trial-balance/')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertIn('rows', res.data)
        res = admin.get('/api/accounting/reports/balance-sheet/?as_of=2036-03-10')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertTrue(res.data['balanced'])
        res = admin.get('/api/accounting/reports/income-statement/?year=2036&period_no=3')
        self.assertEqual(res.status_code, 200, res.data)

    def test_period_closing_endpoint(self):
        period = self.period()
        plain = self.auth(self.plain_token)
        res = plain.post(f'/api/accounting/periods/{period.pk}/closing/', {}, format='json')
        self.assertEqual(res.status_code, 403)
        admin = self.auth()
        res = admin.post(f'/api/accounting/periods/{period.pk}/closing/', {}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertTrue(res.data['balanced'])
        period.refresh_from_db()
        self.assertEqual(period.status, Period.Status.CLOSED)

    def test_year_end_endpoint_requires_year(self):
        admin = self.auth()
        res = admin.post('/api/accounting/year-end/', {}, format='json')
        self.assertEqual(res.status_code, 400)
