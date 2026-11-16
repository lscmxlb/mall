"""M3-5 POS 收银：开班 → 收银（出库/开票/收款）→ 班结现金抽屉。"""
from datetime import date
from decimal import Decimal

from django.db.models import Sum
from rest_framework.test import APIClient

from accounting.models import Account, Fact, Invoice
from common_doc.doc_status import DocStatus
from finance.models import Payment, Receivable
from pricing.models import (
    DiscountBreak, DiscountSchema, PriceList, PriceListVersion, ProductPrice,
)
from warehouse.models import InOut, WarehouseGoods

from . import pos_services
from .models import PosOrder, PosPayment, PosShift, PosTerminal
from .tests import SalesBase


def _sum(fact, account, field):
    return fact.lines.filter(account=account).aggregate(total=Sum(field))['total'] or Decimal('0')


class PosBase(SalesBase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.cash_account = Account.objects.get(code='1001')
        cls.bank_account = Account.objects.get(code='1002')
        cls.terminal = PosTerminal.objects.create(
            name='前台收银台', warehouse=cls.warehouse, currency=cls.cny,
            customer=cls.customer, is_active=True, created_by=cls.admin,
        )

    def pos_lines(self, *, qty='2', price='100', discount='0', tax='0.13'):
        return [{
            'sku': self.sku,
            'quantity': Decimal(qty),
            'unit_price': Decimal(price),
            'discount_percent': Decimal(discount),
            'tax_rate': Decimal(tax),
        }]

    def pos_payments(self, *, amount='226.00', method=PosPayment.Method.CASH, tendered=None):
        row = {'method': method, 'amount': Decimal(amount)}
        if tendered is not None:
            row['tendered'] = Decimal(tendered)
        return [row]

    def open_shift(self, **kwargs):
        return pos_services.open_shift(
            terminal=kwargs.pop('terminal', self.terminal),
            operator=kwargs.pop('operator', self.admin),
            opening_cash=kwargs.pop('opening_cash', Decimal('100')),
            **kwargs,
        )

    def checkout(self, **kwargs):
        return pos_services.checkout(
            terminal=kwargs.pop('terminal', self.terminal),
            lines=kwargs.pop('lines', self.pos_lines()),
            payments=kwargs.pop('payments', self.pos_payments()),
            operator=kwargs.pop('operator', self.admin),
            **kwargs,
        )

    def fact_for(self, doc):
        return Fact.objects.get(
            doc_type=doc.doc_type, doc_id=doc.pk,
            posting_type=Fact.PostingType.ACTUAL, kind=Fact.Kind.ORIGINAL,
        )


class PosShiftTest(PosBase):
    def test_open_shift_and_second_open_rejected(self):
        shift = self.open_shift(opening_cash=Decimal('100'))
        self.assertTrue(shift.code.startswith('PS'))
        self.assertEqual(shift.status, PosShift.Status.OPEN)
        self.assertEqual(shift.opened_by, self.admin)
        summary = pos_services.shift_summary(shift)
        self.assertEqual(summary['expected_cash'], Decimal('100.00'))
        with self.assertRaisesMessage(ValueError, '未班结'):
            self.open_shift()

    def test_checkout_requires_open_shift(self):
        terminal = PosTerminal.objects.create(
            name='未开班终端', warehouse=self.warehouse, currency=self.cny,
        )
        with self.assertRaisesMessage(ValueError, '请先开班'):
            self.checkout(terminal=terminal)

    def test_checkout_on_closed_shift_rejected(self):
        shift = self.open_shift()
        pos_services.close_shift(shift, counted_cash=Decimal('100'), operator=self.admin)
        with self.assertRaisesMessage(ValueError, '请先开班'):
            self.checkout()
        with self.assertRaisesMessage(ValueError, '已班结'):
            self.checkout(shift=shift)

    def test_close_shift_balances_cash_drawer(self):
        shift = self.open_shift(opening_cash=Decimal('100'))
        self.checkout(payments=self.pos_payments(tendered='250.00'))
        shift.refresh_from_db()
        summary = pos_services.shift_summary(shift)
        self.assertEqual(summary['cash_total'], Decimal('226.00'))
        self.assertEqual(summary['expected_cash'], Decimal('326.00'))

        shift = pos_services.close_shift(
            shift, counted_cash=Decimal('326'), operator=self.admin,
        )
        self.assertEqual(shift.status, PosShift.Status.CLOSED)
        self.assertEqual(shift.expected_cash, Decimal('326.00'))
        self.assertEqual(shift.counted_cash, Decimal('326.00'))
        self.assertEqual(shift.cash_difference, Decimal('0.00'))
        self.assertEqual(shift.sales_count, 1)
        self.assertEqual(shift.sales_total, Decimal('226.00'))
        with self.assertRaisesMessage(ValueError, '已班结'):
            pos_services.close_shift(
                shift, counted_cash=Decimal('326'), operator=self.admin,
            )

    def test_close_shift_records_shortage(self):
        shift = self.open_shift(opening_cash=Decimal('100'))
        self.checkout()
        shift = pos_services.close_shift(
            shift, counted_cash=Decimal('320'), operator=self.admin,
        )
        self.assertEqual(shift.cash_difference, Decimal('-6.00'))

    def test_reopen_after_close(self):
        shift = self.open_shift()
        pos_services.close_shift(shift, counted_cash=Decimal('100'), operator=self.admin)
        new_shift = self.open_shift(opening_cash=Decimal('50'))
        self.assertNotEqual(new_shift.pk, shift.pk)
        self.assertEqual(new_shift.status, PosShift.Status.OPEN)

    def test_non_cash_sale_does_not_increase_drawer(self):
        shift = self.open_shift(opening_cash=Decimal('100'))
        self.checkout(payments=self.pos_payments(method=PosPayment.Method.WECHAT))
        summary = pos_services.shift_summary(shift)
        self.assertEqual(summary['cash_total'], Decimal('0.00'))
        self.assertEqual(summary['non_cash_total'], Decimal('226.00'))
        self.assertEqual(summary['expected_cash'], Decimal('100.00'))


class PosCheckoutTest(PosBase):
    def test_checkout_cash_posts_stock_invoice_and_payment(self):
        self.open_shift(opening_cash=Decimal('100'))
        order = self.checkout(payments=self.pos_payments(tendered='250.00'))

        self.assertTrue(order.code.startswith('POS'))
        self.assertEqual(order.total_amount, Decimal('226.00'))
        self.assertEqual(order.paid_amount, Decimal('226.00'))
        self.assertEqual(order.change_amount, Decimal('24.00'))
        self.assertEqual(order.status, PosOrder.Status.COMPLETED)

        stock = WarehouseGoods.objects.get(warehouse=self.warehouse, sku=self.sku)
        self.assertEqual(stock.quantity, 98)
        self.assertIsNotNone(order.inout_id)
        self.assertEqual(order.inout.io_type, InOut.Type.SALES_ISSUE)
        self.assertEqual(order.inout.source_doc, order.code)
        self.assertEqual(order.inout.doc_status, DocStatus.COMPLETED)

        invoice = order.invoice
        self.assertIsNotNone(invoice)
        self.assertEqual(invoice.direction, Invoice.Direction.SALES)
        self.assertEqual(invoice.doc_status, DocStatus.COMPLETED)
        self.assertEqual(invoice.total_amount, Decimal('226.00'))
        receivable = Receivable.objects.get(sales_invoice=invoice)
        self.assertEqual(receivable.received_amount, Decimal('226.00'))
        self.assertEqual(receivable.open_amount, Decimal('0.00'))
        self.assertEqual(receivable.status, Receivable.Status.PAID)

        payment_row = PosPayment.objects.get(order=order)
        self.assertEqual(payment_row.method, PosPayment.Method.CASH)
        self.assertEqual(payment_row.amount, Decimal('226.00'))
        self.assertEqual(payment_row.change, Decimal('24.00'))
        payment = payment_row.finance_payment
        self.assertIsNotNone(payment)
        self.assertEqual(payment.method, Payment.Method.CASH)
        self.assertEqual(payment.amount, Decimal('226.00'))

        cogs_fact = self.fact_for(order.inout)
        self.assertEqual(_sum(cogs_fact, self.cogs, 'amount_acct_dr'), Decimal('20.00'))
        self.assertEqual(_sum(cogs_fact, self.inventory, 'amount_acct_cr'), Decimal('20.00'))
        invoice_fact = self.fact_for(invoice)
        self.assertEqual(_sum(invoice_fact, self.revenue_account, 'amount_acct_cr'), Decimal('200.00'))
        self.assertEqual(_sum(invoice_fact, self.tax_output, 'amount_acct_cr'), Decimal('26.00'))
        self.assertEqual(_sum(invoice_fact, self.receivable_account, 'amount_acct_dr'), Decimal('226.00'))
        payment_fact = self.fact_for(payment)
        self.assertEqual(_sum(payment_fact, self.cash_account, 'amount_acct_dr'), Decimal('226.00'))
        self.assertEqual(_sum(payment_fact, self.receivable_account, 'amount_acct_cr'), Decimal('226.00'))

    def test_discount_and_cash_change(self):
        self.open_shift(opening_cash=Decimal('100'))
        order = self.checkout(
            lines=self.pos_lines(discount='10'),
            payments=self.pos_payments(amount='203.40', tendered='300.00'),
        )
        self.assertEqual(order.discount_amount, Decimal('20.00'))
        self.assertEqual(order.subtotal, Decimal('180.00'))
        self.assertEqual(order.tax_amount, Decimal('23.40'))
        self.assertEqual(order.total_amount, Decimal('203.40'))
        self.assertEqual(order.change_amount, Decimal('96.60'))
        fact = self.fact_for(order.invoice)
        self.assertEqual(_sum(fact, self.revenue_account, 'amount_acct_cr'), Decimal('180.00'))
        self.assertEqual(_sum(fact, self.tax_output, 'amount_acct_cr'), Decimal('23.40'))

    def test_split_cash_and_wechat_payments(self):
        self.open_shift(opening_cash=Decimal('100'))
        order = self.checkout(payments=[
            {'method': PosPayment.Method.CASH, 'amount': Decimal('100')},
            {'method': PosPayment.Method.WECHAT, 'amount': Decimal('126')},
        ])
        rows = order.payments.order_by('method')
        self.assertEqual(rows.count(), 2)
        self.assertEqual(
            {row.method: row.amount for row in rows},
            {PosPayment.Method.CASH: Decimal('100.00'), PosPayment.Method.WECHAT: Decimal('126.00')},
        )
        methods = {
            row.finance_payment.method for row in rows
        }
        self.assertEqual(methods, {Payment.Method.CASH, Payment.Method.BANK})
        receivable = Receivable.objects.get(sales_invoice=order.invoice)
        self.assertEqual(receivable.status, Receivable.Status.PAID)
        summary = pos_services.shift_summary(order.shift)
        self.assertEqual(summary['cash_total'], Decimal('100.00'))
        self.assertEqual(summary['non_cash_total'], Decimal('126.00'))
        self.assertEqual(summary['expected_cash'], Decimal('200.00'))

    def test_payment_mismatch_rolls_back(self):
        shift = self.open_shift(opening_cash=Decimal('100'))
        with self.assertRaisesMessage(ValueError, '支付合计'):
            self.checkout(payments=self.pos_payments(amount='225.00'))
        self.assertEqual(shift.pos_orders.count(), 0)
        self.assertFalse(Invoice.objects.exists())
        stock = WarehouseGoods.objects.get(warehouse=self.warehouse, sku=self.sku)
        self.assertEqual(stock.quantity, 100)

    def test_non_integral_quantity_rejected(self):
        self.open_shift()
        with self.assertRaisesMessage(ValueError, '整数基本单位'):
            self.checkout(lines=self.pos_lines(qty='1.5'))
        self.assertEqual(PosOrder.objects.count(), 0)

    def test_insufficient_stock_rolls_back(self):
        self.open_shift()
        with self.assertRaisesMessage(ValueError, '库存不足'):
            self.checkout(
                lines=self.pos_lines(qty='200'),
                payments=self.pos_payments(amount='22600.00'),
            )
        self.assertEqual(PosOrder.objects.count(), 0)
        self.assertFalse(Invoice.objects.exists())
        stock = WarehouseGoods.objects.get(warehouse=self.warehouse, sku=self.sku)
        self.assertEqual(stock.quantity, 100)

    def test_price_list_discount_not_double_applied(self):
        schema = DiscountSchema.objects.create(
            code='POS-DISC', name='POS 折扣',
        )
        DiscountBreak.objects.create(
            schema=schema, min_qty=Decimal('0'), discount_percent=Decimal('10'),
        )
        price_list = PriceList.objects.create(
            code='POS-PL', name='POS 零售价', list_type=PriceList.ListType.SALES,
            currency=self.cny, is_active=True, discount_schema=schema,
        )
        version = PriceListVersion.objects.create(
            price_list=price_list, version_no=1, valid_from=date(2020, 1, 1),
        )
        ProductPrice.objects.create(
            version=version, sku=self.sku, price=Decimal('88'), min_qty=Decimal('0'),
        )
        self.terminal.price_list = price_list
        self.terminal.save(update_fields=['price_list'])
        self.open_shift()

        order = self.checkout(
            lines=[{'sku': self.sku, 'quantity': Decimal('2'), 'tax_rate': Decimal('0.13')}],
            payments=self.pos_payments(amount='178.99'),
        )
        line = order.lines.get()
        self.assertEqual(line.unit_price, Decimal('88.000000'))
        self.assertEqual(line.discount_percent, Decimal('10.0000'))
        self.assertEqual(line.amount, Decimal('158.40'))
        self.assertEqual(order.total_amount, Decimal('178.99'))

    def test_walkin_customer_created_when_terminal_has_none(self):
        terminal = PosTerminal.objects.create(
            name='散客终端', warehouse=self.warehouse, currency=self.cny,
        )
        shift = pos_services.open_shift(
            terminal=terminal, operator=self.admin, opening_cash=Decimal('0'),
        )
        order = self.checkout(terminal=terminal, shift=shift)
        self.assertEqual(order.customer.name, 'POS 散客')
        self.assertEqual(order.customer.type, 'customer')

    def test_receipt_text(self):
        self.open_shift()
        order = self.checkout(payments=self.pos_payments(tendered='250.00'))
        text = pos_services.receipt_text(order)
        self.assertIn('前台收银台', text)
        self.assertIn(order.code, text)
        self.assertIn('合计：226.00', text)
        self.assertIn('现金：226.00', text)
        self.assertIn('找零：24.00', text)


class PosTerminalTest(PosBase):
    def test_inactive_terminal_rejected(self):
        self.terminal.is_active = False
        self.terminal.save(update_fields=['is_active'])
        with self.assertRaisesMessage(ValueError, '已停用'):
            self.open_shift()
        with self.assertRaisesMessage(ValueError, '已停用'):
            self.checkout()

    def test_delete_terminal_guard(self):
        shift = self.open_shift()
        with self.assertRaisesMessage(ValueError, '班次记录'):
            pos_services.delete_terminal(self.terminal)
        pos_services.close_shift(shift, counted_cash=Decimal('100'), operator=self.admin)
        spare = PosTerminal.objects.create(
            name='备用终端', warehouse=self.warehouse, currency=self.cny,
        )
        pos_services.delete_terminal(spare)
        self.assertFalse(PosTerminal.objects.filter(pk=spare.pk).exists())


class PosApiTest(PosBase):
    def setUp(self):
        self.api = APIClient()

    def auth(self, token=None):
        self.api.credentials(HTTP_AUTHORIZATION=f'Token {(token or self.admin_token).key}')

    def test_auth_and_permissions(self):
        response = self.api.get('/api/sales/pos/terminals/')
        self.assertEqual(response.status_code, 401)
        self.auth(self.plain_token)
        response = self.api.get('/api/sales/pos/terminals/')
        self.assertEqual(response.status_code, 403)
        self.auth()
        response = self.api.get('/api/sales/pos/terminals/')
        self.assertEqual(response.status_code, 200)

    def test_terminal_crud(self):
        self.auth()
        response = self.api.post('/api/sales/pos/terminals/create/', {
            'name': 'API 终端', 'warehouse_id': self.warehouse.id,
            'customer_id': self.customer.id, 'currency_id': self.cny.id,
        }, format='json')
        self.assertEqual(response.status_code, 201, response.content)
        terminal_id = response.data['id']
        self.assertTrue(response.data['code'].startswith('PT'))

        response = self.api.put(f'/api/sales/pos/terminals/{terminal_id}/update/', {
            'name': 'API 终端改名', 'warehouse_id': self.warehouse.id,
        }, format='json')
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.data['name'], 'API 终端改名')

        response = self.api.get(f'/api/sales/pos/terminals/{terminal_id}/')
        self.assertEqual(response.status_code, 200)
        response = self.api.delete(f'/api/sales/pos/terminals/{terminal_id}/delete/')
        self.assertEqual(response.status_code, 204)

    def test_shift_checkout_receipt_close_flow(self):
        self.auth()
        response = self.api.post('/api/sales/pos/shifts/open/', {
            'terminal_id': self.terminal.id, 'opening_cash': '100.00',
        }, format='json')
        self.assertEqual(response.status_code, 201, response.content)
        shift_id = response.data['shift']['id']

        response = self.api.get(f'/api/sales/pos/shifts/current/?terminal_id={self.terminal.id}')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['shift']['id'], shift_id)

        response = self.api.post('/api/sales/pos/orders/checkout/', {
            'terminal_id': self.terminal.id,
            'lines': [{
                'sku_id': self.sku.id, 'quantity': '2',
                'unit_price': '100', 'tax_rate': '0.13',
            }],
            'payments': [{
                'method': 'cash', 'amount': '226.00', 'tendered': '250.00',
            }],
        }, format='json')
        self.assertEqual(response.status_code, 201, response.content)
        order_id = response.data['id']
        self.assertEqual(response.data['total_amount'], '226.00')
        self.assertEqual(response.data['change_amount'], '24.00')

        response = self.api.get(f'/api/sales/pos/orders/?shift_id={shift_id}')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['id'], order_id)

        response = self.api.get(f'/api/sales/pos/orders/{order_id}/receipt/')
        self.assertEqual(response.status_code, 200)
        self.assertIn('text/plain', response['Content-Type'])
        self.assertIn('合计：226.00', response.content.decode('utf-8'))

        response = self.api.get(f'/api/sales/pos/shifts/{shift_id}/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['summary']['expected_cash'], '326.00')

        response = self.api.post(f'/api/sales/pos/shifts/{shift_id}/close/', {
            'counted_cash': '326.00',
        }, format='json')
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.data['shift']['cash_difference'], '0.00')

        response = self.api.get(f'/api/sales/pos/shifts/current/?terminal_id={self.terminal.id}')
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.data['shift'])

    def test_checkout_validation_returns_400(self):
        self.auth()
        response = self.api.post('/api/sales/pos/shifts/open/', {
            'terminal_id': self.terminal.id, 'opening_cash': '0',
        }, format='json')
        self.assertEqual(response.status_code, 201)

        response = self.api.post('/api/sales/pos/orders/checkout/', {
            'terminal_id': 999999,
            'lines': [{'sku_id': self.sku.id, 'quantity': '1', 'unit_price': '10'}],
            'payments': [{'method': 'cash', 'amount': '11.30'}],
        }, format='json')
        self.assertEqual(response.status_code, 400)

        response = self.api.post('/api/sales/pos/orders/checkout/', {
            'terminal_id': self.terminal.id,
            'lines': [{
                'sku_id': self.sku.id, 'quantity': '1',
                'unit_price': '10', 'tax_rate': '0.13',
            }],
            'payments': [{'method': 'cash', 'amount': '10.00'}],
        }, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('支付合计', response.data['error'])
