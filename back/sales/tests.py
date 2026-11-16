"""M3-4 通用 B2B 销售链：报价 → 销售订单 → 出库 → 销售发票 → 应收 → 收款核销。"""
from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db.models import Sum
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from accounting.models import Account, AcctSchema, Fact, Invoice, InvoiceLine
from common_doc.doc_status import DocStatus, Posted
from common_doc.models import Currency
from finance.models import Payment, PaymentTerm, Receivable
from finance.services import create_payment
from partners.models import BusinessPartner
from pricing.models import PriceList, PriceListVersion, ProductPrice
from products.models import Product
from products.services import ensure_default_sku
from warehouse.models import InOut, Warehouse, WarehouseGoods
from warehouse.services import record_movement

from . import services
from .models import Quotation, SalesOrder, SalesOrderItem

User = get_user_model()

DOC_DATE = date(2035, 9, 10)


def _sum(fact, account, field):
    return fact.lines.filter(account=account).aggregate(total=Sum(field))['total'] or Decimal('0')


class SalesBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.schema = AcctSchema.objects.get(name='主账套')
        cls.cny = Currency.objects.get(code='CNY')
        cls.receivable_account = Account.objects.get(code='1122')
        cls.revenue_account = Account.objects.get(code='6001')
        cls.tax_output = Account.objects.get(code='22210102')
        cls.inventory = Account.objects.get(code='1405')
        cls.cogs = Account.objects.get(code='6301')
        cls.admin = User.objects.create_superuser('sales_admin', 'sales@test.com', 'pwd12345')
        cls.admin_token = Token.objects.create(user=cls.admin)
        cls.plain = User.objects.create_user('sales_plain', 'salesplain@test.com', 'pwd12345')
        cls.plain_token = Token.objects.create(user=cls.plain)
        cls.customer = BusinessPartner.objects.create(
            name='B2B 客户', type=BusinessPartner.Type.CUSTOMER, credit_days=30,
        )
        cls.supplier = BusinessPartner.objects.create(
            name='B2B 供应商', type=BusinessPartner.Type.SUPPLIER,
        )
        cls.warehouse = Warehouse.objects.create(name='销售仓', code='S-WH')
        cls.product = Product.objects.create(
            title='B2B 销售商品', slug='b2b-sales-product', content='', status='published',
        )
        cls.sku = ensure_default_sku(cls.product, price='100.00')
        record_movement(
            sku=cls.sku, warehouse=cls.warehouse, biz_type='purchase_in',
            quantity=100, unit_cost=Decimal('10'), operator=cls.admin,
            remark='销售测试备货',
        )

    def lines(self, **overrides):
        row = {
            'sku': self.sku,
            'quantity': Decimal('10'),
            'unit_price': Decimal('100'),
            'discount_percent': Decimal('10'),
            'tax_rate': Decimal('0.13'),
        }
        row.update(overrides)
        return [row]

    def make_order(self, **kwargs):
        order = services.create_order(
            partner=kwargs.pop('partner', self.customer),
            lines=kwargs.pop('lines', self.lines()),
            operator=kwargs.pop('operator', self.admin),
            warehouse=kwargs.pop('warehouse', self.warehouse),
            order_date=kwargs.pop('order_date', DOC_DATE),
            **kwargs,
        )
        return order

    def fact_for(self, doc):
        return Fact.objects.get(
            doc_type=doc.doc_type, doc_id=doc.pk,
            posting_type=Fact.PostingType.ACTUAL, kind=Fact.Kind.ORIGINAL,
        )


