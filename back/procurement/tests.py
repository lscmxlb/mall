"""M3-2 采购申请与询价测试：申请审批/转单、询价比价/授标/转单、API 权限。"""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from common_doc.models import UOM, UOMConversion
from partners.models import BusinessPartner
from products.models import Product, Sku
from purchase.models import PurchaseOrder
from roles.models import Role
from warehouse.models import Warehouse
from workflow.models import ApprovalFlow, ApprovalNode, ApprovalPolicy
from workflow.services import approve_record, pending_approval_for, reject_record

from . import services
from .models import RfQ, RfQResponse, Requisition

User = get_user_model()


def _sku(code, price='10'):
    product = Product.objects.create(title=f'采购测试 {code}')
    return Sku.objects.create(product=product, code=code, price=Decimal(price))


class ProcurementBaseTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_superuser(username='proc-admin', password='x')
        cls.warehouse = Warehouse.objects.create(
            name='采购测试仓', code='WH-PROC', contact='张三', phone='13800000001',
            province='广东', city='深圳', district='南山', address='测试地址',
        )
        cls.supplier1 = BusinessPartner.objects.create(
            code='SUP-P1', name='供应商甲', type='supplier',
        )
        cls.supplier2 = BusinessPartner.objects.create(
            code='SUP-P2', name='供应商乙', type='supplier',
        )
        cls.supplier3 = BusinessPartner.objects.create(
            code='SUP-P3', name='供应商丙', type='supplier',
        )
        cls.sku1 = _sku('SKU-PROC-1')
        cls.sku2 = _sku('SKU-PROC-2')
        cls.pcs = UOM.objects.get_or_create(
            symbol='pcs', defaults={'name': '件', 'precision': 0, 'is_base': True},
        )[0]
        cls.box = UOM.objects.get_or_create(
            symbol='box', defaults={'name': '箱', 'precision': 0},
        )[0]
        UOMConversion.objects.get_or_create(
            from_uom=cls.box, to_uom=cls.pcs,
            defaults={'multiply': Decimal('12'), 'divide': Decimal('1')},
        )

    def _requisition(self, items=None, **kwargs):
        kwargs.setdefault('partner', self.supplier1)
        return services.create_requisition(
            items=items or [
                {'sku': self.sku1, 'quantity': Decimal('2.5'), 'estimated_price': Decimal('10.5')},
            ],
            operator=self.admin, warehouse=self.warehouse,
            **kwargs,
        )


