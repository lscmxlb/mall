"""过账引擎与最小进销发票（spec §5.4）：分录科目、外币折算、冲销、补偿任务、API。"""
from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db.models import Sum
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from accounting import posting, services
from accounting.engine import Entry, validate_entries
from accounting.models import Account, AcctSchema, Fact, FactLine, Invoice, InvoiceLine, Period
from accounting.tasks import post_pending
from common_doc.doc_status import DocAction, DocStatus, Posted
from common_doc.exceptions import DocActionError
from common_doc.models import Currency
from core.services import next_number
from partners.models import BusinessPartner
from products.models import Product
from products.services import ensure_default_sku

User = get_user_model()

DOC_DATE = date(2035, 5, 10)


def _sum(fact, account, field):
    return fact.lines.filter(account=account).aggregate(total=Sum(field))['total'] or Decimal('0')


class InvoiceTestBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.schema = AcctSchema.objects.get(name='主账套')
        cls.cny = Currency.objects.get(code='CNY')
        cls.usd = Currency.objects.get(code='USD')
        cls.inventory = Account.objects.get(code='1405')
        cls.tax_input = Account.objects.get(code='22210101')
        cls.tax_output = Account.objects.get(code='22210102')
        cls.payable = Account.objects.get(code='220201')
        cls.receivable = Account.objects.get(code='1122')
        cls.revenue = Account.objects.get(code='6001')
        cls.summary = Account.objects.get(code='2202')
        cls.supplier = BusinessPartner.objects.create(name='测试供应商', type=BusinessPartner.Type.SUPPLIER)
        cls.customer = BusinessPartner.objects.create(name='测试客户', type=BusinessPartner.Type.CUSTOMER)
        cls.product = Product.objects.create(title='发票测试商品', slug='invoice-test-product', content='', status='published')
        cls.sku = ensure_default_sku(cls.product, price='100.00')
        cls.admin = User.objects.create_superuser('invoice_admin', 'inv@test.com', 'pwd12345')
        cls.admin_token = Token.objects.create(user=cls.admin)
        cls.plain = User.objects.create_user('invoice_plain', 'iplain@test.com', 'pwd12345')
        cls.plain_token = Token.objects.create(user=cls.plain)

    def make_invoice(self, direction, lines, *, doc_date=DOC_DATE, currency=None, rate=Decimal('1'),
                     partner=None, org=None):
        biz_type = 'purchase_invoice' if direction == 'purchase' else 'sales_invoice'
        invoice = Invoice.objects.create(
            doc_no=next_number(biz_type),
            direction=direction,
            doc_date=doc_date,
            schema=self.schema,
            currency=currency or self.cny,
            conversion_rate=rate,
            partner=partner or (self.supplier if direction == 'purchase' else self.customer),
            org=org,
        )
        InvoiceLine.objects.bulk_create([
            InvoiceLine(
                invoice=invoice,
                line_no=index + 1,
                product=self.product,
                sku=self.sku,
                quantity=quantity,
                unit_price=price,
                tax_rate=tax_rate,
            )
            for index, (quantity, price, tax_rate) in enumerate(lines)
        ])
        return invoice

    def purchase_invoice(self, **kwargs):
        return self.make_invoice('purchase', [(Decimal('10'), Decimal('10'), Decimal('0.13'))], **kwargs)

    def sales_invoice(self, **kwargs):
        return self.make_invoice('sales', [(Decimal('2'), Decimal('50'), Decimal('0.13'))], **kwargs)