class QuotationTest(SalesBase):
    def test_create_quotation_with_discount_total(self):
        quotation = services.create_quotation(
            partner=self.customer, lines=self.lines(), operator=self.admin,
            doc_date=DOC_DATE,
        )
        self.assertTrue(quotation.code.startswith('QT'))
        self.assertEqual(quotation.total_amount, Decimal('900.00'))
        line = quotation.lines.get()
        self.assertEqual(line.quantity, Decimal('10.0000'))
        self.assertEqual(line.amount, Decimal('900.00'))

    def test_send_accept_convert_creates_order(self):
        quotation = services.create_quotation(
            partner=self.customer, lines=self.lines(), operator=self.admin, doc_date=DOC_DATE,
        )
        services.send_quotation(quotation, operator=self.admin)
        services.accept_quotation(quotation, operator=self.admin)
        order = services.convert_quotation_to_order(quotation, operator=self.admin)
        quotation.refresh_from_db()
        self.assertEqual(quotation.status, Quotation.Status.CONVERTED)
        self.assertEqual(quotation.converted_order_id, order.pk)
        self.assertEqual(order.source_type, SalesOrder.SourceType.QUOTATION)
        self.assertEqual(order.total_amount, Decimal('900.00'))
        self.assertEqual(order.items.get().unit_price, Decimal('100.000000'))
        self.assertEqual(order.items.get().discount_percent, Decimal('10.0000'))

    def test_convert_requires_accepted(self):
        quotation = services.create_quotation(
            partner=self.customer, lines=self.lines(), operator=self.admin, doc_date=DOC_DATE,
        )
        with self.assertRaisesMessage(ValueError, '不能转销售订单'):
            services.convert_quotation_to_order(quotation, operator=self.admin)

    def test_invalid_customer_rejected(self):
        with self.assertRaisesMessage(ValueError, '不是客户'):
            services.create_quotation(
                partner=self.supplier, lines=self.lines(), operator=self.admin,
            )

    def test_pricing_resolves_from_sales_price_list(self):
        price_list = PriceList.objects.create(
            code='SL-TEST', name='测试销售价目表', list_type=PriceList.ListType.SALES,
            currency=self.cny, is_active=True,
        )
        version = PriceListVersion.objects.create(
            price_list=price_list, version_no=1, valid_from=date(2035, 1, 1),
        )
        ProductPrice.objects.create(
            version=version, sku=self.sku, price=Decimal('88'), min_qty=Decimal('0'),
        )
        quotation = services.create_quotation(
            partner=self.customer, operator=self.admin, doc_date=DOC_DATE,
            price_list=price_list,
            lines=[{'sku': self.sku, 'quantity': Decimal('2'), 'tax_rate': Decimal('0')}],
        )
        self.assertEqual(quotation.total_amount, Decimal('176.00'))
        self.assertEqual(quotation.lines.get().unit_price, Decimal('88.000000'))

    def test_only_draft_editable_and_deletable(self):
        quotation = services.create_quotation(
            partner=self.customer, lines=self.lines(), operator=self.admin, doc_date=DOC_DATE,
        )
        services.send_quotation(quotation, operator=self.admin)
        with self.assertRaisesMessage(ValueError, '仅草稿'):
            services.update_quotation(quotation, note='改备注')
        with self.assertRaisesMessage(ValueError, '仅草稿'):
            services.delete_quotation(quotation)