class RequisitionServiceTest(ProcurementBaseTest):
    def test_create_computes_total_and_number(self):
        req = self._requisition()
        self.assertTrue(req.code.startswith('PR'))
        self.assertEqual(req.total_estimated_amount, Decimal('26.25'))
        self.assertEqual(req.lines.count(), 1)
        self.assertEqual(req.status, Requisition.Status.DRAFT)

    def test_submit_without_policy_auto_approves(self):
        req = self._requisition()
        services.submit_requisition(req, operator=self.admin)
        req.refresh_from_db()
        self.assertEqual(req.status, Requisition.Status.APPROVED)
        self.assertIsNotNone(req.submitted_at)
        self.assertIsNotNone(req.approved_at)

    def test_approval_pending_and_approve_callback(self):
        flow = ApprovalFlow.objects.create(name='申请审批流', created_by=self.admin)
        ApprovalNode.objects.create(
            flow=flow, name='主管审批', order=1, node_type='user', user_id=self.admin.pk,
        )
        ApprovalPolicy.objects.create(
            name='申请金额审批', doc_type='requisition', flow=flow, priority=1,
        )
        req = self._requisition()
        services.submit_requisition(req, operator=self.admin)
        req.refresh_from_db()
        self.assertEqual(req.status, Requisition.Status.SUBMITTED)
        record = pending_approval_for(req)
        self.assertIsNotNone(record)
        approve_record(record, self.admin)
        req.refresh_from_db()
        self.assertEqual(req.status, Requisition.Status.APPROVED)

    def test_rejection_returns_to_draft(self):
        flow = ApprovalFlow.objects.create(name='驳回流', created_by=self.admin)
        ApprovalNode.objects.create(
            flow=flow, name='主管审批', order=1, node_type='user', user_id=self.admin.pk,
        )
        ApprovalPolicy.objects.create(
            name='驳回策略', doc_type='requisition', flow=flow, priority=1,
        )
        req = self._requisition()
        services.submit_requisition(req, operator=self.admin)
        reject_record(pending_approval_for(req), self.admin, '预算不足')
        req.refresh_from_db()
        self.assertEqual(req.status, Requisition.Status.DRAFT)
        self.assertIsNone(req.submitted_at)

    def test_convert_to_purchase_order(self):
        req = self._requisition(items=[
            {'sku': self.sku1, 'quantity': Decimal('3'), 'estimated_price': Decimal('10.555')},
            {'sku': self.sku2, 'quantity': Decimal('2'), 'estimated_price': Decimal('4.444')},
        ])
        services.submit_requisition(req, operator=self.admin)
        order = services.convert_requisition_to_order(req, operator=self.admin)
        req.refresh_from_db()
        self.assertEqual(req.status, Requisition.Status.CONVERTED)
        self.assertEqual(req.purchase_order_id, order.pk)
        self.assertEqual(order.items.count(), 2)
        self.assertEqual(order.items.get(sku=self.sku1).quantity, 3)
        self.assertEqual(order.items.get(sku=self.sku1).unit_price, Decimal('10.56'))
        self.assertEqual(order.items.get(sku=self.sku2).unit_price, Decimal('4.44'))
        with self.assertRaises(ValueError):
            services.convert_requisition_to_order(req, operator=self.admin)

    def test_convert_requires_approved(self):
        req = self._requisition()
        with self.assertRaises(ValueError):
            services.convert_requisition_to_order(req, operator=self.admin)

    def test_convert_fractional_base_qty_rejected(self):
        req = self._requisition(items=[
            {'sku': self.sku1, 'quantity': Decimal('1.5'), 'estimated_price': Decimal('10')},
        ])
        services.submit_requisition(req, operator=self.admin)
        with self.assertRaises(ValueError):
            services.convert_requisition_to_order(req, operator=self.admin)

    def test_convert_with_uom_conversion(self):
        req = self._requisition(items=[
            {
                'sku': self.sku1, 'quantity': Decimal('2'), 'uom': self.box,
                'estimated_price': Decimal('100'),
            },
        ])
        services.submit_requisition(req, operator=self.admin)
        order = services.convert_requisition_to_order(req, operator=self.admin)
        self.assertEqual(order.items.get().quantity, 24)

    def test_convert_uses_header_partner_fallback(self):
        req = self._requisition(partner=None, items=[
            {'sku': self.sku1, 'quantity': Decimal('3'), 'estimated_price': Decimal('10')},
        ])
        services.submit_requisition(req, operator=self.admin)
        with self.assertRaises(ValueError):
            services.convert_requisition_to_order(req, operator=self.admin)
        order = services.convert_requisition_to_order(
            req, partner=self.supplier2, operator=self.admin,
        )
        self.assertEqual(order.partner, self.supplier2)

    def test_update_only_draft(self):
        req = self._requisition()
        services.update_requisition(
            req, items=[{'sku': self.sku2, 'quantity': Decimal('1'),
                         'estimated_price': Decimal('9')}],
        )
        self.assertEqual(req.lines.get().sku, self.sku2)
        self.assertEqual(req.total_estimated_amount, Decimal('9.00'))
        services.submit_requisition(req, operator=self.admin)
        with self.assertRaises(ValueError):
            services.update_requisition(req, note='晚改')

    def test_cancel_and_delete(self):
        req = self._requisition()
        services.cancel_requisition(req, operator=self.admin)
        self.assertEqual(req.status, Requisition.Status.CANCELLED)
        with self.assertRaises(ValueError):
            services.delete_requisition(req)
        draft = self._requisition()
        services.delete_requisition(draft)
        self.assertFalse(Requisition.objects.filter(pk=draft.pk).exists())


