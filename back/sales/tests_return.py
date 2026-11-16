"""M3 补强：销售退货（红字销售发票 + 客户退货入库 + 应收冲减/退款应付）。"""
from decimal import Decimal

from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from accounting.models import Fact, Invoice
from common_doc.doc_status import DocAction, DocStatus, Posted
from common_doc.engine import apply_action
from common_doc.exceptions import DocActionError
from finance.models import Payable, Payment, Receivable
from finance.services import create_payment
from warehouse.models import InOut, WarehouseGoods

from . import services
from .tests import DOC_DATE, SalesBase, _sum


class SalesReturnTest(SalesBase):
    def _invoiced(self, quantity=Decimal('10')):
        order = self.make_order()
        services.confirm_order(order, operator=self.admin)
        item = order.items.get()
        services.deliver_order(
            order, [{'item_id': item.id, 'quantity': quantity}], operator=self.admin,
        )
        invoice = services.create_sales_invoice(order, operator=self.admin, doc_date=DOC_DATE)
        return invoice, order, item

    def _return(self, invoice, quantity, **kwargs):
        line = invoice.lines.get()
        return services.create_sales_return(
            invoice, items=[{'line_id': line.id, 'quantity': Decimal(str(quantity))}],
            operator=self.admin, doc_date=DOC_DATE, **kwargs,
        )

    def test_full_return_posts_reverse_entries_and_zeroes_ar(self):
        invoice, order, item = self._invoiced()
        red = self._return(invoice, 10)

        self.assertEqual(red.direction, Invoice.Direction.SALES)
        self.assertTrue(red.is_return)
        self.assertEqual(red.return_of_id, invoice.pk)
        self.assertEqual(red.sales_order_id, order.pk)
        self.assertEqual(red.doc_status, DocStatus.COMPLETED)
        self.assertEqual(red.posted, Posted.POSTED, red.posting_note)
        self.assertEqual(red.total_amount, Decimal('1017.00'))

        fact = self.fact_for(red)
        self.assertEqual(_sum(fact, self.revenue_account, 'amount_acct_dr'), Decimal('900.00'))
        self.assertEqual(_sum(fact, self.tax_output, 'amount_acct_dr'), Decimal('117.00'))
        self.assertEqual(
            _sum(fact, self.receivable_account, 'amount_acct_cr'), Decimal('1017.00'),
        )
        # 全额退货且未收款：原应收清零后删除，不产生退款应付
        self.assertFalse(Receivable.objects.filter(sales_invoice=invoice).exists())
        self.assertIsNone(red.refund_payable_id)
        self.assertEqual(red.return_ar_adjusted, Decimal('1017.00'))
        # 红字税额行为负，申报汇总可抵减
        tax_line = red.tax_lines.get()
        self.assertEqual(tax_line.base_amount, Decimal('-900.00'))
        self.assertEqual(tax_line.tax_amount, Decimal('-117.00'))

    def test_customer_return_increases_stock(self):
        invoice, order, item = self._invoiced()
        stock = WarehouseGoods.objects.get(warehouse=self.warehouse, sku=self.sku)
        self.assertEqual(stock.quantity, 90)
        red = self._return(invoice, 4)
        stock.refresh_from_db()
        self.assertEqual(stock.quantity, 94)
        inout = InOut.objects.get(io_type=InOut.Type.CUSTOMER_RETURN, source_doc=invoice.doc_no)
        self.assertEqual(inout.doc_status, DocStatus.COMPLETED)
        self.assertTrue(red.doc_no.startswith('SI'))

    def test_partial_return_after_partial_payment(self):
        invoice, order, item = self._invoiced()
        receivable = Receivable.objects.get(sales_invoice=invoice)
        create_payment(
            direction=Payment.Direction.RECEIVE,
            partner=self.customer,
            amount=Decimal('400'),
            doc_date=DOC_DATE,
            operator=self.admin,
            allocations=[{'receivable': receivable, 'amount': Decimal('400')}],
        )
        red = self._return(invoice, 4)
        receivable.refresh_from_db()
        self.assertEqual(red.total_amount, Decimal('406.80'))
        self.assertEqual(receivable.amount, Decimal('610.20'))
        self.assertEqual(receivable.received_amount, Decimal('400'))
        self.assertEqual(receivable.status, Receivable.Status.PARTIAL)
        self.assertIsNone(red.refund_payable_id)

    def test_return_after_full_payment_creates_refund_payable(self):
        invoice, order, item = self._invoiced()
        receivable = Receivable.objects.get(sales_invoice=invoice)
        create_payment(
            direction=Payment.Direction.RECEIVE,
            partner=self.customer,
            amount=receivable.amount,
            doc_date=DOC_DATE,
            operator=self.admin,
            allocations=[{'receivable': receivable, 'amount': receivable.amount}],
        )
        red = self._return(invoice, 10)
        receivable.refresh_from_db()
        self.assertEqual(receivable.amount, Decimal('1017.00'))
        self.assertEqual(receivable.status, Receivable.Status.PAID)
        self.assertEqual(red.return_ar_adjusted, Decimal('0'))
        payable = Payable.objects.get(pk=red.refund_payable_id)
        self.assertEqual(payable.partner_id, self.customer.pk)
        self.assertEqual(payable.amount, Decimal('1017.00'))
        self.assertIn(red.doc_no, payable.note)

    def test_over_return_rejected(self):
        invoice, order, item = self._invoiced()
        self._return(invoice, 6)
        with self.assertRaisesMessage(ValueError, '超出可退数'):
            self._return(invoice, 5)

    def test_red_invoice_cannot_return(self):
        invoice, order, item = self._invoiced()
        red = self._return(invoice, 2)
        with self.assertRaisesMessage(ValueError, '红字发票不能再退货'):
            self._return(red, 1)

    def test_return_without_stock_only_adjusts_finance(self):
        invoice, order, item = self._invoiced()
        stock = WarehouseGoods.objects.get(warehouse=self.warehouse, sku=self.sku)
        self._return(invoice, 3, return_stock=False)
        stock.refresh_from_db()
        self.assertEqual(stock.quantity, 90)
        self.assertFalse(InOut.objects.filter(io_type=InOut.Type.CUSTOMER_RETURN).exists())

    def test_non_integral_return_rejected(self):
        invoice, order, item = self._invoiced()
        with self.assertRaisesMessage(ValueError, '必须为整数'):
            self._return(invoice, Decimal('1.5'))

    def test_reverse_red_invoice_restores_receivable(self):
        invoice, order, item = self._invoiced()
        red = self._return(invoice, 10)
        self.assertFalse(Receivable.objects.filter(sales_invoice=invoice).exists())
        apply_action(red, DocAction.REVERSE, operator=self.admin)
        red.refresh_from_db()
        self.assertEqual(red.doc_status, DocStatus.REVERSED)
        receivable = Receivable.objects.get(sales_invoice=invoice)
        self.assertEqual(receivable.amount, Decimal('1017.00'))
        self.assertEqual(red.return_ar_adjusted, Decimal('0'))
        self.assertIsNone(red.refund_payable_id)

    def test_reverse_blocked_when_refund_paid(self):
        invoice, order, item = self._invoiced()
        receivable = Receivable.objects.get(sales_invoice=invoice)
        create_payment(
            direction=Payment.Direction.RECEIVE,
            partner=self.customer,
            amount=receivable.amount,
            doc_date=DOC_DATE,
            operator=self.admin,
            allocations=[{'receivable': receivable, 'amount': receivable.amount}],
        )
        red = self._return(invoice, 10)
        payable = Payable.objects.get(pk=red.refund_payable_id)
        create_payment(
            direction=Payment.Direction.PAY,
            partner=self.customer,
            amount=payable.amount,
            doc_date=DOC_DATE,
            operator=self.admin,
            allocations=[{'payable': payable, 'amount': payable.amount}],
        )
        with self.assertRaisesMessage(ValueError, '已付款'):
            apply_action(red, DocAction.REVERSE, operator=self.admin)

    def test_original_invoice_cannot_reverse_with_return(self):
        invoice, order, item = self._invoiced()
        self._return(invoice, 2)
        with self.assertRaisesMessage(DocActionError, '已有退货红字发票'):
            apply_action(invoice, DocAction.REVERSE, operator=self.admin)


