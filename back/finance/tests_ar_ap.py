"""应收应付 / 收付款 / 核销（spec §5.5）：发票生成应收、核销余额、冲销回退、商城订单过账。"""
from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.db.models import Sum
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from accounting.models import Account, AcctSchema, Fact, Invoice, InvoiceLine
from common_doc.doc_status import DocAction, DocStatus, Posted
from common_doc.engine import apply_action
from common_doc.exceptions import DocActionError
from common_doc.models import Currency
from core.services import next_number
from finance.models import Allocation, Payable, Payment, Receivable
from finance.services import (
    allocate_payment,
    create_allocation,
    create_payment,
    register_payment,
    reverse_payment_document,
)
from orders.models import Channel, Order, OrderItem
from orders.services import pay_order, refund_order
from partners.models import BusinessPartner
from products.models import Product
from products.services import ensure_default_sku

User = get_user_model()

DOC_DATE = date(2035, 6, 10)


def _sum(fact, account, field):
    return fact.lines.filter(account=account).aggregate(total=Sum(field))['total'] or Decimal('0')


class FinanceTestBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.schema = AcctSchema.objects.get(name='主账套')
        cls.cny = Currency.objects.get(code='CNY')
        cls.usd = Currency.objects.get(code='USD')
        cls.receivable_account = Account.objects.get(code='1122')
        cls.payable_account = Account.objects.get(code='220201')
        cls.bank = Account.objects.get(code='1002')
        cls.advance = Account.objects.get(code='2203')
        cls.discount = Account.objects.get(code='6602')
        cls.customer = BusinessPartner.objects.create(
            name='测试客户', type=BusinessPartner.Type.CUSTOMER,
        )
        cls.supplier = BusinessPartner.objects.create(
            name='测试供应商', type=BusinessPartner.Type.SUPPLIER,
        )
        cls.both = BusinessPartner.objects.create(name='双向往来单位', type=BusinessPartner.Type.BOTH)
        cls.product = Product.objects.create(
            title='应收测试商品', slug='ar-test-product', content='', status='published',
        )
        cls.sku = ensure_default_sku(cls.product, price='100.00')
        cls.admin = User.objects.create_superuser('ar_admin', 'ar@test.com', 'pwd12345')
        cls.admin_token = Token.objects.create(user=cls.admin)
        cls.plain = User.objects.create_user('ar_plain', 'arplain@test.com', 'pwd12345')
        cls.plain_token = Token.objects.create(user=cls.plain)

    def sales_invoice(self, *, partner=None, doc_date=DOC_DATE, currency=None, rate=Decimal('1'),
                      quantity=Decimal('2'), price=Decimal('50'), tax_rate=Decimal('0.13')):
        invoice = Invoice.objects.create(
            doc_no=next_number('sales_invoice'),
            direction=Invoice.Direction.SALES,
            doc_date=doc_date,
            schema=self.schema,
            currency=currency or self.cny,
            conversion_rate=rate,
            partner=partner or self.customer,
        )
        InvoiceLine.objects.create(
            invoice=invoice, line_no=1, product=self.product, sku=self.sku,
            quantity=quantity, unit_price=price, tax_rate=tax_rate,
        )
        return invoice

    def post_invoice(self, invoice):
        apply_action(invoice, DocAction.COMPLETE, operator=self.admin)
        invoice.refresh_from_db()
        return invoice

    def payable(self, amount='113.00', partner=None):
        return Payable.objects.create(
            code=next_number('payable'),
            partner=partner or self.supplier,
            amount=Decimal(amount),
        )

    def receivable(self, amount='113.00', partner=None, rate=Decimal('1'), currency=None):
        return Receivable.objects.create(
            code=next_number('receivable'),
            partner=partner or self.customer,
            amount=Decimal(amount),
            currency=currency or self.cny,
            conversion_rate=rate,
        )