class SalesOrderChainTest(SalesBase):
    def _confirmed(self):
        order = self.make_order()
        services.confirm_order(order, operator=self.admin)
        return order

    def test_deliver_partial_and_full_updates_stock(self):
        order = self._confirmed()
        item = order.items.get()
        services.deliver_order(
            order, [{'item_id': item.id, 'quantity': Decimal('4')}], operator=self.admin,
        )
        order.refresh_from_db()
        item.refresh_from_db()
        self.assertEqual(order.status, SalesOrder.Status.PARTIAL_DELIVERED)
        self.assertEqual(item.delivered_quantity, Decimal('4.0000'))
        self.assertTrue(
            InOut.objects.filter(
                io_type=InOut.Type.SALES_ISSUE, source_doc=order.code,
                doc_status=DocStatus.COMPLETED,
            ).exists()
        )
        stock = WarehouseGoods.objects.get(warehouse=self.warehouse, sku=self.sku)
        self.assertEqual(stock.quantity, 96)

        services.deliver_order(
            order, [{'item_id': item.id, 'quantity': Decimal('6')}], operator=self.admin,
        )
        order.refresh_from_db()
        item.refresh_from_db()
        self.assertEqual(order.status, SalesOrder.Status.DELIVERED)
        self.assertEqual(item.delivered_quantity, Decimal('10.0000'))
        stock.refresh_from_db()
        self.assertEqual(stock.quantity, 90)

    def test_delivery_posts_cogs(self):
        order = self._confirmed()
        item = order.items.get()
        services.deliver_order(
            order, [{'item_id': item.id, 'quantity': Decimal('2')}], operator=self.admin,
        )
        inout = InOut.objects.get(source_doc=order.code)
        fact = self.fact_for(inout)
        self.assertEqual(_sum(fact, self.cogs, 'amount_acct_dr'), Decimal('20.00'))
        self.assertEqual(_sum(fact, self.inventory, 'amount_acct_cr'), Decimal('20.00'))

    def test_invoice_after_delivery_posts_ar_and_revenue(self):
        order = self._confirmed()
        item = order.items.get()
        services.deliver_order(
            order, [{'item_id': item.id, 'quantity': Decimal('10')}], operator=self.admin,
        )
        invoice = services.create_sales_invoice(
            order, operator=self.admin, doc_date=DOC_DATE,
        )
        order.refresh_from_db()
        self.assertEqual(order.status, SalesOrder.Status.INVOICED)
        self.assertEqual(invoice.direction, Invoice.Direction.SALES)
        self.assertEqual(invoice.doc_status, DocStatus.COMPLETED)
        self.assertEqual(invoice.posted, Posted.POSTED, invoice.posting_note)
        self.assertEqual(invoice.total_amount, Decimal('1017.00'))

        fact = self.fact_for(invoice)
        self.assertEqual(_sum(fact, self.revenue_account, 'amount_acct_cr'), Decimal('900.00'))
        self.assertEqual(_sum(fact, self.tax_output, 'amount_acct_cr'), Decimal('117.00'))
        self.assertEqual(_sum(fact, self.receivable_account, 'amount_acct_dr'), Decimal('1017.00'))

        receivable = Receivable.objects.get(sales_invoice=invoice)
        self.assertEqual(receivable.amount, Decimal('1017.00'))
        self.assertEqual(receivable.due_date, DOC_DATE + timedelta(days=30))

    def test_partial_invoice_then_full(self):
        order = self._confirmed()
        item = order.items.get()
        services.deliver_order(
            order, [{'item_id': item.id, 'quantity': Decimal('10')}], operator=self.admin,
        )
        first = services.create_sales_invoice(
            order, items=[{'item_id': item.id, 'quantity': Decimal('4')}],
            operator=self.admin, doc_date=DOC_DATE,
        )
        order.refresh_from_db()
        self.assertEqual(order.status, SalesOrder.Status.DELIVERED)
        self.assertEqual(first.total_amount, Decimal('406.80'))

        second = services.create_sales_invoice(order, operator=self.admin, doc_date=DOC_DATE)
        order.refresh_from_db()
        self.assertEqual(order.status, SalesOrder.Status.INVOICED)
        self.assertEqual(second.total_amount, Decimal('610.20'))
        self.assertEqual(
            Receivable.objects.filter(sales_invoice__sales_order=order).count(), 2,
        )

    def test_cannot_deliver_beyond_ordered(self):
        order = self._confirmed()
        item = order.items.get()
        with self.assertRaisesMessage(ValueError, '超出未出库数'):
            services.deliver_order(
                order, [{'item_id': item.id, 'quantity': Decimal('11')}], operator=self.admin,
            )

    def test_non_integral_delivery_rejected(self):
        order = self._confirmed()
        item = order.items.get()
        with self.assertRaisesMessage(ValueError, '必须为整数'):
            services.deliver_order(
                order, [{'item_id': item.id, 'quantity': Decimal('2.5')}], operator=self.admin,
            )

    def test_cannot_invoice_before_delivery(self):
        order = self._confirmed()
        with self.assertRaisesMessage(ValueError, '不能开票'):
            services.create_sales_invoice(order, operator=self.admin)

    def test_cannot_invoice_beyond_delivered(self):
        order = self._confirmed()
        item = order.items.get()
        services.deliver_order(
            order, [{'item_id': item.id, 'quantity': Decimal('4')}], operator=self.admin,
        )
        with self.assertRaisesMessage(ValueError, '超出已出库未开票数'):
            services.create_sales_invoice(
                order, items=[{'item_id': item.id, 'quantity': Decimal('5')}],
                operator=self.admin,
            )

    def test_payment_allocation_settles_receivable(self):
        order = self._confirmed()
        item = order.items.get()
        services.deliver_order(
            order, [{'item_id': item.id, 'quantity': Decimal('10')}], operator=self.admin,
        )
        invoice = services.create_sales_invoice(order, operator=self.admin, doc_date=DOC_DATE)
        receivable = Receivable.objects.get(sales_invoice=invoice)
        payment = create_payment(
            direction=Payment.Direction.RECEIVE,
            partner=self.customer,
            amount=receivable.amount,
            doc_date=DOC_DATE,
            operator=self.admin,
            allocations=[{'receivable': receivable, 'amount': receivable.amount}],
        )
        receivable.refresh_from_db()
        self.assertEqual(payment.doc_status, DocStatus.COMPLETED)
        self.assertEqual(receivable.received_amount, Decimal('1017.00'))
        self.assertEqual(receivable.status, Receivable.Status.PAID)
        self.assertEqual(receivable.open_amount, Decimal('0'))

    def test_close_and_cancel_rules(self):
        order = self._confirmed()
        item = order.items.get()
        services.deliver_order(
            order, [{'item_id': item.id, 'quantity': Decimal('10')}], operator=self.admin,
        )
        services.create_sales_invoice(order, operator=self.admin, doc_date=DOC_DATE)
        services.close_order(order, operator=self.admin)
        order.refresh_from_db()
        self.assertEqual(order.status, SalesOrder.Status.CLOSED)

        draft = self.make_order()
        services.cancel_order(draft, operator=self.admin)
        draft.refresh_from_db()
        self.assertEqual(draft.status, SalesOrder.Status.CANCELLED)
        self.assertEqual(draft.doc_status, DocStatus.VOIDED)

    def test_delete_only_draft(self):
        order = self._confirmed()
        with self.assertRaisesMessage(ValueError, '仅草稿'):
            services.delete_order(order)
        draft = self.make_order()
        services.delete_order(draft)
        self.assertFalse(SalesOrder.objects.filter(pk=draft.pk).exists())