class RfQServiceTest(ProcurementBaseTest):
    def _rfq(self, suppliers=None, lines=None):
        return services.create_rfq(
            lines=lines or [
                {'sku': self.sku1, 'quantity': Decimal('10'), 'target_price': Decimal('9')},
                {'sku': self.sku2, 'quantity': Decimal('5')},
            ],
            suppliers=suppliers or [self.supplier1, self.supplier2],
            operator=self.admin, warehouse=self.warehouse,
        )

    def _responded(self, rfq=None):
        rfq = rfq or self._rfq()
        services.send_rfq(rfq, operator=self.admin)
        lines = list(rfq.lines.order_by('id'))
        low = services.record_response(
            rfq, partner=self.supplier1, operator=self.admin,
            items=[
                {'rfq_line_id': lines[0].pk, 'unit_price': Decimal('8.5'), 'quantity': Decimal('10')},
                {'rfq_line_id': lines[1].pk, 'unit_price': Decimal('3'), 'lead_time_days': 7},
            ],
        )
        high = services.record_response(
            rfq, partner=self.supplier2, operator=self.admin,
            items=[
                {'rfq_line_id': lines[0].pk, 'unit_price': Decimal('9.5')},
                {'rfq_line_id': lines[1].pk, 'unit_price': Decimal('3')},
            ],
        )
        services.submit_response(low, operator=self.admin)
        services.submit_response(high, operator=self.admin)
        return rfq, low, high

    def test_create_snapshots_requisition(self):
        req = self._requisition()
        services.submit_requisition(req, operator=self.admin)
        rfq = services.create_rfq(
            lines=[], suppliers=[self.supplier1], operator=self.admin, requisition=req,
        )
        self.assertTrue(rfq.code.startswith('RFQ'))
        self.assertEqual(rfq.requisition_id, req.pk)
        self.assertEqual(rfq.lines.count(), 1)
        self.assertEqual(rfq.invites.count(), 1)
        self.assertEqual(rfq.warehouse_id, self.warehouse.pk)

    def test_rfq_requires_supplier_and_lines(self):
        with self.assertRaises(ValueError):
            services.create_rfq(lines=[], suppliers=[], operator=self.admin)
        with self.assertRaises(ValueError):
            services.create_rfq(
                lines=[{'sku': self.sku1, 'quantity': Decimal('1')}],
                suppliers=[], operator=self.admin,
            )

    def test_send_requires_invites(self):
        rfq = self._rfq()
        rfq.invites.all().delete()
        with self.assertRaises(ValueError):
            services.send_rfq(rfq, operator=self.admin)

    def test_uninvited_supplier_cannot_respond(self):
        rfq = self._rfq(suppliers=[self.supplier1])
        services.send_rfq(rfq, operator=self.admin)
        line = rfq.lines.first()
        with self.assertRaises(ValueError):
            services.record_response(
                rfq, partner=self.supplier2,
                items=[{'rfq_line_id': line.pk, 'unit_price': Decimal('8')}],
            )

    def test_submitted_response_cannot_be_modified(self):
        rfq, low, _ = self._responded()
        line = rfq.lines.first()
        with self.assertRaises(ValueError):
            services.record_response(
                rfq, partner=self.supplier1,
                items=[{'rfq_line_id': line.pk, 'unit_price': Decimal('7')}],
            )

    def test_compare_marks_best_quote(self):
        rfq, low, high = self._responded()
        comparison = services.compare_rfq(rfq)
        first = comparison['lines'][0]['quotes']
        self.assertEqual(len(first), 2)
        self.assertTrue(first[0]['is_best'])
        self.assertEqual(first[0]['partner'], self.supplier1)
        self.assertEqual(str(first[0]['unit_price']), '8.500000')

    def test_award_requires_full_coverage(self):
        rfq = self._rfq()
        services.send_rfq(rfq, operator=self.admin)
        first_line = rfq.lines.first()
        response = services.record_response(
            rfq, partner=self.supplier1,
            items=[{'rfq_line_id': first_line.pk, 'unit_price': Decimal('8')}],
        )
        services.submit_response(response, operator=self.admin)
        with self.assertRaises(ValueError):
            services.award_rfq(rfq, response, operator=self.admin)

    def test_award_and_convert(self):
        rfq, low, _ = self._responded()
        services.award_rfq(rfq, low, operator=self.admin)
        rfq.refresh_from_db()
        self.assertEqual(rfq.status, RfQ.Status.AWARDED)
        self.assertEqual(rfq.awarded_response_id, low.pk)
        order = services.convert_rfq_to_order(rfq, operator=self.admin)
        rfq.refresh_from_db()
        self.assertEqual(rfq.status, RfQ.Status.CONVERTED)
        self.assertEqual(rfq.purchase_order_id, order.pk)
        self.assertEqual(order.partner, self.supplier1)
        item = order.items.get(sku=self.sku1)
        self.assertEqual(item.quantity, 10)
        self.assertEqual(item.unit_price, Decimal('8.50'))
        with self.assertRaises(ValueError):
            services.convert_rfq_to_order(rfq, operator=self.admin)

    def test_cancel(self):
        rfq = self._rfq()
        services.cancel_rfq(rfq, operator=self.admin)
        self.assertEqual(rfq.status, RfQ.Status.CANCELLED)
        services.delete_rfq(rfq)
        self.assertFalse(RfQ.objects.filter(pk=rfq.pk).exists())

    def test_tiers_validate_ranges(self):
        rfq = self._rfq(suppliers=[self.supplier1])
        services.send_rfq(rfq, operator=self.admin)
        line = rfq.lines.first()
        invalid_cases = [
            [{'min_quantity': '0', 'unit_price': '5'}],
            [{'min_quantity': '10', 'max_quantity': '9', 'unit_price': '5'}],
            [
                {'min_quantity': '1', 'max_quantity': '10', 'unit_price': '5'},
                {'min_quantity': '10', 'max_quantity': '20', 'unit_price': '4'},
            ],
            [
                {'min_quantity': '10', 'max_quantity': '20', 'unit_price': '4'},
                {'min_quantity': '1', 'unit_price': '5'},
            ],
            [
                {'min_quantity': '1', 'unit_price': '5'},
                {'min_quantity': '10', 'max_quantity': '20', 'unit_price': '4'},
            ],
            [
                {'min_quantity': '1', 'max_quantity': '10', 'unit_price': '5'},
                {'min_quantity': '1', 'max_quantity': '20', 'unit_price': '4'},
            ],
        ]
        for tiers in invalid_cases:
            with self.assertRaises(ValueError, msg=str(tiers)):
                services.record_response(
                    rfq, partner=self.supplier1,
                    items=[{
                        'rfq_line_id': line.pk, 'unit_price': Decimal('10'),
                        'tiers': tiers,
                    }],
                )

    def test_tier_pricing_total_and_effective_price(self):
        rfq = self._rfq(
            suppliers=[self.supplier1],
            lines=[
                {'sku': self.sku1, 'quantity': Decimal('60')},
                {'sku': self.sku2, 'quantity': Decimal('5')},
            ],
        )
        services.send_rfq(rfq, operator=self.admin)
        lines = list(rfq.lines.order_by('id'))
        response = services.record_response(
            rfq, partner=self.supplier1, operator=self.admin,
            items=[
                {
                    'rfq_line_id': lines[0].pk, 'quantity': Decimal('60'),
                    'unit_price': Decimal('10'),
                    'tiers': [
                        {'min_quantity': '1', 'max_quantity': '49', 'unit_price': '9.5'},
                        {'min_quantity': '50', 'unit_price': '8'},
                    ],
                },
                {
                    'rfq_line_id': lines[1].pk, 'quantity': Decimal('5'),
                    'unit_price': Decimal('10'),
                    'tiers': [{'min_quantity': '10', 'unit_price': '7'}],
                },
            ],
        )
        # 60 × 8（命中 50+ 档）+ 5 × 10（未达起订量回退基础价）
        self.assertEqual(response.total_amount, Decimal('530.00'))
        quote = response.lines.get(rfq_line=lines[0])
        self.assertEqual(quote.tiers.count(), 2)
        self.assertEqual(quote.effective_unit_price(Decimal('30')), Decimal('9.5'))
        self.assertEqual(quote.effective_unit_price(Decimal('60')), Decimal('8'))
        self.assertEqual(quote.effective_unit_price(Decimal('120')), Decimal('8'))
        fallback = response.lines.get(rfq_line=lines[1])
        self.assertEqual(fallback.effective_unit_price(Decimal('5')), Decimal('10'))

    def test_compare_and_convert_use_tier_price(self):
        rfq = self._rfq(
            suppliers=[self.supplier1, self.supplier2],
            lines=[{'sku': self.sku1, 'quantity': Decimal('60')}],
        )
        services.send_rfq(rfq, operator=self.admin)
        line = rfq.lines.first()
        plain = services.record_response(
            rfq, partner=self.supplier1, operator=self.admin,
            items=[{'rfq_line_id': line.pk, 'quantity': Decimal('60'), 'unit_price': Decimal('8.5')}],
        )
        tiered = services.record_response(
            rfq, partner=self.supplier2, operator=self.admin,
            items=[{
                'rfq_line_id': line.pk, 'quantity': Decimal('60'), 'unit_price': Decimal('9.5'),
                'tiers': [{'min_quantity': '50', 'unit_price': '7.5'}],
            }],
        )
        services.submit_response(plain, operator=self.admin)
        services.submit_response(tiered, operator=self.admin)

        comparison = services.compare_rfq(rfq)
        quotes = comparison['lines'][0]['quotes']
        self.assertEqual(quotes[0]['partner'], self.supplier2)
        self.assertTrue(quotes[0]['is_best'])
        self.assertEqual(quotes[0]['unit_price'], Decimal('9.5'))
        self.assertEqual(quotes[0]['effective_unit_price'], Decimal('7.5'))
        self.assertEqual(quotes[0]['amount'], Decimal('450.000000'))
        self.assertFalse(quotes[1]['is_best'])

        services.award_rfq(rfq, tiered, operator=self.admin)
        order = services.convert_rfq_to_order(rfq, operator=self.admin)
        item = order.items.get(sku=self.sku1)
        self.assertEqual(item.quantity, 60)
        self.assertEqual(item.unit_price, Decimal('7.50'))