class ReceivableGenerationTest(FinanceTestBase):
    def test_sales_invoice_post_creates_receivable(self):
        invoice = self.post_invoice(self.sales_invoice())
        receivable = Receivable.objects.get(sales_invoice=invoice)
        self.assertEqual(receivable.amount, Decimal('113.00'))
        self.assertEqual(receivable.partner, self.customer)
        self.assertEqual(receivable.status, Receivable.Status.UNPAID)
        self.assertEqual(receivable.due_date, DOC_DATE + timedelta(days=30))
        self.assertTrue(receivable.code.startswith('AR'))

    def test_purchase_invoice_does_not_create_receivable(self):
        invoice = Invoice.objects.create(
            doc_no=next_number('purchase_invoice'), direction=Invoice.Direction.PURCHASE,
            doc_date=DOC_DATE, schema=self.schema, currency=self.cny, conversion_rate=1,
            partner=self.supplier,
        )
        InvoiceLine.objects.create(
            invoice=invoice, line_no=1, product=self.product, sku=self.sku,
            quantity=1, unit_price=10, tax_rate=0,
        )
        self.post_invoice(invoice)
        self.assertFalse(Receivable.objects.filter(sales_invoice=invoice).exists())

    def test_invoice_reverse_removes_unallocated_receivable(self):
        invoice = self.post_invoice(self.sales_invoice())
        apply_action(invoice, DocAction.REVERSE, operator=self.admin)
        invoice.refresh_from_db()
        self.assertEqual(invoice.doc_status, DocStatus.REVERSED)
        self.assertFalse(Receivable.objects.filter(sales_invoice=invoice).exists())

    def test_invoice_reverse_blocked_when_receivable_allocated(self):
        invoice = self.post_invoice(self.sales_invoice())
        receivable = Receivable.objects.get(sales_invoice=invoice)
        create_payment(
            direction=Payment.Direction.RECEIVE, partner=self.customer, amount=Decimal('10'),
            operator=self.admin, allocations=[{'receivable': receivable, 'amount': Decimal('10')}],
        )
        with self.assertRaises(DocActionError) as ctx:
            apply_action(invoice, DocAction.REVERSE, operator=self.admin)
        self.assertIn('已核销', ctx.exception.message)
        invoice.refresh_from_db()
        self.assertEqual(invoice.doc_status, DocStatus.COMPLETED)
        self.assertTrue(Receivable.objects.filter(sales_invoice=invoice).exists())


