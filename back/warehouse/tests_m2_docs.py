"""M2-2~M2-6 库存单据/成本/追溯/补货/过账测试。"""
from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from accounting.engine import post_external_fact
from accounting.models import Fact, FactLine, SchemaDefaultAccount
from common_doc.doc_status import DocStatus, Posted
from common_doc.engine import apply_action
from finance.models import AccountingProfile
from products.models import Product
from products.services import ensure_default_sku
from warehouse import services_docs
from warehouse.costing import current_unit_cost
from warehouse.models import (
    Cost, CostQueue, InOut, InOutLine, Inventory, Lot, Movement, Replenish,
    ReplenishSuggestion, StockMovement, Warehouse, WarehouseAcct, WarehouseGoods,
)
from warehouse.services import available_stock, record_movement

User = get_user_model()


def make_warehouse(code, **kwargs):
    return Warehouse.objects.create(
        name=f'仓库 {code}', code=code, contact='A', phone='1',
        province='广东', city='深圳', district='南山', address='A', **kwargs,
    )


def make_sku(title='库存商品', slug='m2-doc-product', **kwargs):
    product = Product.objects.create(title=title, slug=slug, **kwargs)
    return ensure_default_sku(product, price='30.00')


class DocTestBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.warehouse = make_warehouse('WH-DOC')
        cls.sku = make_sku()
        cls.user = User.objects.create_superuser(
            username='m2admin', email='m2@example.com', password='x',
        )

    def receipt(self, quantity=10, unit_cost='10.00', lot=None):
        doc = services_docs.create_inout(
            io_type=InOut.Type.PURCHASE_RECEIPT, doc_date=date.today(),
            warehouse=self.warehouse,
            lines=[{'sku': self.sku, 'quantity': quantity,
                    'unit_cost': Decimal(unit_cost), 'lot_id': lot.id if lot else None}],
            operator=self.user, source_doc='PO-T-1',
        )
        doc = apply_action(doc, 'complete', operator=self.user)
        return doc