class EngineValidationTest(InvoiceTestBase):
    def test_unbalanced_entries_rejected(self):
        with self.assertRaises(services.AccountingError) as ctx:
            validate_entries([
                Entry(account=self.inventory, debit=Decimal('100')),
                Entry(account=self.payable, credit=Decimal('90')),
            ])
        self.assertIn('借贷不平衡', str(ctx.exception))

    def test_amount_on_both_sides_rejected(self):
        with self.assertRaises(services.AccountingError):
            validate_entries([
                Entry(account=self.inventory, debit=Decimal('100'), credit=Decimal('100')),
                Entry(account=self.payable, credit=Decimal('0')),
            ])

    def test_summary_account_rejected(self):
        with self.assertRaises(services.AccountingError) as ctx:
            validate_entries([
                Entry(account=self.summary, debit=Decimal('100')),
                Entry(account=self.payable, credit=Decimal('100')),
            ])
        self.assertIn('汇总科目', str(ctx.exception))

    def test_negative_amount_rejected(self):
        with self.assertRaises(services.AccountingError):
            validate_entries([
                Entry(account=self.inventory, debit=Decimal('-1')),
                Entry(account=self.payable, credit=Decimal('-1')),
            ])

    def test_empty_entries_rejected(self):
        with self.assertRaises(services.AccountingError):
            validate_entries([])


class InvoicePostingTest(InvoiceTestBase):
    def test_purchase_invoice_posts_inventory_tax_and_payable(self):
        invoice = self.purchase_invoice()
        result = apply_and_refresh(invoice, DocAction.COMPLETE)
        self.assertEqual(result.doc_status, DocStatus.COMPLETED)
        self.assertEqual(result.posted, Posted.POSTED)
        self.assertEqual(result.total_amount, Decimal('113.00'))

        fact = Fact.objects.get(doc_type='invoice', doc_id=invoice.pk)
        self.assertEqual(fact.lines.count(), 3)
        self.assertEqual(_sum(fact, self.inventory, 'amount_acct_dr'), Decimal('100.00'))
        self.assertEqual(_sum(fact, self.tax_input, 'amount_acct_dr'), Decimal('13.00'))
        self.assertEqual(_sum(fact, self.payable, 'amount_acct_cr'), Decimal('113.00'))
        payable_line = fact.lines.get(account=self.payable)
        self.assertEqual(payable_line.partner, self.supplier)
        inventory_line = fact.lines.get(account=self.inventory)
        self.assertEqual(inventory_line.product, self.product)
        self.assertEqual(inventory_line.quantity, Decimal('10.0000'))

    def test_sales_invoice_posts_receivable_revenue_and_tax(self):
        invoice = self.sales_invoice()
        apply_and_refresh(invoice, DocAction.COMPLETE)
        fact = Fact.objects.get(doc_type='invoice', doc_id=invoice.pk)
        self.assertEqual(_sum(fact, self.receivable, 'amount_acct_dr'), Decimal('113.00'))
        self.assertEqual(_sum(fact, self.revenue, 'amount_acct_cr'), Decimal('100.00'))
        self.assertEqual(_sum(fact, self.tax_output, 'amount_acct_cr'), Decimal('13.00'))
        self.assertEqual(fact.lines.get(account=self.receivable).partner, self.customer)

    def test_tax_free_invoice_has_no_tax_line(self):
        invoice = self.make_invoice('sales', [(Decimal('2'), Decimal('50'), Decimal('0'))])
        apply_and_refresh(invoice, DocAction.COMPLETE)
        fact = Fact.objects.get(doc_type='invoice', doc_id=invoice.pk)
        self.assertEqual(fact.lines.count(), 2)
        self.assertFalse(fact.lines.filter(account=self.tax_output).exists())

    def test_foreign_currency_conversion_and_rounding(self):
        invoice = self.make_invoice(
            'purchase',
            [(Decimal('3'), Decimal('33.33'), Decimal('0.13'))],
            currency=self.usd,
            rate=Decimal('7.12345678'),
        )
        apply_and_refresh(invoice, DocAction.COMPLETE)
        fact = Fact.objects.get(doc_type='invoice', doc_id=invoice.pk)
        total_base_dr = fact.lines.aggregate(total=Sum('amount_acct_dr'))['total']
        total_base_cr = fact.lines.aggregate(total=Sum('amount_acct_cr'))['total']
        self.assertEqual(total_base_dr, total_base_cr)
        self.assertEqual(fact.conversion_rate, Decimal('7.12345678'))
        # 源币净额 99.99 + 税额 13.00 = 112.99；本位币折算尾差补平后严格平衡
        self.assertEqual(_sum(fact, self.payable, 'amount_source_cr'), Decimal('112.99'))

    def test_foreign_currency_requires_rate(self):
        invoice = self.make_invoice(
            'purchase', [(Decimal('1'), Decimal('10'), Decimal('0'))],
            currency=self.usd, rate=Decimal('0'),
        )
        with self.assertRaises(DocActionError) as ctx:
            apply_and_refresh(invoice, DocAction.COMPLETE)
        self.assertIn('汇率', ctx.exception.message)
        self.assertFalse(Fact.objects.filter(doc_id=invoice.pk).exists())

    def test_zero_quantity_rejected(self):
        invoice = self.make_invoice('purchase', [(Decimal('0'), Decimal('10'), Decimal('0'))])
        with self.assertRaises(DocActionError) as ctx:
            apply_and_refresh(invoice, DocAction.COMPLETE)
        self.assertIn('数量', ctx.exception.message)

    def test_closed_period_rejected(self):
        services.ensure_year_periods(DOC_DATE.year)
        period = Period.objects.get(year=DOC_DATE.year, period_no=DOC_DATE.month)
        services.close_period(period)
        invoice = self.purchase_invoice()
        with self.assertRaises(DocActionError) as ctx:
            apply_and_refresh(invoice, DocAction.COMPLETE)
        self.assertIn('已关闭', ctx.exception.message)
        invoice.refresh_from_db()
        self.assertEqual(invoice.doc_status, DocStatus.DRAFTED)
        self.assertFalse(Fact.objects.filter(doc_id=invoice.pk).exists())

    def test_post_is_idempotent(self):
        invoice = self.purchase_invoice()
        apply_and_refresh(invoice, DocAction.COMPLETE)
        posting.repost_invoice(invoice)
        posting.repost_invoice(invoice)
        self.assertEqual(Fact.objects.filter(doc_type='invoice', doc_id=invoice.pk).count(), 1)
        self.assertEqual(FactLine.objects.filter(fact__doc_id=invoice.pk).count(), 3)

    def test_reverse_nets_to_zero(self):
        invoice = self.purchase_invoice()
        apply_and_refresh(invoice, DocAction.COMPLETE)
        reversed_doc = apply_and_refresh(invoice, DocAction.REVERSE)
        self.assertEqual(reversed_doc.doc_status, DocStatus.REVERSED)
        self.assertEqual(
            Fact.objects.filter(doc_type='invoice', doc_id=invoice.pk, kind=Fact.Kind.REVERSAL).count(), 1,
        )
        lines = FactLine.objects.filter(fact__doc_type='invoice', fact__doc_id=invoice.pk)
        self.assertEqual(
            lines.aggregate(total=Sum('amount_acct_dr'))['total'],
            lines.aggregate(total=Sum('amount_acct_cr'))['total'],
        )
        with self.assertRaises(services.AccountingError):
            posting.repost_invoice(invoice)