class SalesApiTest(SalesBase):
    def setUp(self):
        self.client = APIClient()

    def auth(self, token=None):
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {(token or self.admin_token).key}')

    def test_requires_auth_and_permission(self):
        response = self.client.get('/api/sales/orders/')
        self.assertEqual(response.status_code, 401)
        self.auth(self.plain_token)
        response = self.client.get('/api/sales/orders/')
        self.assertEqual(response.status_code, 403)

    def test_quotation_chain_api(self):
        self.auth()
        response = self.client.post('/api/sales/quotations/create/', {
            'partner_id': self.customer.id,
            'doc_date': DOC_DATE.isoformat(),
            'lines': [{
                'sku_id': self.sku.id, 'quantity': '10', 'unit_price': '100',
                'discount_percent': '10', 'tax_rate': '0.13',
            }],
        }, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        quotation_id = response.data['id']

        self.assertEqual(
            self.client.put(f'/api/sales/quotations/{quotation_id}/send/').status_code, 200,
        )
        self.assertEqual(
            self.client.put(f'/api/sales/quotations/{quotation_id}/accept/').status_code, 200,
        )
        response = self.client.post(
            f'/api/sales/quotations/{quotation_id}/convert/',
            {'order_date': DOC_DATE.isoformat()}, format='json',
        )
        self.assertEqual(response.status_code, 201, response.data)
        order_id = response.data['id']
        self.assertEqual(response.data['source_type'], SalesOrder.SourceType.QUOTATION)
        self.assertEqual(response.data['quotation_code'].startswith('QT'), True)

        response = self.client.get(f'/api/sales/orders/{order_id}/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['items'][0]['undelivered_quantity'], '10.0000')

    def test_order_deliver_invoice_api(self):
        order = self.make_order()
        services.confirm_order(order, operator=self.admin)
        item = order.items.get()
        self.auth()

        response = self.client.post(f'/api/sales/orders/{order.pk}/deliver/', {
            'items': [{'item_id': item.id, 'quantity': '10'}],
            'doc_date': DOC_DATE.isoformat(),
        }, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['status'], SalesOrder.Status.DELIVERED)

        response = self.client.post(f'/api/sales/orders/{order.pk}/invoice/', {
            'doc_date': DOC_DATE.isoformat(),
        }, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data['invoice']['total_amount'], '1017.00')
        self.assertEqual(response.data['order']['status'], SalesOrder.Status.INVOICED)
        self.assertEqual(
            response.data['invoice']['doc_status'], DocStatus.COMPLETED,
        )

    def test_invalid_payload_rejected(self):
        self.auth()
        response = self.client.post('/api/sales/orders/create/', {
            'partner_id': self.supplier.id,
            'lines': [{'sku_id': self.sku.id, 'quantity': '1', 'unit_price': '10'}],
        }, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('不是客户', response.data['error'])

    def test_list_filters(self):
        order = self.make_order()
        self.auth()
        response = self.client.get('/api/sales/orders/?status=draft')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['id'], order.pk)
        response = self.client.get('/api/sales/orders/?q=不存在')
        self.assertEqual(response.data['count'], 0)