class ReceiptTest(FinanceTestBase):
    def test_partial_then_full_receipt(self):
        receivable = self.receivable()
        first = create_payment(
            direction='receive', partner=self.customer, amount=Decimal('50'),
            operator=self.admin, allocations=[{'receivable': receivable, 'amount': Decimal('50')}],
        )
        self.assertEqual(first.doc_status, DocStatus.COMPLETED)
        self.assertEqual(first.posted, Posted.POSTED)
        receivable.refresh_from_db()
        self.assertEqual(receivable.received_amount, Decimal('50.00'))
        self.assertEqual(receivable.status, Receivable.Status.PARTIAL)

        fact = Fact.objects.get(doc_type='payment', doc_id=first.pk)
        self.assertEqual(_sum(fact, self.bank, 'amount_acct_dr'), Decimal('50.00'))
        self.assertEqual(_sum(fact, self.receivable_account, 'amount_acct_cr'), Decimal('50.00'))

        create_payment(
            direction='receive', partner=self.customer, amount=Decimal('63'),
            operator=self.admin, allocations=[{'receivable': receivable, 'amount': Decimal('63')}],
        )
        receivable.refresh_from_db()
        self.assertEqual(receivable.received_amount, Decimal('113.00'))
        self.assertEqual(receivable.status, Receivable.Status.PAID)

    def test_receipt_with_discount(self):
        receivable = self.receivable()
        payment = create_payment(
            direction='receive', partner=self.customer, amount=Decimal('100'),
            operator=self.admin,
            allocations=[{'receivable': receivable, 'amount': Decimal('100'),
                          'discount_amount': Decimal('13')}],
        )
        receivable.refresh_from_db()
        self.assertEqual(receivable.received_amount, Decimal('113.00'))
        self.assertEqual(receivable.status, Receivable.Status.PAID)
        fact = Fact.objects.get(doc_type='payment', doc_id=payment.pk)
        self.assertEqual(_sum(fact, self.bank, 'amount_acct_dr'), Decimal('100.00'))
        self.assertEqual(_sum(fact, self.receivable_account, 'amount_acct_cr'), Decimal('113.00'))
        self.assertEqual(_sum(fact, self.discount, 'amount_acct_dr'), Decimal('13.00'))

    def test_over_receipt_rejected(self):
        receivable = self.receivable(amount='50')
        with self.assertRaises(ValueError):
            create_payment(
                direction='receive', partner=self.customer, amount=Decimal('80'),
                operator=self.admin,
                allocations=[{'receivable': receivable, 'amount': Decimal('80')}],
            )
        self.assertFalse(Payment.objects.exists())

    def test_prepayment_then_allocate(self):
        payment = create_payment(
            direction='receive', partner=self.customer, amount=Decimal('200'), operator=self.admin,
        )
        fact = Fact.objects.get(doc_type='payment', doc_id=payment.pk)
        self.assertEqual(_sum(fact, self.advance, 'amount_acct_cr'), Decimal('200.00'))

        receivable = self.receivable()
        allocate_payment(
            payment, [{'receivable': receivable, 'amount': Decimal('113')}], operator=self.admin,
        )
        payment.refresh_from_db()
        receivable.refresh_from_db()
        self.assertEqual(receivable.received_amount, Decimal('113.00'))
        self.assertEqual(payment.allocated_amount, Decimal('113.00'))
        self.assertEqual(payment.unallocated_amount, Decimal('87.00'))
        fact = Fact.objects.get(doc_type='payment', doc_id=payment.pk)
        self.assertEqual(_sum(fact, self.receivable_account, 'amount_acct_cr'), Decimal('113.00'))
        self.assertEqual(_sum(fact, self.advance, 'amount_acct_cr'), Decimal('87.00'))
        self.assertEqual(Fact.objects.filter(doc_type='payment', doc_id=payment.pk).count(), 1)

    def test_currency_mismatch_rejected(self):
        receivable = self.receivable(currency=self.usd, rate=Decimal('7'))
        with self.assertRaises(ValueError) as ctx:
            create_payment(
                direction='receive', partner=self.customer, amount=Decimal('10'),
                operator=self.admin,
                allocations=[{'receivable': receivable, 'amount': Decimal('10')}],
            )
        self.assertIn('币种', str(ctx.exception))

    def test_exchange_rate_mismatch_rejected(self):
        receivable = self.receivable(currency=self.usd, rate=Decimal('7'))
        with self.assertRaises(ValueError) as ctx:
            create_payment(
                direction='receive', partner=self.customer, amount=Decimal('10'),
                operator=self.admin, currency=self.usd, conversion_rate=Decimal('7.2'),
                allocations=[{'receivable': receivable, 'amount': Decimal('10')}],
            )
        self.assertIn('汇率', str(ctx.exception))

    def test_reverse_restores_balance(self):
        receivable = self.receivable()
        payment = create_payment(
            direction='receive', partner=self.customer, amount=Decimal('113'),
            operator=self.admin, allocations=[{'receivable': receivable, 'amount': Decimal('113')}],
        )
        receivable.refresh_from_db()
        self.assertEqual(receivable.status, Receivable.Status.PAID)

        reverse_payment_document(payment, operator=self.admin)
        payment.refresh_from_db()
        receivable.refresh_from_db()
        self.assertEqual(payment.doc_status, DocStatus.REVERSED)
        self.assertFalse(payment.applied)
        self.assertEqual(receivable.received_amount, Decimal('0.00'))
        self.assertEqual(receivable.status, Receivable.Status.UNPAID)
        self.assertEqual(
            Fact.objects.filter(doc_type='payment', doc_id=payment.pk, kind=Fact.Kind.REVERSAL).count(), 1,
        )