class PostPendingTaskTest(InvoiceTestBase):
    databases = {'default', 'control'}

    def test_task_posts_completed_unposted_invoice(self):
        invoice = self.purchase_invoice()
        Invoice.objects.filter(pk=invoice.pk).update(doc_status=DocStatus.COMPLETED, posted=Posted.NOT_POSTED)
        result = post_pending(period='test-task-ok')
        self.assertEqual(result['posted'], 1)
        invoice.refresh_from_db()
        self.assertEqual(invoice.posted, Posted.POSTED)
        self.assertTrue(Fact.objects.filter(doc_type='invoice', doc_id=invoice.pk).exists())

    def test_task_is_idempotent_within_bucket(self):
        invoice = self.purchase_invoice()
        Invoice.objects.filter(pk=invoice.pk).update(doc_status=DocStatus.COMPLETED, posted=Posted.NOT_POSTED)
        post_pending(period='test-task-dup')
        result = post_pending(period='test-task-dup')
        self.assertEqual(result['posted'], 0)
        self.assertEqual(Fact.objects.filter(doc_type='invoice', doc_id=invoice.pk).count(), 1)

    def test_task_marks_error_when_period_closed(self):
        invoice = self.purchase_invoice()
        Invoice.objects.filter(pk=invoice.pk).update(doc_status=DocStatus.COMPLETED, posted=Posted.NOT_POSTED)
        services.ensure_year_periods(DOC_DATE.year)
        services.close_period(Period.objects.get(year=DOC_DATE.year, period_no=DOC_DATE.month))
        result = post_pending(period='test-task-fail')
        self.assertEqual(result['failed'], 1)
        invoice.refresh_from_db()
        self.assertEqual(invoice.posted, Posted.DOCUMENT_ERROR)
        self.assertIn('已关闭', invoice.posting_note)
        self.assertFalse(Fact.objects.filter(doc_type='invoice', doc_id=invoice.pk).exists())