class ProcurementApiTest(ProcurementBaseTest):
    def setUp(self):
        self.client = APIClient()
        self.client.credentials(
            HTTP_AUTHORIZATION=f'Token {Token.objects.create(user=self.admin).key}',
        )
        self.plain = User.objects.create_user(username='proc-plain', password='x')
        self.plain_client = APIClient()
        self.plain_client.credentials(
            HTTP_AUTHORIZATION=f'Token {Token.objects.create(user=self.plain).key}',
        )

    def test_anonymous_401_and_plain_403(self):
        self.assertEqual(APIClient().get('/api/procurement/requisitions/').status_code, 401)
        self.assertEqual(APIClient().get('/api/procurement/rfqs/').status_code, 401)
        self.assertEqual(self.plain_client.get('/api/procurement/requisitions/').status_code, 403)
        self.assertEqual(self.plain_client.get('/api/procurement/rfqs/').status_code, 403)

    def test_requisition_api_flow(self):
        resp = self.client.post('/api/procurement/requisitions/create/', {
            'warehouse_id': self.warehouse.pk,
            'partner_id': self.supplier1.pk,
            'items': [{'sku_id': self.sku1.pk, 'quantity': '4.0000', 'estimated_price': '12.5'}],
            'note': 'API 申请',
        }, format='json')
        self.assertEqual(resp.status_code, 201, resp.data)
        req_id = resp.data['id']
        self.assertTrue(resp.data['code'].startswith('PR'))
        self.assertEqual(Decimal(resp.data['total_estimated_amount']), Decimal('50.00'))

        resp = self.client.post(f'/api/procurement/requisitions/{req_id}/submit/')
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertEqual(resp.data['status'], 'approved')

        resp = self.client.post(f'/api/procurement/requisitions/{req_id}/convert/', {}, format='json')
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertTrue(resp.data['purchase_order_code'].startswith('PO'))
        self.assertTrue(
            PurchaseOrder.objects.filter(pk=resp.data['purchase_order_id']).exists(),
        )

        resp = self.client.get(f'/api/procurement/requisitions/{req_id}/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['status'], 'converted')

    def test_rfq_api_flow(self):
        resp = self.client.post('/api/procurement/rfqs/create/', {
            'warehouse_id': self.warehouse.pk,
            'supplier_ids': [self.supplier1.pk, self.supplier2.pk],
            'lines': [
                {'sku_id': self.sku1.pk, 'quantity': '6', 'target_price': '9'},
                {'sku_id': self.sku2.pk, 'quantity': '2'},
            ],
        }, format='json')
        self.assertEqual(resp.status_code, 201, resp.data)
        rfq_id = resp.data['id']
        line_ids = [line['id'] for line in resp.data['lines']]

        resp = self.client.post(f'/api/procurement/rfqs/{rfq_id}/send/')
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertEqual(resp.data['status'], 'sent')

        resp = self.client.post(f'/api/procurement/rfqs/{rfq_id}/responses/', {
            'partner_id': self.supplier1.pk,
            'items': [
                {'rfq_line_id': line_ids[0], 'unit_price': '8', 'quantity': '6'},
                {'rfq_line_id': line_ids[1], 'unit_price': '3'},
            ],
        }, format='json')
        self.assertEqual(resp.status_code, 201, resp.data)
        response_id = resp.data['id']
        self.assertEqual(Decimal(resp.data['total_amount']), Decimal('54.00'))

        resp = self.client.post(
            f'/api/procurement/rfqs/{rfq_id}/responses/{response_id}/submit/',
        )
        self.assertEqual(resp.status_code, 200, resp.data)

        resp = self.client.get(f'/api/procurement/rfqs/{rfq_id}/compare/')
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertTrue(resp.data['lines'][0]['quotes'][0]['is_best'])

        resp = self.client.post(f'/api/procurement/rfqs/{rfq_id}/award/', {
            'response_id': response_id,
        }, format='json')
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertEqual(resp.data['status'], 'awarded')

        resp = self.client.post(f'/api/procurement/rfqs/{rfq_id}/convert/', {}, format='json')
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertTrue(resp.data['purchase_order_code'].startswith('PO'))

    def test_rfq_tier_quote_api(self):
        resp = self.client.post('/api/procurement/rfqs/create/', {
            'warehouse_id': self.warehouse.pk,
            'supplier_ids': [self.supplier1.pk],
            'lines': [{'sku_id': self.sku1.pk, 'quantity': '60'}],
        }, format='json')
        self.assertEqual(resp.status_code, 201, resp.data)
        rfq_id = resp.data['id']
        line_id = resp.data['lines'][0]['id']

        resp = self.client.post(f'/api/procurement/rfqs/{rfq_id}/send/')
        self.assertEqual(resp.status_code, 200, resp.data)

        resp = self.client.post(f'/api/procurement/rfqs/{rfq_id}/responses/', {
            'partner_id': self.supplier1.pk,
            'items': [{
                'rfq_line_id': line_id,
                'quantity': '60',
                'unit_price': '10',
                'tiers': [
                    {'min_quantity': '1', 'max_quantity': '49', 'unit_price': '9.5'},
                    {'min_quantity': '50', 'unit_price': '8'},
                ],
            }],
        }, format='json')
        self.assertEqual(resp.status_code, 201, resp.data)
        response_id = resp.data['id']
        self.assertEqual(Decimal(resp.data['total_amount']), Decimal('480.00'))
        tiers = resp.data['lines'][0]['tiers']
        self.assertEqual(len(tiers), 2)
        self.assertEqual(Decimal(tiers[1]['min_quantity']), Decimal('50'))
        self.assertIsNone(tiers[1]['max_quantity'])

        resp = self.client.post(
            f'/api/procurement/rfqs/{rfq_id}/responses/{response_id}/submit/',
        )
        self.assertEqual(resp.status_code, 200, resp.data)

        resp = self.client.get(f'/api/procurement/rfqs/{rfq_id}/compare/')
        self.assertEqual(resp.status_code, 200, resp.data)
        quote = resp.data['lines'][0]['quotes'][0]
        self.assertTrue(quote['is_best'])
        self.assertEqual(Decimal(quote['effective_unit_price']), Decimal('8'))
        self.assertEqual(Decimal(quote['amount']), Decimal('480'))
        self.assertEqual(len(quote['tiers']), 2)

        resp = self.client.post(f'/api/procurement/rfqs/{rfq_id}/award/', {
            'response_id': response_id,
        }, format='json')
        self.assertEqual(resp.status_code, 200, resp.data)

        resp = self.client.post(f'/api/procurement/rfqs/{rfq_id}/convert/', {}, format='json')
        self.assertEqual(resp.status_code, 201, resp.data)
        order = PurchaseOrder.objects.get(pk=resp.data['purchase_order_id'])
        self.assertEqual(order.items.get(sku=self.sku1).unit_price, Decimal('8.00'))

    def test_api_validation_errors(self):
        resp = self.client.post('/api/procurement/requisitions/create/', {
            'items': [{'sku_id': 999999, 'quantity': '1'}],
        }, format='json')
        self.assertEqual(resp.status_code, 400)
        resp = self.client.post('/api/procurement/rfqs/create/', {
            'supplier_ids': [], 'lines': [{'sku_id': self.sku1.pk, 'quantity': '1'}],
        }, format='json')
        self.assertEqual(resp.status_code, 400)
        resp = self.client.get('/api/procurement/requisitions/999999/')
        self.assertEqual(resp.status_code, 404)