class SalesReturnApiTest(SalesBase):
    def setUp(self):
        self.client = APIClient()

    def auth(self, token=None):
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {(token or self.admin_token).key}')

    def _invoice(self):
        order = self.make_order()
        services.confirm_order(order, operator=self.admin)
        item = order.items.get()
        services.deliver_order(
            order, [{'item_id': item.id, 'quantity': Decimal('10')}], operator=self.admin,
        )
        return services.create_sales_invoice(order, operator=self.admin, doc_date=DOC_DATE)

    def test_requires_auth_and_permission(self):
        response = self.client.get('/api/sales/invoices/')
        self.assertEqual(response.status_code, 401)
        self.auth(self.plain_token)
        response = self.client.get('/api/sales/invoices/')
        self.assertEqual(response.status_code, 403)
        response = self.client.post('/api/sales/invoices/1/return/', {})
        self.assertEqual(response.status_code, 403)

    def test_list_detail_and_return(self):
        invoice = self._invoice()
        self.auth()
        response = self.client.get('/api/sales/invoices/', {'is_return': 'false'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['direction'], 'sales')

        response = self.client.get(f'/api/sales/invoices/{invoice.id}/')
        self.assertEqual(response.status_code, 200)
        line = response.data['lines'][0]
        self.assertEqual(Decimal(line['returnable_quantity']), Decimal('10'))

        response = self.client.post(f'/api/sales/invoices/{invoice.id}/return/', {
            'lines': [{'line_id': line['id'], 'quantity': '4'}],
            'doc_date': DOC_DATE.isoformat(),
            'return_stock': True,
        }, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        self.assertTrue(response.data['is_return'])
        self.assertEqual(Decimal(response.data['total_amount']), Decimal('406.80'))
        self.assertEqual(response.data['return_of'], invoice.id)

        response = self.client.get(f'/api/sales/invoices/{invoice.id}/')
        self.assertEqual(Decimal(response.data['lines'][0]['returnable_quantity']), Decimal('6'))

    def test_return_exceeding_quantity_returns_400(self):
        invoice = self._invoice()
        self.auth()
        line = invoice.lines.get()
        response = self.client.post(f'/api/sales/invoices/{invoice.id}/return/', {
            'lines': [{'line_id': line.id, 'quantity': '11'}],
        }, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('超出可退数', response.data['error'])