class InvoiceApiTest(InvoiceTestBase):
    def setUp(self):
        self.client = APIClient()

    def _payload(self, direction='purchase'):
        return {
            'direction': direction,
            'doc_date': DOC_DATE.isoformat(),
            'partner': (self.supplier if direction == 'purchase' else self.customer).pk,
            'currency': self.cny.pk,
            'conversion_rate': '1',
            'lines': [{
                'product': self.product.pk,
                'sku': self.sku.pk,
                'quantity': '2',
                'unit_price': '50.00',
                'tax_rate': '0.13',
            }],
        }

    def test_requires_auth(self):
        self.assertEqual(self.client.get('/api/accounting/invoices/').status_code, 401)

    def test_requires_permission(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {self.plain_token.key}')
        self.assertEqual(self.client.get('/api/accounting/invoices/').status_code, 403)

    def test_create_list_complete_and_repost(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {self.admin_token.key}')
        res = self.client.post('/api/accounting/invoices/create/', self._payload(), format='json')
        self.assertEqual(res.status_code, 201, res.data)
        self.assertTrue(res.data['doc_no'].startswith('PI'))
        self.assertEqual(res.data['total_amount'], '113.00')
        invoice_id = res.data['id']

        res = self.client.get('/api/accounting/invoices/')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['count'], 1)

        res = self.client.post(
            f'/api/accounting/invoices/{invoice_id}/action/', {'action': 'complete'}, format='json',
        )
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['posted'], Posted.POSTED)

        res = self.client.post(f'/api/accounting/invoices/{invoice_id}/repost/', format='json')
        self.assertEqual(res.status_code, 200, res.data)

        res = self.client.delete(f'/api/accounting/invoices/{invoice_id}/')
        self.assertEqual(res.status_code, 400)

    def test_sales_invoice_uses_si_number(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {self.admin_token.key}')
        res = self.client.post(
            '/api/accounting/invoices/create/', self._payload('sales'), format='json',
        )
        self.assertEqual(res.status_code, 201, res.data)
        self.assertTrue(res.data['doc_no'].startswith('SI'))

    def test_foreign_invoice_requires_rate(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {self.admin_token.key}')
        payload = self._payload()
        payload['currency'] = self.usd.pk
        payload.pop('conversion_rate')
        res = self.client.post('/api/accounting/invoices/create/', payload, format='json')
        self.assertEqual(res.status_code, 400)
        self.assertIn('conversion_rate', res.data)

    def test_direction_change_rejected(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {self.admin_token.key}')
        invoice = self.purchase_invoice()
        res = self.client.patch(
            f'/api/accounting/invoices/{invoice.pk}/', {'direction': 'sales'}, format='json',
        )
        self.assertEqual(res.status_code, 400)
        self.assertIn('direction', res.data)

    def test_delete_draft(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {self.admin_token.key}')
        invoice = self.purchase_invoice()
        res = self.client.delete(f'/api/accounting/invoices/{invoice.pk}/')
        self.assertEqual(res.status_code, 204)
        self.assertFalse(Invoice.objects.filter(pk=invoice.pk).exists())


def apply_and_refresh(doc, action):
    from common_doc.engine import apply_action

    apply_action(doc, action)
    doc.refresh_from_db()
    return doc
