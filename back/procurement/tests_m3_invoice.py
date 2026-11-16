"""M3-3 三单匹配 / 采购发票增强 / 批量发票 / 采购退货。"""
from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db.models import Sum
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from accounting.models import Account, AcctSchema, Fact, Invoice, InvoiceLine, InvoicePaySchedule
from common_doc.doc_status import DocAction, DocStatus, Posted
from common_doc.engine import apply_action
from common_doc.models import Currency
from core.services import next_number
from finance.models import Payable, PaymentTerm
from partners.models import BusinessPartner
from products.models import Product
from products.services import ensure_default_sku
from purchase.models import PurchaseOrderItem
from purchase.services import confirm_order, create_order, receive_order
from warehouse.models import Warehouse, WarehouseGoods

from . import services
from .models import InvoiceBatch, InvoiceBatchLine, MatchInv, MatchPO

User = get_user_model()

DOC_DATE = date(2035, 8, 10)


def _sum(fact, account, field):
    return fact.lines.filter(account=account).aggregate(total=Sum(field))['total'] or Decimal('0')


class InvoiceMatchBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.schema = AcctSchema.objects.get(name='主账套')
        cls.cny = Currency.objects.get(code='CNY')
        cls.inventory = Account.objects.get(code='1405')
        cls.grir = Account.objects.get(code='220202')
        cls.payable_account = Account.objects.get(code='220201')
        cls.tax_input = Account.objects.get(code='22210101')
        cls.variance = Account.objects.get(code='1404')
        cls.admin = User.objects.create_superuser('m3_admin', 'm3@test.com', 'pwd12345')
        cls.admin_token = Token.objects.create(user=cls.admin)
        cls.plain = User.objects.create_user('m3_plain', 'm3plain@test.com', 'pwd12345')
        cls.plain_token = Token.objects.create(user=cls.plain)
        cls.supplier = BusinessPartner.objects.create(
            name='M3 供应商', type=BusinessPartner.Type.SUPPLIER,
        )
        cls.other_supplier = BusinessPartner.objects.create(
            name='M3 备选供应商', type=BusinessPartner.Type.SUPPLIER,
        )
        cls.warehouse = Warehouse.objects.create(name='M3 仓', code='M3-WH')
        cls.product = Product.objects.create(
            title='M3 采购商品', slug='m3-purchase-product', content='', status='published',
        )
        cls.sku = ensure_default_sku(cls.product, price='100.00')
        cls.po = create_order(
            partner=cls.supplier,
            items=[{'sku': cls.sku, 'quantity': 10, 'unit_price': Decimal('5')}],
            operator=cls.admin, warehouse=cls.warehouse, order_date=DOC_DATE,
        )
        confirm_order(cls.po, operator=cls.admin)
        receive_order(cls.po, [{'item_id': cls.po.items.get().id, 'quantity': 10}], operator=cls.admin)
        cls.po.refresh_from_db()
        cls.po_item = cls.po.items.get()

    def purchase_invoice(self, *, qty=Decimal('10'), price=Decimal('6'),
                         tax_rate=Decimal('0.13'), po=None, link_po=True, link_item=True,
                         partner=None, doc_date=DOC_DATE):
        invoice = Invoice.objects.create(
            doc_no=next_number('purchase_invoice'),
            direction=Invoice.Direction.PURCHASE,
            doc_date=doc_date,
            schema=self.schema,
            currency=self.cny,
            conversion_rate=Decimal('1'),
            partner=partner or self.supplier,
            purchase_order=po if po is not None else (self.po if link_po else None),
        )
        InvoiceLine.objects.create(
            invoice=invoice, line_no=1, product=self.product, sku=self.sku,
            quantity=qty, unit_price=price, tax_rate=tax_rate,
            purchase_order_item=self.po_item if link_item else None,
        )
        return invoice

    def complete(self, invoice):
        apply_action(invoice, DocAction.COMPLETE, operator=self.admin)
        invoice.refresh_from_db()
        return invoice

    def fact_for(self, invoice):
        return Fact.objects.get(
            doc_type=invoice.doc_type, doc_id=invoice.pk,
            posting_type=Fact.PostingType.ACTUAL, kind=Fact.Kind.ORIGINAL,
        )