class InOutDocTest(DocTestBase):
    def test_purchase_receipt_writes_stock_cost_and_fact(self):
        doc = self.receipt(10)
        self.assertEqual(doc.doc_status, DocStatus.COMPLETED)
        self.assertEqual(doc.posted, Posted.POSTED)
        self.assertEqual(available_stock(self.sku), 10)
        mv = StockMovement.objects.get(biz_ref='PO-T-1')
        self.assertEqual(mv.biz_type, 'purchase_in')
        self.assertEqual(mv.unit_cost, Decimal('10.00'))
        cost = Cost.objects.get(warehouse=self.warehouse, sku=self.sku, lot=None)
        self.assertEqual(cost.quantity, 10)
        self.assertEqual(cost.total_value, Decimal('100.00'))
        fact = Fact.objects.get(doc_type='inout', doc_id=doc.pk)
        inventory = fact.lines.get(account__code='1405')
        self.assertEqual(inventory.amount_acct_dr, Decimal('100.00'))

    def test_sales_issue_moves_stock_and_cogs(self):
        self.receipt(10)
        doc = services_docs.create_inout(
            io_type=InOut.Type.SALES_ISSUE, doc_date=date.today(),
            warehouse=self.warehouse,
            lines=[{'sku': self.sku, 'quantity': 4}], operator=self.user,
        )
        doc = apply_action(doc, 'complete', operator=self.user)
        self.assertEqual(available_stock(self.sku), 6)
        mv = StockMovement.objects.get(biz_type='sale_out', biz_ref=doc.doc_no)
        self.assertEqual(mv.quantity, -4)
        self.assertEqual(mv.unit_cost, Decimal('10.00'))
        fact = Fact.objects.get(doc_type='inout', doc_id=doc.pk)
        self.assertEqual(fact.lines.get(account__code='6301').amount_acct_dr, Decimal('40.00'))

    def test_inout_partial_confirm_then_complete(self):
        doc = services_docs.create_inout(
            io_type=InOut.Type.PURCHASE_RECEIPT, doc_date=date.today(),
            warehouse=self.warehouse,
            lines=[{'sku': self.sku, 'quantity': 10, 'unit_cost': Decimal('5.00')}],
            operator=self.user,
        )
        line = doc.lines.get()
        confirm = services_docs.create_inout_confirm(
            inout=doc, doc_date=date.today(),
            lines=[{'inout_line_id': line.id, 'quantity': 4}], operator=self.user,
        )
        confirm = apply_action(confirm, 'complete', operator=self.user)
        self.assertEqual(available_stock(self.sku), 4)
        line.refresh_from_db()
        self.assertEqual(line.confirmed_quantity, 4)
        self.assertEqual(doc.doc_status, DocStatus.DRAFTED)
        doc = apply_action(doc, 'complete', operator=self.user)
        self.assertEqual(available_stock(self.sku), 10)
        self.assertEqual(doc.doc_status, DocStatus.COMPLETED)
        doc.refresh_from_db()
        self.assertEqual(doc.doc_status, DocStatus.COMPLETED)

    def test_reverse_restores_stock(self):
        doc = self.receipt(6)
        doc = apply_action(doc, 'reverse', operator=self.user)
        self.assertEqual(available_stock(self.sku), 0)
        doc.refresh_from_db()
        self.assertEqual(doc.doc_status, DocStatus.REVERSED)

    def test_zero_amount_posting_skips_with_note(self):
        doc = services_docs.create_inout(
            io_type=InOut.Type.OTHER_RECEIPT, doc_date=date.today(),
            warehouse=self.warehouse,
            lines=[{'sku': self.sku, 'quantity': 2, 'unit_cost': Decimal('0')}],
            operator=self.user,
        )
        doc = apply_action(doc, 'complete', operator=self.user)
        doc.refresh_from_db()
        self.assertEqual(doc.posted, Posted.POSTED)
        self.assertIn('金额为 0', doc.posting_note)


class InventoryDocTest(DocTestBase):
    def test_count_loss_and_gain(self):
        self.receipt(10)
        doc = services_docs.create_inventory(
            doc_date=date.today(), warehouse=self.warehouse,
            lines=[{'sku': self.sku, 'counted_quantity': 7}], operator=self.user,
        )
        doc = apply_action(doc, 'complete', operator=self.user)
        self.assertEqual(available_stock(self.sku), 7)
        loss = StockMovement.objects.get(biz_type='inventory_loss')
        self.assertEqual(loss.quantity, -3)
        fact = Fact.objects.get(doc_type='inventory', doc_id=doc.pk)
        self.assertTrue(fact.lines.filter(account__code='1901').exists())

    def test_reverse_inventory_restores(self):
        self.receipt(10)
        doc = services_docs.create_inventory(
            doc_date=date.today(), warehouse=self.warehouse,
            lines=[{'sku': self.sku, 'counted_quantity': 12}], operator=self.user,
        )
        doc = apply_action(doc, 'complete', operator=self.user)
        self.assertEqual(available_stock(self.sku), 12)
        apply_action(doc, 'reverse', operator=self.user)
        self.assertEqual(available_stock(self.sku), 10)


class MovementDocTest(DocTestBase):
    def test_transfer_between_warehouses(self):
        self.receipt(10)
        target = make_warehouse('WH-DOC-B')
        doc = services_docs.create_movement(
            doc_date=date.today(), from_warehouse=self.warehouse,
            to_warehouse=target,
            lines=[{'sku': self.sku, 'quantity': 3}], operator=self.user,
        )
        doc = apply_action(doc, 'complete', operator=self.user)
        self.assertEqual(available_stock(self.sku), 10)  # 总量不变
        self.assertEqual(WarehouseGoods.objects.get(
            warehouse=self.warehouse, sku=self.sku).quantity, 7)
        self.assertEqual(WarehouseGoods.objects.get(
            warehouse=target, sku=self.sku).quantity, 3)
        self.assertEqual(StockMovement.objects.filter(
            warehouse=target, biz_type='transfer_in').get().unit_cost, Decimal('10.00'))


