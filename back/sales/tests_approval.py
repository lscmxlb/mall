"""M3 补强：报价单 / 销售订单审批策略接入（D19）。"""
from decimal import Decimal

from rest_framework.test import APIClient

from workflow.models import ApprovalFlow, ApprovalNode, ApprovalPolicy
from workflow.services import (
    approve_record, match_condition, pending_approval_for, reject_record,
)

from . import services
from .models import Quotation, SalesOrder
from .tests import DOC_DATE, SalesBase


class ApprovalTestBase(SalesBase):
    def make_flow(self, name='销售审批流'):
        flow = ApprovalFlow.objects.create(name=name, created_by=self.admin)
        ApprovalNode.objects.create(
            flow=flow, name='销售主管', order=1, node_type='user', user_id=self.admin.pk,
        )
        return flow

    def make_policy(self, doc_type, flow, condition=None, priority=1):
        return ApprovalPolicy.objects.create(
            name=f'{doc_type} 策略', doc_type=doc_type, flow=flow,
            condition=condition, priority=priority,
        )

    def make_quotation(self):
        return services.create_quotation(
            partner=self.customer, lines=self.lines(), operator=self.admin, doc_date=DOC_DATE,
        )


class QuotationApprovalTest(ApprovalTestBase):
    def test_send_pending_until_approved(self):
        flow = self.make_flow()
        self.make_policy('quotation', flow, condition={'discount_gte': 5})
        quotation = self.make_quotation()

        services.send_quotation(quotation, operator=self.admin)
        quotation.refresh_from_db()
        self.assertEqual(quotation.status, Quotation.Status.DRAFT)
        record = pending_approval_for(quotation)
        self.assertIsNotNone(record)
        self.assertEqual(record.doc_type, 'quotation')
        self.assertEqual(Decimal(record.context['discount_percent']), Decimal('10'))

        approve_record(record, self.admin)
        quotation.refresh_from_db()
        self.assertEqual(quotation.status, Quotation.Status.SENT)

    def test_reject_keeps_draft_and_allows_resubmit(self):
        flow = self.make_flow()
        self.make_policy('quotation', flow)
        quotation = self.make_quotation()
        services.send_quotation(quotation, operator=self.admin)
        reject_record(pending_approval_for(quotation), self.admin, '折扣过高')
        quotation.refresh_from_db()
        self.assertEqual(quotation.status, Quotation.Status.DRAFT)
        self.assertIsNone(pending_approval_for(quotation))

        services.send_quotation(quotation, operator=self.admin)
        self.assertIsNotNone(pending_approval_for(quotation))

    def test_no_policy_sends_directly(self):
        quotation = self.make_quotation()
        services.send_quotation(quotation, operator=self.admin)
        quotation.refresh_from_db()
        self.assertEqual(quotation.status, Quotation.Status.SENT)
        self.assertIsNone(pending_approval_for(quotation))

    def test_condition_not_matched_sends_directly(self):
        flow = self.make_flow()
        self.make_policy('quotation', flow, condition={'discount_gte': 20})
        quotation = self.make_quotation()
        services.send_quotation(quotation, operator=self.admin)
        quotation.refresh_from_db()
        self.assertEqual(quotation.status, Quotation.Status.SENT)

    def test_pending_quotation_cannot_delete_but_cancel_cancels_approval(self):
        flow = self.make_flow()
        self.make_policy('quotation', flow)
        quotation = self.make_quotation()
        services.send_quotation(quotation, operator=self.admin)
        with self.assertRaisesMessage(ValueError, '待审批'):
            services.delete_quotation(quotation)
        services.cancel_quotation(quotation, operator=self.admin)
        quotation.refresh_from_db()
        self.assertEqual(quotation.status, Quotation.Status.CANCELLED)
        self.assertIsNone(pending_approval_for(quotation))


class SalesOrderApprovalTest(ApprovalTestBase):
    def test_confirm_pending_until_approved(self):
        flow = self.make_flow()
        self.make_policy('sales_order', flow, condition={'amount_gte': 100})
        order = self.make_order()
        services.confirm_order(order, operator=self.admin)
        order.refresh_from_db()
        self.assertEqual(order.status, SalesOrder.Status.DRAFT)
        record = pending_approval_for(order)
        self.assertIsNotNone(record)
        self.assertEqual(Decimal(record.context['amount']), Decimal('900.00'))

        approve_record(record, self.admin)
        order.refresh_from_db()
        self.assertEqual(order.status, SalesOrder.Status.CONFIRMED)
        self.assertTrue(order.logs.filter(action='confirmed').exists())

    def test_reject_keeps_draft_with_log(self):
        flow = self.make_flow()
        self.make_policy('sales_order', flow)
        order = self.make_order()
        services.confirm_order(order, operator=self.admin)
        reject_record(pending_approval_for(order), self.admin, '库存不足')
        order.refresh_from_db()
        self.assertEqual(order.status, SalesOrder.Status.DRAFT)
        self.assertTrue(order.logs.filter(action='approval_rejected').exists())

    def test_confirm_api_returns_202_then_approve(self):
        flow = self.make_flow()
        self.make_policy('sales_order', flow)
        order = self.make_order()
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f'Token {self.admin_token.key}')
        response = client.put(f'/api/sales/orders/{order.id}/confirm/')
        self.assertEqual(response.status_code, 202, response.data)
        self.assertTrue(response.data['approval_required'])
        self.assertEqual(response.data['order']['status'], 'draft')

        approve_record(pending_approval_for(order), self.admin)
        order.refresh_from_db()
        self.assertEqual(order.status, SalesOrder.Status.CONFIRMED)

    def test_send_quotation_api_returns_202(self):
        flow = self.make_flow()
        self.make_policy('quotation', flow)
        quotation = self.make_quotation()
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f'Token {self.admin_token.key}')
        response = client.put(f'/api/sales/quotations/{quotation.id}/send/')
        self.assertEqual(response.status_code, 202, response.data)
        self.assertEqual(response.data['quotation']['status'], 'draft')

    def test_discount_condition_matcher(self):
        self.assertTrue(match_condition({'discount_gte': 10}, {'discount_percent': '10'}))
        self.assertFalse(match_condition({'discount_gt': 10}, {'discount_percent': '10'}))
        self.assertFalse(match_condition({'discount_gte': 11}, {'discount_percent': '10'}))