class PurchaseInvoicePostingTest(InvoiceMatchBase):
    def test_price_variance_posting_and_match(self):
        invoice = self.complete(self.purchase_invoice())
        self.assertEqual(invoice.doc_status, DocStatus.COMPLETED)
        self.assertEqual(invoice.posted, Posted.POSTED, invoice.posting_note)

        fact = self.fact_for(invoice)
        self.assertEqual(_sum(fact, self.grir, 'amount_acct_dr'), Decimal('50.00'))
        self.assertEqual(_sum(fact, self.variance, 'amount_acct_dr'), Decimal('10.00'))
        self.assertEqual(_sum(fact, self.tax_input, 'amount_acct_dr'), Decimal('7.80'))
        self.assertEqual(_sum(fact, self.payable_account, 'amount_acct_cr'), Decimal('67.80'))
        self.assertEqual(_sum(fact, self.inventory, 'amount_acct_dr'), Decimal('0'))

        match = MatchPO.objects.get(invoice_line__invoice=invoice)
        self.assertEqual(match.status, MatchPO.Status.PRICE_DIFF)
        self.assertEqual(match.quantity_diff, Decimal('0.0000'))
        self.assertEqual(match.price_diff_amount, Decimal('10.00'))
        inv = MatchInv.objects.get(invoice_line__invoice=invoice)
        self.assertEqual(inv.status, MatchInv.Status.MATCHED)
        self.assertEqual(inv.received_quantity, Decimal('10.0000'))

        payable = Payable.objects.get(purchase_order=self.po)
        self.assertEqual(payable.amount, Decimal('60.00'))

        schedule = InvoicePaySchedule.objects.get(invoice=invoice)
        self.assertEqual(schedule.amount, Decimal('67.80'))
        self.assertEqual(schedule.due_date, DOC_DATE)

    def test_quantity_diff_allowed(self):
        invoice = self.complete(self.purchase_invoice(qty=Decimal('12'), price=Decimal('5'), tax_rate=Decimal('0')))
        match = MatchPO.objects.get(invoice_line__invoice=invoice)
        self.assertEqual(match.status, MatchPO.Status.QTY_DIFF)
        self.assertEqual(match.quantity_diff, Decimal('2.0000'))
        inv = MatchInv.objects.get(invoice_line__invoice=invoice)
        self.assertEqual(inv.status, MatchInv.Status.QTY_DIFF)
        fact = self.fact_for(invoice)
        self.assertEqual(_sum(fact, self.grir, 'amount_acct_dr'), Decimal('60.00'))
        self.assertEqual(_sum(fact, self.payable_account, 'amount_acct_cr'), Decimal('60.00'))
        self.assertEqual(_sum(fact, self.variance, 'amount_acct_dr'), Decimal('0'))

    def test_legacy_unmatched_invoice_keeps_inventory_posting(self):
        invoice = self.complete(self.purchase_invoice(link_po=False, link_item=False))
        fact = self.fact_for(invoice)
        self.assertEqual(_sum(fact, self.inventory, 'amount_acct_dr'), Decimal('60.00'))
        self.assertEqual(_sum(fact, self.grir, 'amount_acct_dr'), Decimal('0'))
        self.assertFalse(MatchPO.objects.filter(invoice_line__invoice=invoice).exists())
        payable = Payable.objects.get(purchase_order=self.po)
        self.assertEqual(payable.amount, Decimal('50.00'))

    def test_payment_term_schedule(self):
        term = PaymentTerm.objects.create(name='月结30天', net_days=30)
        invoice = self.purchase_invoice(qty=Decimal('10'), price=Decimal('5'), tax_rate=Decimal('0'))
        invoice.payment_term = term
        invoice.save(update_fields=['payment_term'])
        self.complete(invoice)
        schedule = InvoicePaySchedule.objects.get(invoice=invoice)
        self.assertEqual(schedule.due_date, DOC_DATE + timedelta(days=30))
        self.assertEqual(schedule.amount, Decimal('50.00'))

    def test_repost_is_idempotent(self):
        invoice = self.complete(self.purchase_invoice())
        fact1 = self.fact_for(invoice)
        from accounting.posting import repost_invoice
        repost_invoice(invoice)
        facts = Fact.objects.filter(
            doc_type=invoice.doc_type, doc_id=invoice.pk,
            posting_type=Fact.PostingType.ACTUAL, kind=Fact.Kind.ORIGINAL,
        )
        self.assertEqual(facts.count(), 1)
        self.assertEqual(_sum(facts.get(), self.grir, 'amount_acct_dr'), Decimal('50.00'))
        self.assertNotEqual(fact1.pk, None)