class CostEngineTest(DocTestBase):
    def test_moving_average_receipts(self):
        self.receipt(10, '10.00')
        self.receipt(10, '20.00')
        self.assertEqual(current_unit_cost(self.warehouse, self.sku), Decimal('15.0000'))
        doc = services_docs.create_inout(
            io_type=InOut.Type.SALES_ISSUE, doc_date=date.today(),
            warehouse=self.warehouse, lines=[{'sku': self.sku, 'quantity': 4}],
            operator=self.user,
        )
        doc = apply_action(doc, 'complete', operator=self.user)
        self.assertEqual(current_unit_cost(self.warehouse, self.sku), Decimal('15.0000'))

    def test_fifo_layers(self):
        AccountingProfile.objects.create(costing_method=AccountingProfile.Costing.FIFO)
        self.receipt(10, '10.00')
        self.receipt(10, '20.00')
        doc = services_docs.create_inout(
            io_type=InOut.Type.SALES_ISSUE, doc_date=date.today(),
            warehouse=self.warehouse, lines=[{'sku': self.sku, 'quantity': 15}],
            operator=self.user,
        )
        doc = apply_action(doc, 'complete', operator=self.user)
        mv = StockMovement.objects.get(biz_type='sale_out', biz_ref=doc.doc_no)
        self.assertEqual(mv.unit_cost, Decimal('13.3333'))  # (100+100)/15，保留 4 位避免过账尾差
        cost = Cost.objects.get(warehouse=self.warehouse, sku=self.sku, lot=None)
        self.assertEqual(cost.quantity, 5)
        self.assertEqual(cost.total_value, Decimal('100.00'))
        layers = list(CostQueue.objects.filter(cost=cost, remaining_quantity__gt=0))
        self.assertEqual(len(layers), 1)
        self.assertEqual(layers[0].remaining_quantity, 5)
        self.assertEqual(layers[0].unit_cost, Decimal('20.0000'))

    def test_zero_cost_issue_allowed(self):
        sku = make_sku(title='零成本', slug='m2-zero-cost')
        record_movement(sku=sku, warehouse=self.warehouse, biz_type='adjust',
                        quantity=2, unit_cost=Decimal('0'))
        mv = record_movement(sku=sku, warehouse=self.warehouse, biz_type='sale_out',
                             quantity=-2)
        self.assertEqual(mv.unit_cost, Decimal('0'))
        self.assertEqual(available_stock(sku), 0)


class TraceTest(DocTestBase):
    def test_lot_forward_and_reverse_trace(self):
        sku = make_sku(title='批次品', slug='m2-lot-item', track_lot=True)
        lot = Lot.objects.create(sku=sku, code='LOT-T1', produced_at=date(2030, 1, 1))
        doc = services_docs.create_inout(
            io_type=InOut.Type.PURCHASE_RECEIPT, doc_date=date.today(),
            warehouse=self.warehouse,
            lines=[{'sku': sku, 'quantity': 5, 'lot_id': lot.id,
                    'unit_cost': Decimal('8.00')}], operator=self.user,
        )
        apply_action(doc, 'complete', operator=self.user)
        result = services_docs.trace_lot(lot)
        self.assertEqual(len(result['movements']), 1)
        self.assertIn(doc.doc_no, result['biz_refs'])
        doc_trace = services_docs.trace_document(doc)
        self.assertEqual(doc_trace['lots'][0]['code'], 'LOT-T1')

    def test_serial_auto_generated_on_receipt(self):
        sku = make_sku(title='序列品', slug='m2-serial-item', track_serial=True)
        doc = services_docs.create_inout(
            io_type=InOut.Type.PURCHASE_RECEIPT, doc_date=date.today(),
            warehouse=self.warehouse,
            lines=[{'sku': sku, 'quantity': 2, 'unit_cost': Decimal('1.00')}],
            operator=self.user,
        )
        doc = apply_action(doc, 'complete', operator=self.user)
        mv = StockMovement.objects.get(sku=sku)
        self.assertEqual(len([s for s in mv.serial_no.split(',') if s]), 2)
        found = services_docs.trace_serial(mv.serial_no.split(',')[0])
        self.assertEqual(found.count(), 1)

    def test_serial_required_on_issue(self):
        sku = make_sku(title='序列出库', slug='m2-serial-out', track_serial=True)
        record_movement(sku=sku, warehouse=self.warehouse, biz_type='purchase_in',
                        quantity=1, serial_no='SN-X')
        doc = services_docs.create_inout(
            io_type=InOut.Type.SALES_ISSUE, doc_date=date.today(),
            warehouse=self.warehouse, lines=[{'sku': sku, 'quantity': 1}],
            operator=self.user,
        )
        with self.assertRaisesMessage(ValueError, '必须指定序列号'):
            apply_action(doc, 'complete', operator=self.user)


