"""M3-5 POS 收银：开班 → 收银（出库/开票/收款）→ 班结现金抽屉。"""
from datetime import date
from decimal import Decimal
from unittest.mock import patch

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
from .models import (
    PosKey, PosKeyLayout, PosOrder, PosPayment, PosShift, PosTerminal,
)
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


# ---------------------------------------------------------------------------
# M4 补强：键位布局（PosKeyLayout / PosKey）
# ---------------------------------------------------------------------------

class PosKeyLayoutTest(PosBase):
    def make_layout(self, **kwargs):
        return pos_services.create_key_layout(
            name=kwargs.pop('name', '标准收银台'),
            columns=kwargs.pop('columns', 4),
            operator=self.admin,
            **kwargs,
        )

    def test_create_layout_assigns_seq_and_default_names(self):
        layout = self.make_layout(keys=[
            {'action': PosKey.Action.PRODUCT, 'sku': self.sku, 'span': 2},
            {'action': PosKey.Action.PAYMENT, 'payment_method': PosPayment.Method.CASH},
            {'action': PosKey.Action.DISCOUNT, 'value': '90'},
            {'action': PosKey.Action.FINISH},
        ])
        self.assertTrue(layout.code)
        keys = list(layout.keys.order_by('seq'))
        self.assertEqual([k.seq for k in keys], [1, 2, 3, 4])
        self.assertEqual(keys[0].name, self.product.title)
        self.assertEqual(keys[1].name, '现金')
        self.assertEqual(keys[2].name, '折扣')
        self.assertEqual(keys[3].name, '结账')
        self.assertEqual(keys[0].span, 2)

    def test_default_layout_fallback_and_terminal_binding(self):
        layout = self.make_layout()
        payload = pos_services.terminal_key_layout(self.terminal)
        self.assertIsNone(payload['layout'])
        self.assertEqual(payload['keys'], [])

        pos_services.update_key_layout(layout, is_default=True)
        payload = pos_services.terminal_key_layout(self.terminal)
        self.assertEqual(payload['layout']['id'], layout.id)
        self.assertTrue(payload['fallback'])

        self.terminal.key_layout = layout
        self.terminal.save(update_fields=['key_layout'])
        payload = pos_services.terminal_key_layout(self.terminal)
        self.assertFalse(payload['fallback'])
        self.assertEqual(payload['columns'], layout.columns)

    def test_default_layout_is_exclusive(self):
        first = self.make_layout(name='第一套', is_default=True)
        second = self.make_layout(name='第二套', is_default=True)
        first.refresh_from_db()
        self.assertFalse(first.is_default)
        self.assertTrue(second.is_default)

    def test_update_layout_replaces_keys(self):
        layout = self.make_layout(keys=[
            {'action': PosKey.Action.PAYMENT, 'payment_method': PosPayment.Method.CASH},
            {'action': PosKey.Action.FINISH},
        ])
        pos_services.update_key_layout(layout, name='改名布局', columns=6, keys=[
            {'action': PosKey.Action.PRODUCT, 'sku': self.sku},
        ])
        layout.refresh_from_db()
        self.assertEqual(layout.name, '改名布局')
        self.assertEqual(layout.columns, 6)
        self.assertEqual(
            list(layout.keys.values_list('action', flat=True)),
            [PosKey.Action.PRODUCT],
        )

    def test_inactive_key_not_exposed_to_terminal(self):
        layout = self.make_layout(is_default=True, keys=[
            {'action': PosKey.Action.PAYMENT, 'payment_method': PosPayment.Method.CASH},
            {'action': PosKey.Action.FINISH, 'is_active': False},
        ])
        payload = pos_services.terminal_key_layout(self.terminal)
        self.assertEqual(len(payload['keys']), 1)
        self.assertEqual(layout.keys.count(), 2)

    def test_key_validation(self):
        with self.assertRaisesMessage(ValueError, '商品键必须选择 SKU'):
            self.make_layout(keys=[{'action': PosKey.Action.PRODUCT}])
        with self.assertRaisesMessage(ValueError, '折扣键百分比'):
            self.make_layout(keys=[{'action': PosKey.Action.DISCOUNT, 'value': '120'}])
        with self.assertRaisesMessage(ValueError, '切换布局键必须指定目标布局'):
            self.make_layout(keys=[{'action': PosKey.Action.NAVIGATE}])
        with self.assertRaisesMessage(ValueError, '占列数'):
            self.make_layout(keys=[{'action': PosKey.Action.FINISH, 'span': 9}])
        with self.assertRaisesMessage(ValueError, '布局名称不能为空'):
            pos_services.create_key_layout(name='  ')

    def test_delete_layout_guards(self):
        layout = self.make_layout()
        self.terminal.key_layout = layout
        self.terminal.save(update_fields=['key_layout'])
        with self.assertRaisesMessage(ValueError, '收银终端'):
            pos_services.delete_key_layout(layout)

        self.terminal.key_layout = None
        self.terminal.save(update_fields=['key_layout'])
        target = self.make_layout(name='第二屏')
        self.make_layout(name='入口屏', keys=[
            {'action': PosKey.Action.NAVIGATE, 'target_layout': target},
        ])
        with self.assertRaisesMessage(ValueError, '切换键引用'):
            pos_services.delete_key_layout(target)

        pos_services.delete_key_layout(layout)
        self.assertFalse(PosKeyLayout.objects.filter(pk=layout.pk).exists())

    def test_api_layout_crud_and_terminal_keys(self):
        api = APIClient()
        api.credentials(HTTP_AUTHORIZATION=f'Token {self.admin_token.key}')
        response = api.post('/api/sales/pos/key-layouts/create/', {
            'name': 'API 布局', 'columns': 4, 'is_default': True,
            'keys': [
                {'action': 'product', 'sku_id': self.sku.id},
                {'action': 'payment', 'payment_method': 'cash'},
            ],
        }, format='json')
        self.assertEqual(response.status_code, 201, response.content)
        layout_id = response.data['id']
        self.assertEqual(len(response.data['keys']), 2)
        self.assertTrue(response.data['is_default'])

        response = api.get('/api/sales/pos/key-layouts/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 1)

        response = api.put(f'/api/sales/pos/key-layouts/{layout_id}/update/', {
            'name': 'API 布局改名', 'columns': 5,
            'keys': [{'action': 'finish'}],
        }, format='json')
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.data['name'], 'API 布局改名')
        self.assertEqual(len(response.data['keys']), 1)

        response = api.get(f'/api/sales/pos/terminals/{self.terminal.id}/keys/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['layout']['id'], layout_id)
        self.assertTrue(response.data['fallback'])
        self.assertEqual(len(response.data['keys']), 1)

        response = api.put(f'/api/sales/pos/terminals/{self.terminal.id}/update/', {
            'name': self.terminal.name, 'warehouse_id': self.warehouse.id,
            'key_layout_id': layout_id,
        }, format='json')
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.data['key_layout'], layout_id)
        self.assertEqual(response.data['key_layout_name'], 'API 布局改名')

        response = api.put(f'/api/sales/pos/terminals/{self.terminal.id}/update/', {
            'name': self.terminal.name, 'warehouse_id': self.warehouse.id,
            'key_layout_id': None,
        }, format='json')
        self.assertEqual(response.status_code, 200, response.content)
        self.assertIsNone(response.data['key_layout'])

        response = api.delete(f'/api/sales/pos/key-layouts/{layout_id}/delete/')
        self.assertEqual(response.status_code, 204)

    def test_api_layout_permission_and_validation(self):
        api = APIClient()
        api.credentials(HTTP_AUTHORIZATION=f'Token {self.plain_token.key}')
        response = api.post('/api/sales/pos/key-layouts/create/', {'name': 'x'}, format='json')
        self.assertEqual(response.status_code, 403)

        api.credentials(HTTP_AUTHORIZATION=f'Token {self.admin_token.key}')
        response = api.post('/api/sales/pos/key-layouts/create/', {
            'name': '坏布局', 'keys': [{'action': 'product'}],
        }, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('SKU', response.data['error'])


# ---------------------------------------------------------------------------
# M4 补强：POS 在线收款（待确认 → 查单落账 / 撤销）
# ---------------------------------------------------------------------------

class PosOnlinePaymentTest(PosBase):
    def setUp(self):
        self.tenant = object()
        self.shift = self.open_shift(opening_cash=Decimal('100'))

    def online_payments(self, amount='226.00', method=PosPayment.Method.WECHAT,
                        gateway='wechat_pay'):
        return [{
            'method': method, 'amount': Decimal(amount), 'gateway': gateway,
        }]

    def make_pending(self, begin_result=None):
        with patch('sales.pos_services.pos_gateway.begin_payment') as begin:
            begin.return_value = begin_result or {
                'pay_params': {'h5_url': 'https://pay.example/x'},
                'transaction_id': 'TXN-001', 'debug': True,
            }
            order = self.checkout(
                payments=self.online_payments(), tenant=self.tenant,
                notify_base='https://mall.example', client_ip='10.0.0.8',
            )
        return order

    def test_checkout_creates_pending_row_without_finance_payment(self):
        order = self.make_pending()
        row = order.payments.get()
        self.assertEqual(row.status, PosPayment.Status.PENDING)
        self.assertEqual(row.gateway, 'wechat_pay')
        self.assertEqual(row.out_trade_no, f'{order.code}-01')
        self.assertEqual(row.transaction_id, 'TXN-001')
        self.assertEqual(row.pay_params['h5_url'], 'https://pay.example/x')
        self.assertIsNone(row.finance_payment_id)
        self.assertEqual(order.paid_amount, Decimal('0.00'))
        self.assertEqual(order.change_amount, Decimal('0.00'))
        # 出库/开票已发生，应收保持未收
        self.assertIsNotNone(order.inout_id)
        receivable = Receivable.objects.get(sales_invoice=order.invoice)
        self.assertEqual(receivable.received_amount, Decimal('0.00'))
        self.assertEqual(receivable.status, Receivable.Status.UNPAID)
        self.assertFalse(Payment.objects.filter(partner=self.customer).exists())

        summary = pos_services.shift_summary(order.shift)
        self.assertEqual(summary['pending_count'], 1)
        self.assertEqual(summary['pending_total'], Decimal('226.00'))
        self.assertEqual(summary['non_cash_total'], Decimal('0.00'))
        self.assertEqual(summary['expected_cash'], Decimal('100.00'))
        text = pos_services.receipt_text(order)
        self.assertIn('（待确认）', text)
        self.assertIn('在线待确认：226.00', text)

    def test_checkout_passes_notify_url_and_client_ip(self):
        with patch('sales.pos_services.pos_gateway.begin_payment') as begin:
            begin.return_value = {'pay_params': {}, 'transaction_id': '', 'debug': True}
            self.checkout(
                payments=self.online_payments(), tenant=self.tenant,
                notify_base='https://mall.example/', client_ip='10.0.0.8',
            )
        kwargs = begin.call_args.kwargs
        self.assertEqual(
            kwargs['notify_url'],
            'https://mall.example/api/service-plugins/callback/wechat_pay/',
        )
        self.assertEqual(kwargs['client_ip'], '10.0.0.8')
        self.assertIs(kwargs['tenant'], self.tenant)

    def test_online_payment_validation(self):
        with self.assertRaisesMessage(ValueError, '不支持在线收款通道'):
            self.checkout(
                payments=self.online_payments(method=PosPayment.Method.CASH),
                tenant=self.tenant,
            )
        with self.assertRaisesMessage(ValueError, '应对应通道 wechat_pay'):
            self.checkout(
                payments=self.online_payments(gateway='yspay'), tenant=self.tenant,
            )
        with self.assertRaisesMessage(ValueError, '需要租户上下文'):
            self.checkout(payments=self.online_payments())
        with self.assertRaisesMessage(ValueError, '在线收款不能找零'):
            self.checkout(
                payments=[{
                    'method': PosPayment.Method.WECHAT, 'amount': Decimal('226'),
                    'tendered': Decimal('300'), 'gateway': 'wechat_pay',
                }],
                tenant=self.tenant,
            )

    def test_close_shift_blocked_by_pending_online_payment(self):
        self.make_pending()
        with self.assertRaisesMessage(ValueError, '未确认'):
            pos_services.close_shift(
                self.shift, counted_cash=Decimal('100'), operator=self.admin,
            )

    @patch('sales.pos_services.pos_gateway.query_payment')
    def test_settle_paid_posts_finance_payment_once(self, query):
        order = self.make_pending()
        row = order.payments.get()
        query.return_value = {
            'paid': True, 'trade_state': 'SUCCESS',
            'transaction_id': 'WX-SUCCESS', 'debug': True,
        }
        row, result = pos_services.settle_online_payment(
            row, tenant=self.tenant, operator=self.admin,
        )
        self.assertTrue(result['paid'])
        self.assertFalse(result['already'])
        row.refresh_from_db()
        order.refresh_from_db()
        self.assertEqual(row.status, PosPayment.Status.PAID)
        self.assertIsNotNone(row.finance_payment_id)
        self.assertEqual(row.transaction_id, 'WX-SUCCESS')
        self.assertIsNotNone(row.settled_at)
        self.assertEqual(row.finance_payment.amount, Decimal('226.00'))
        self.assertEqual(order.paid_amount, Decimal('226.00'))
        receivable = Receivable.objects.get(sales_invoice=order.invoice)
        self.assertEqual(receivable.received_amount, Decimal('226.00'))
        self.assertEqual(receivable.status, Receivable.Status.PAID)

        row, again = pos_services.settle_online_payment(
            row, tenant=self.tenant, operator=self.admin,
        )
        self.assertTrue(again['already'])
        self.assertEqual(
            Receivable.objects.get(sales_invoice=order.invoice).received_amount,
            Decimal('226.00'),
        )
        summary = pos_services.shift_summary(order.shift)
        self.assertEqual(summary['pending_count'], 0)
        self.assertEqual(summary['non_cash_total'], Decimal('226.00'))
        pos_services.close_shift(
            order.shift, counted_cash=Decimal('100'), operator=self.admin,
        )

    @patch('sales.pos_services.pos_gateway.query_payment')
    def test_settle_unpaid_keeps_pending(self, query):
        order = self.make_pending()
        row = order.payments.get()
        query.return_value = {
            'paid': False, 'trade_state': 'NOTPAY',
            'transaction_id': '', 'debug': True,
        }
        row, result = pos_services.settle_online_payment(
            row, tenant=self.tenant, operator=self.admin,
        )
        self.assertFalse(result['paid'])
        self.assertEqual(result['trade_state'], 'NOTPAY')
        row.refresh_from_db()
        self.assertEqual(row.status, PosPayment.Status.PENDING)
        self.assertIsNone(row.finance_payment_id)
        order.refresh_from_db()
        self.assertEqual(order.paid_amount, Decimal('0.00'))

    @patch('sales.pos_services.pos_gateway.query_payment')
    def test_settle_amount_mismatch_rejects(self, query):
        order = self.make_pending()
        row = order.payments.get()
        query.side_effect = ValueError('通道金额与收款金额不一致')
        with self.assertRaisesMessage(ValueError, '不一致'):
            pos_services.settle_online_payment(
                row, tenant=self.tenant, operator=self.admin,
            )
        row.refresh_from_db()
        self.assertEqual(row.status, PosPayment.Status.PENDING)
        self.assertIsNone(row.finance_payment_id)

    def test_cancel_pending_payment_allows_close(self):
        order = self.make_pending()
        row = order.payments.get()
        row = pos_services.cancel_online_payment(
            row, operator=self.admin, reason='顾客取消',
        )
        self.assertEqual(row.status, PosPayment.Status.CANCELLED)
        self.assertIn('撤销：顾客取消', row.reference)
        self.assertIsNone(row.finance_payment_id)
        # 重复撤销幂等返回，不再改状态
        again = pos_services.cancel_online_payment(row)
        self.assertEqual(again.status, PosPayment.Status.CANCELLED)
        self.assertEqual(again.reference, row.reference)
        with self.assertRaisesMessage(ValueError, '不能查单'):
            pos_services.settle_online_payment(row, tenant=self.tenant)
        # 撤销后班次可结（应收仍在，由客户欠款承担）
        pos_services.close_shift(
            order.shift, counted_cash=Decimal('100'), operator=self.admin,
        )


class PosOnlineApiTest(PosBase):
    def setUp(self):
        self.api = APIClient()
        self.api.credentials(HTTP_AUTHORIZATION=f'Token {self.admin_token.key}')
        pos_services.open_shift(
            terminal=self.terminal, operator=self.admin, opening_cash=Decimal('100'),
        )

    def make_pending(self):
        with patch('sales.pos_services.pos_gateway.begin_payment') as begin:
            begin.return_value = {'pay_params': {}, 'transaction_id': '', 'debug': True}
            return self.checkout(
                payments=[{
                    'method': PosPayment.Method.WECHAT, 'amount': Decimal('226'),
                    'gateway': 'wechat_pay',
                }],
                tenant=object(),
            )

    def test_gateway_catalog_marks_tenant_unbound(self):
        response = self.api.get('/api/sales/pos/gateways/')
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data['tenant_bound'])
        methods = {row['method'] for row in response.data['gateways']}
        self.assertEqual(methods, {'cash', 'card', 'wechat', 'alipay', 'other'})
        wechat = next(row for row in response.data['gateways'] if row['method'] == 'wechat')
        self.assertEqual(wechat['gateway'], 'wechat_pay')
        self.assertFalse(wechat['enabled'])

    @patch('sales.pos_services.pos_gateway.query_payment')
    def test_payment_query_endpoint_settles(self, query):
        order = self.make_pending()
        row = order.payments.get()
        query.return_value = {
            'paid': True, 'trade_state': 'SUCCESS',
            'transaction_id': 'TX-API', 'debug': True,
        }
        response = self.api.post(f'/api/sales/pos/payments/{row.id}/query/')
        self.assertEqual(response.status_code, 200, response.content)
        self.assertTrue(response.data['result']['paid'])
        self.assertEqual(response.data['payment']['status'], 'paid')
        self.assertEqual(response.data['order']['paid_amount'], '226.00')

    def test_payment_cancel_endpoint(self):
        order = self.make_pending()
        row = order.payments.get()
        response = self.api.post(f'/api/sales/pos/payments/{row.id}/cancel/', {
            'reason': '顾客改用现金',
        }, format='json')
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.data['payment']['status'], 'cancelled')
        self.assertIn('顾客改用现金', response.data['payment']['reference'])

    @patch('sales.pos_services.pos_gateway.query_payment')
    def test_order_sync_endpoint(self, query):
        order = self.make_pending()
        query.return_value = {
            'paid': True, 'trade_state': 'SUCCESS',
            'transaction_id': 'TX-SYNC', 'debug': True,
        }
        response = self.api.post(f'/api/sales/pos/orders/{order.id}/sync/')
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.data['sync']['pending_count'], 0)
        self.assertEqual(response.data['sync']['paid_amount'], '226.00')
        self.assertEqual(len(response.data['sync']['results']), 1)
        self.assertTrue(response.data['sync']['results'][0]['paid'])