class PurchaseReturnTest(InvoiceMatchBase):
    def test_return_creates_stock_and_red_invoice(self):
        invoice = self.complete(self.purchase_invoice(qty=Decimal('10'), price=Decimal('5'), tax_rate=Decimal('0.13')))
        line = invoice.lines.get()
        red = services.create_purchase_return(
            invoice, items=[{'line_id': line.id, 'quantity': Decimal('4')}], operator=self.admin,
        )
        self.assertTrue(red.is_return)
        self.assertEqual(red.return_of_id, invoice.id)
        self.assertEqual(red.lines.get().quantity, Decimal('4.0000'))
        goods_qty = WarehouseGoods.objects.filter(sku=self.sku).aggregate(
            total=Sum('quantity'),
        )['total']
        self.assertEqual(goods_qty, 6)

        self.complete(red)
        fact = self.fact_for(red)
        self.assertEqual(_sum(fact, self.payable_account, 'amount_acct_dr'), Decimal('22.60'))
        self.assertEqual(_sum(fact, self.grir, 'amount_acct_cr'), Decimal('20.00'))
        self.assertEqual(_sum(fact, self.tax_input, 'amount_acct_cr'), Decimal('2.60'))
        payable = Payable.objects.get(purchase_order=self.po)
        self.assertEqual(payable.amount, Decimal('30.00'))

    def test_return_quantity_limit(self):
        invoice = self.complete(self.purchase_invoice(qty=Decimal('10'), price=Decimal('5'), tax_rate=Decimal('0')))
        line = invoice.lines.get()
        with self.assertRaises(ValueError):
            services.create_purchase_return(
                invoice, items=[{'line_id': line.id, 'quantity': Decimal('11')}],
                operator=self.admin, return_stock=False,
            )
        services.create_purchase_return(
            invoice, items=[{'line_id': line.id, 'quantity': Decimal('8')}],
            operator=self.admin, return_stock=False,
        )
        self.complete(Invoice.objects.get(return_of=invoice))
        with self.assertRaises(ValueError):
            services.create_purchase_return(
                invoice, items=[{'line_id': line.id, 'quantity': Decimal('3')}],
                operator=self.admin, return_stock=False,
            )

    def test_return_requires_completed_invoice(self):
        invoice = self.purchase_invoice()
        with self.assertRaises(ValueError):
            services.create_purchase_return(
                invoice, items=[{'line_id': invoice.lines.get().id, 'quantity': Decimal('1')}],
                operator=self.admin, return_stock=False,
            )