class ReplenishTest(DocTestBase):
    def test_net_requirement_suggestion(self):
        record_movement(sku=self.sku, warehouse=self.warehouse, biz_type='adjust',
                        quantity=3)
        Replenish.objects.create(
            warehouse=self.warehouse, sku=self.sku,
            min_qty=5, max_qty=20, safety_qty=2, reorder_point=5,
        )
        suggestions = services_docs.run_replenish(warehouse=self.warehouse)
        self.assertEqual(len(suggestions), 1)
        self.assertEqual(suggestions[0].suggested_qty, 19)  # 20 - (3-2)
        self.assertEqual(ReplenishSuggestion.objects.filter(
            status=ReplenishSuggestion.Status.OPEN).count(), 1)
        again = services_docs.run_replenish(warehouse=self.warehouse)
        self.assertEqual(ReplenishSuggestion.objects.count(), 1)
        self.assertEqual(again[0].pk, suggestions[0].pk)


class WarehouseAcctPostingTest(DocTestBase):
    def test_warehouse_account_override(self):
        from accounting.models import Account

        custom = Account.objects.create(
            code='640199', name='仓储自定义成本', account_type=Account.Type.EXPENSE)
        WarehouseAcct.objects.create(
            warehouse=self.warehouse, key=WarehouseAcct.Key.COGS, account=custom,
        )
        self.receipt(5)
        doc = services_docs.create_inout(
            io_type=InOut.Type.SALES_ISSUE, doc_date=date.today(),
            warehouse=self.warehouse, lines=[{'sku': self.sku, 'quantity': 1}],
            operator=self.user,
        )
        doc = apply_action(doc, 'complete', operator=self.user)
        fact = Fact.objects.get(doc_type='inout', doc_id=doc.pk)
        self.assertTrue(fact.lines.filter(account=custom, amount_acct_dr__gt=0).exists())


class InventoryApiTest(DocTestBase):
    def setUp(self):
        self.client = APIClient()
        token, _ = Token.objects.get_or_create(user=self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')

    def test_create_and_complete_inout_api(self):
        response = self.client.post('/api/warehouse/inouts/create/', {
            'io_type': 'purchase_receipt', 'doc_date': date.today().isoformat(),
            'warehouse_id': self.warehouse.id,
            'lines': [{'sku_id': self.sku.id, 'quantity': 3, 'unit_cost': '2.50'}],
        }, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        doc_id = response.data['id']
        response = self.client.post(f'/api/warehouse/inouts/{doc_id}/complete/', {}, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['doc_status'], 'CO')
        response = self.client.get('/api/warehouse/inouts/')
        self.assertEqual(response.data['count'], 1)
        response = self.client.get('/api/warehouse/valuation/')
        self.assertEqual(response.data['total_value'], '7.50')