class PayablePaymentTest(FinanceTestBase):
    def test_register_payment_uses_unified_document(self):
        payable = self.payable()
        payment = register_payment(payable, Decimal('40'), operator=self.admin)
        payable.refresh_from_db()
        self.assertEqual(payable.paid_amount, Decimal('40.00'))
        self.assertEqual(payable.status, Payable.Status.PARTIAL)
        self.assertEqual(payment.direction, Payment.Direction.PAY)
        fact = Fact.objects.get(doc_type='payment', doc_id=payment.pk)
        self.assertEqual(_sum(fact, self.payable_account, 'amount_acct_dr'), Decimal('40.00'))
        self.assertEqual(_sum(fact, self.bank, 'amount_acct_cr'), Decimal('40.00'))

    def test_payment_over_open_amount_rejected(self):
        payable = self.payable()
        with self.assertRaises(ValueError):
            register_payment(payable, Decimal('200'), operator=self.admin)


class AllocationTest(FinanceTestBase):
    def test_manual_allocation_offsets_receivable_and_payable(self):
        receivable = self.receivable(partner=self.both)
        payable = self.payable(partner=self.both)
        allocation = create_allocation(
            partner=self.both,
            lines=[
                {'payable': payable, 'amount': Decimal('113')},
                {'receivable': receivable, 'amount': Decimal('113')},
            ],
            doc_date=DOC_DATE,
            operator=self.admin,
        )
        self.assertEqual(allocation.doc_status, DocStatus.COMPLETED)
        receivable.refresh_from_db()
        payable.refresh_from_db()
        self.assertEqual(receivable.received_amount, Decimal('113.00'))
        self.assertEqual(payable.paid_amount, Decimal('113.00'))
        fact = Fact.objects.get(doc_type='allocation', doc_id=allocation.pk)
        self.assertEqual(_sum(fact, self.payable_account, 'amount_acct_dr'), Decimal('113.00'))
        self.assertEqual(_sum(fact, self.receivable_account, 'amount_acct_cr'), Decimal('113.00'))

        apply_action(allocation, DocAction.REVERSE, operator=self.admin)
        receivable.refresh_from_db()
        payable.refresh_from_db()
        self.assertEqual(receivable.received_amount, Decimal('0.00'))
        self.assertEqual(payable.paid_amount, Decimal('0.00'))
        self.assertEqual(
            Fact.objects.filter(doc_type='allocation', doc_id=allocation.pk, kind=Fact.Kind.REVERSAL).count(),
            1,
        )

    def test_unbalanced_allocation_rejected(self):
        receivable = self.receivable(partner=self.both)
        payable = self.payable(partner=self.both)
        with self.assertRaises(ValueError) as ctx:
            create_allocation(
                partner=self.both,
                lines=[
                    {'payable': payable, 'amount': Decimal('100')},
                    {'receivable': receivable, 'amount': Decimal('50')},
                ],
                operator=self.admin,
            )
        self.assertIn('不平衡', str(ctx.exception))
        self.assertFalse(Allocation.objects.exists())


class MallOrderPostingTest(FinanceTestBase):
    def _order(self, *, final='113.00', status='pending'):
        channel = Channel.objects.get(code='mall')
        order = Order.objects.create(
            user=self.admin,
            channel=channel,
            order_number=f'AR-TEST-{uuid4().hex[:8]}',
            status=status,
            total_amount=Decimal(final),
            final_amount=Decimal(final),
            payment_method='wechat',
        )
        OrderItem.objects.create(
            order=order, product=self.product, sku=self.sku, quantity=1,
            unit_price=Decimal(final), total_price=Decimal(final),
            sku_code=self.sku.code, product_name=self.product.title,
        )
        return order

    def test_paid_order_posts_revenue_and_tax(self):
        from finance.models import TaxRate

        self.product.tax_rate = TaxRate.objects.get(code='vat_13')
        self.product.save(update_fields=['tax_rate'])
        order = self._order()
        with patch('orders.services._default_warehouse', return_value=None):
            pay_order(order, operator=self.admin)
        fact = Fact.objects.get(doc_type='mall_order', doc_id=order.pk)
        revenue = Account.objects.get(code='6001')
        tax_output = Account.objects.get(code='22210102')
        self.assertEqual(_sum(fact, self.bank, 'amount_acct_dr'), Decimal('113.00'))
        self.assertEqual(_sum(fact, revenue, 'amount_acct_cr'), Decimal('100.00'))
        self.assertEqual(_sum(fact, tax_output, 'amount_acct_cr'), Decimal('13.00'))

    def test_refund_reverses_order_fact(self):
        order = self._order()
        with patch('orders.services._default_warehouse', return_value=None):
            pay_order(order, operator=self.admin)
            refund_order(order, operator=self.admin)
        order.refresh_from_db()
        self.assertEqual(order.status, 'refunded')
        self.assertEqual(
            Fact.objects.filter(doc_type='mall_order', doc_id=order.pk, kind=Fact.Kind.REVERSAL).count(), 1,
        )
        from accounting.models import FactLine

        rows = FactLine.objects.filter(fact__doc_type='mall_order', fact__doc_id=order.pk)
        self.assertEqual(
            rows.aggregate(total=Sum('amount_acct_dr'))['total'],
            rows.aggregate(total=Sum('amount_acct_cr'))['total'],
        )