class InvoiceBatchTest(InvoiceMatchBase):
    def _two_invoices(self):
        first = self.purchase_invoice(qty=Decimal('5'), price=Decimal('5'), tax_rate=Decimal('0'))
        second = self.purchase_invoice(qty=Decimal('5'), price=Decimal('5'), tax_rate=Decimal('0'))
        return first, second

    def test_batch_complete_posts_all(self):
        first, second = self._two_invoices()
        batch = services.create_invoice_batch([first, second], operator=self.admin, doc_date=DOC_DATE)
        self.assertTrue(batch.doc_no.startswith('IB'))
        self.assertEqual(batch.total_amount, Decimal('50.00'))
        apply_action(batch, DocAction.COMPLETE, operator=self.admin)
        batch.refresh_from_db()
        first.refresh_from_db()
        second.refresh_from_db()
        self.assertEqual(batch.doc_status, DocStatus.COMPLETED)
        self.assertEqual(first.doc_status, DocStatus.COMPLETED)
        self.assertEqual(second.doc_status, DocStatus.COMPLETED)
        self.assertEqual(batch.invoice_count, 2)

    def test_batch_rejects_mixed_partner_and_non_draft(self):
        first, second = self._two_invoices()
        second.partner = self.other_supplier
        second.save(update_fields=['partner'])
        with self.assertRaises(ValueError):
            services.create_invoice_batch([first, second], operator=self.admin)
        self.complete(first)
        with self.assertRaises(ValueError):
            services.create_invoice_batch([first], operator=self.admin)

    def test_batch_empty_rejected(self):
        with self.assertRaises(ValueError):
            services.create_invoice_batch([], operator=self.admin)


class InvoiceApiTest(InvoiceMatchBase):
    def setUp(self):
        self.client = APIClient()

    def _login(self, token):
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')

    def test_requires_auth(self):
        invoice = self.purchase_invoice()
        resp = self.client.get(f'/api/procurement/invoices/{invoice.pk}/match/')
        self.assertEqual(resp.status_code, 401)

    def test_plain_user_forbidden(self):
        invoice = self.purchase_invoice()
        self._login(self.plain_token)
        resp = self.client.get(f'/api/procurement/invoices/{invoice.pk}/match/')
        self.assertEqual(resp.status_code, 403)

    def test_match_run_and_summary(self):
        invoice = self.purchase_invoice()
        self._login(self.admin_token)
        resp = self.client.post(f'/api/procurement/invoices/{invoice.pk}/match/', {}, format='json')
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertEqual(resp.data['summary']['line_count'], 1)
        resp = self.client.get(f'/api/procurement/invoices/{invoice.pk}/match/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data['po']), 1)
        self.assertEqual(resp.data['po'][0]['status'], MatchPO.Status.PRICE_DIFF)

    def test_return_api(self):
        invoice = self.complete(self.purchase_invoice(qty=Decimal('10'), price=Decimal('5'), tax_rate=Decimal('0')))
        self._login(self.admin_token)
        resp = self.client.post(
            f'/api/procurement/invoices/{invoice.pk}/return/',
            {'lines': [{'line_id': invoice.lines.get().id, 'quantity': '2'}], 'return_stock': False},
            format='json',
        )
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertTrue(resp.data['is_return'])
        resp = self.client.post(
            f'/api/procurement/invoices/{invoice.pk}/return/',
            {'lines': [{'line_id': invoice.lines.get().id, 'quantity': '99'}]},
            format='json',
        )
        self.assertEqual(resp.status_code, 400)

    def test_batch_api(self):
        first = self.purchase_invoice(qty=Decimal('2'), price=Decimal('5'), tax_rate=Decimal('0'))
        second = self.purchase_invoice(qty=Decimal('3'), price=Decimal('5'), tax_rate=Decimal('0'))
        self._login(self.admin_token)
        resp = self.client.post(
            '/api/procurement/invoice-batches/create/',
            {'invoice_ids': [first.pk, second.pk], 'doc_date': DOC_DATE.isoformat()},
            format='json',
        )
        self.assertEqual(resp.status_code, 201, resp.data)
        batch_id = resp.data['id']
        resp = self.client.post(f'/api/procurement/invoice-batches/{batch_id}/complete/', {}, format='json')
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertEqual(resp.data['doc_status'], DocStatus.COMPLETED)
        first.refresh_from_db()
        self.assertEqual(first.doc_status, DocStatus.COMPLETED)
        resp = self.client.get('/api/procurement/invoice-batches/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['count'], 1)
