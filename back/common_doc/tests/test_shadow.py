"""旧单据影子字段：save() 派生 + update_fields 白名单兼容（spec §3.3）。"""
from django.test import TestCase

from common_doc.doc_status import DocAction, DocStatus
from common_doc.engine import apply_action
from common_doc.exceptions import DocActionError
from orders.models import Channel, Order
from production.models import ProductionOrder
from purchase.models import PurchaseOrder
from settlement.models import Settlement


class ShadowMapCoverageTest(TestCase):
    """四个旧单据的每个 status 取值都必须有映射，否则会静默落到草稿。"""

    def test_maps_cover_every_legacy_status(self):
        cases = [
            (Order, [value for value, _ in Order.STATUS_CHOICES]),
            (PurchaseOrder, list(PurchaseOrder.Status.values)),
            (ProductionOrder, list(ProductionOrder.Status.values)),
            (Settlement, [value for value, _ in Settlement.STATUS_CHOICES]),
        ]
        for model, statuses in cases:
            with self.subTest(model=model.__name__):
                self.assertEqual(set(model.DOC_STATUS_MAP), set(statuses))
                self.assertTrue(set(model.DOC_STATUS_MAP.values()) <= set(DocStatus.values))


class OrderShadowFieldTest(TestCase):
    def setUp(self):
        self.channel, _ = Channel.objects.get_or_create(code='mall', defaults={'name': '商城'})

    def make_order(self, status='pending'):
        return Order.objects.create(
            order_number=f'T{status}', channel=self.channel, status=status,
            total_amount=100, final_amount=100, payment_method='wechat',
        )

    def test_create_derives_doc_status(self):
        self.assertEqual(self.make_order('pending').doc_status, DocStatus.DRAFTED)
        self.assertEqual(self.make_order('delivered').doc_status, DocStatus.COMPLETED)
        self.assertEqual(self.make_order('refunded').doc_status, DocStatus.REVERSED)

    def test_update_fields_whitelist_persists_doc_status(self):
        order = self.make_order()
        order.status = 'confirmed'
        order.save(update_fields=['status'])
        order.refresh_from_db()
        self.assertEqual(order.doc_status, DocStatus.IN_PROGRESS)

    def test_update_fields_with_extra_columns(self):
        order = self.make_order()
        order.status = 'shipped'
        order.merchant_remark = '已出库'
        order.save(update_fields=['status', 'merchant_remark', 'updated_at'])
        order.refresh_from_db()
        self.assertEqual(order.doc_status, DocStatus.COMPLETED)
        self.assertEqual(order.merchant_remark, '已出库')

    def test_update_fields_already_containing_doc_status_not_duplicated(self):
        order = self.make_order()
        order.status = 'cancelled'
        order.save(update_fields=['status', 'doc_status'])
        order.refresh_from_db()
        self.assertEqual(order.doc_status, DocStatus.VOIDED)

    def test_unrelated_update_fields_keeps_doc_status(self):
        order = self.make_order('delivered')
        order.merchant_remark = '备注'
        order.save(update_fields=['merchant_remark'])
        order.refresh_from_db()
        self.assertEqual(order.doc_status, DocStatus.COMPLETED)

    def test_full_save_rederives(self):
        order = self.make_order()
        order.status = 'delivered'
        order.save()
        order.refresh_from_db()
        self.assertEqual(order.doc_status, DocStatus.COMPLETED)

    def test_engine_refuses_legacy_shadow_document(self):
        order = self.make_order()
        with self.assertRaises(DocActionError) as ctx:
            apply_action(order, DocAction.COMPLETE)
        self.assertEqual(ctx.exception.code, 'doc_legacy_shadow')
        order.refresh_from_db()
        self.assertEqual(order.doc_status, DocStatus.DRAFTED)
        self.assertEqual(order.status, 'pending')