class FinanceApiTest(FinanceTestBase):
    def setUp(self):
        self.client = APIClient()

    def test_requires_auth(self):
        self.assertEqual(self.client.get('/api/finance/receivables/').status_code, 401)
        self.assertEqual(self.client.get('/api/finance/payments/').status_code, 401)

    def test_requires_permission(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {self.plain_token.key}')
        self.assertEqual(self.client.get('/api/finance/receivables/').status_code, 403)
        self.assertEqual(self.client.get('/api/finance/payments/').status_code, 403)

    def test_receivable_list_and_detail(self):
        invoice = self.post_invoice(self.sales_invoice())
        receivable = Receivable.objects.get(sales_invoice=invoice)
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {self.admin_token.key}')
        res = self.client.get('/api/finance/receivables/')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['count'], 1)
        self.assertEqual(res.data['results'][0]['outstanding'], str(receivable.amount))
        res = self.client.get(f'/api/finance/receivables/{receivable.pk}/')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['invoice_no'], invoice.doc_no)

    def test_create_payment_with_allocation(self):
        invoice = self.post_invoice(self.sales_invoice())
        receivable = Receivable.objects.get(sales_invoice=invoice)
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {self.admin_token.key}')
        payload = {
            'direction': 'receive',
            'partner': self.customer.pk,
            'amount': '113.00',
            'method': 'bank',
            'doc_date': DOC_DATE.isoformat(),
            'allocations': [{'receivable': receivable.pk, 'amount': '113.00'}],
        }
        res = self.client.post('/api/finance/payments/', payload, format='json')
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data['posted'], Posted.POSTED)
        self.assertEqual(res.data['allocated_amount'], '113.00')
        receivable.refresh_from_db()
        self.assertEqual(receivable.status, Receivable.Status.PAID)

        res = self.client.get('/api/finance/payments/')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['count'], 1)

        res = self.client.get(f'/api/finance/receivables/{receivable.pk}/')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['receipts'][0]['amount'], '113.00')

    def test_payment_reverse_endpoint(self):
        receivable = self.receivable()
        payment = create_payment(
            direction='receive', partner=self.customer, amount=Decimal('113'),
            operator=self.admin, allocations=[{'receivable': receivable, 'amount': Decimal('113')}],
        )
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {self.admin_token.key}')
        res = self.client.post(f'/api/finance/payments/{payment.pk}/reverse/', {}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['doc_status'], DocStatus.REVERSED)
        receivable.refresh_from_db()
        self.assertEqual(receivable.received_amount, Decimal('0.00'))
        res = self.client.get(f'/api/finance/receivables/{receivable.pk}/')
        self.assertEqual(res.data['receipts'], [])

    def test_create_allocation_endpoint(self):
        receivable = self.receivable(partner=self.both)
        payable = self.payable(partner=self.both)
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {self.admin_token.key}')
        payload = {
            'partner': self.both.pk,
            'doc_date': DOC_DATE.isoformat(),
            'lines': [
                {'payable': payable.pk, 'amount': '113.00'},
                {'receivable': receivable.pk, 'amount': '113.00'},
            ],
        }
        res = self.client.post('/api/finance/allocations/', payload, format='json')
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data['posted'], Posted.POSTED)
        res = self.client.get('/api/finance/allocations/')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['count'], 1)
