"""§8.12 新单据接入审批策略：common_doc 单据、CRM 合同、拍卖场次。

覆盖：策略命中后 complete/start 转审批中 → 通过落完成/生效；驳回落未通过；
全自动审批流不重复过账；取消单据终止待审批任务。
"""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from accounting.models import Fact
from accounting.services import ensure_year_periods
from asset import services as asset_services
from asset.models import Asset, DepreciationRun
from auction import services as auction_services
from auction.models import AuctionTopic
from common_doc.doc_status import DocStatus, Posted
from crm import services as crm_services
from crm.models import CRMContract
from hr import services as hr_services
from hr.models import Payroll, PayrollLine
from partners.models import BusinessPartner
from project.models import ProjectIssue, TimeExpense

from . import services
from .models import ApprovalFlow, ApprovalNode, ApprovalPolicy

User = get_user_model()
TODAY = timezone.localdate()
PERIOD = TODAY.strftime('%Y%m')

NEW_DOC_TYPES = (
    'asset_depreciation', 'asset_retirement', 'payroll',
    'project_issue', 'time_expense', 'crm_contract', 'auction_topic',
)


class DocApprovalBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_superuser('da_admin', 'da@test.com', 'pwd12345')
        cls.approver = User.objects.create_user('da_approver', 'db@test.com', 'pwd12345')
        cls.employee = User.objects.create_user('da_employee', 'de@test.com', 'pwd12345')
        ensure_year_periods(TODAY.year)
        cls.flow = ApprovalFlow.objects.create(name='单据审批流')
        ApprovalNode.objects.create(
            flow=cls.flow, name='负责人审批', order=1, node_type='user',
            user_id=cls.approver.id,
        )

    def policy(self, doc_type, condition=None, priority=1):
        return ApprovalPolicy.objects.create(
            name=f'{doc_type} 策略', doc_type=doc_type, condition=condition,
            flow=self.flow, priority=priority,
        )

    def make_asset(self):
        return asset_services.create_asset(
            name='测试服务器', cost=Decimal('1200'), useful_life_months=12,
            operator=self.admin, activate=True,
        )


class ApprovalChoicesTests(DocApprovalBase):
    def test_new_doc_types_in_policy_choices(self):
        choices = dict(ApprovalPolicy.DOC_TYPE_CHOICES)
        for doc_type in NEW_DOC_TYPES:
            self.assertIn(doc_type, choices)

    def test_document_models_expose_approval_context(self):
        self.assertEqual(DepreciationRun.approval_doc_type, 'asset_depreciation')
        run = DepreciationRun(
            code='DEP-CTX', period=PERIOD, doc_date=TODAY,
            total_amount=Decimal('123.45'),
        )
        self.assertEqual(run.approval_context(), {'amount': '123.45', 'period': PERIOD})

        issue = ProjectIssue(doc_no='PI-CTX', project_id=7, total_cost=Decimal('88.00'))
        self.assertEqual(issue.approval_context(), {'amount': '88.00', 'project_id': 7})

        expense = TimeExpense(doc_no='TE-CTX', project_id=8, total_amount=Decimal('66.00'))
        self.assertEqual(expense.approval_context(), {'amount': '66.00', 'project_id': 8})

        payroll = Payroll(code='PAY-CTX', period=PERIOD, doc_date=TODAY, total_net=Decimal('900'))
        self.assertEqual(payroll.approval_context(), {'amount': '900', 'period': PERIOD})


class AssetApprovalTests(DocApprovalBase):
    def test_depreciation_complete_waits_for_approval(self):
        self.policy('asset_depreciation')
        asset = self.make_asset()
        run = asset_services.create_depreciation_run(PERIOD, operator=self.admin)

        run = asset_services.complete_depreciation_run(run, operator=self.admin)
        run.refresh_from_db()
        asset.refresh_from_db()
        self.assertEqual(run.doc_status, DocStatus.IN_PROGRESS)
        self.assertEqual(run.posted, Posted.NOT_POSTED)
        self.assertEqual(asset.accumulated_depreciation, Decimal('0'))

        record = services.pending_approval_for(run)
        self.assertIsNotNone(record)
        self.assertEqual(record.doc_type, 'asset_depreciation')
        services.approve_record(record, self.approver)

        run.refresh_from_db()
        asset.refresh_from_db()
        self.assertEqual(run.doc_status, DocStatus.COMPLETED)
        self.assertEqual(run.posted, Posted.POSTED)
        self.assertEqual(asset.accumulated_depreciation, Decimal('100.00'))
        self.assertEqual(Fact.objects.filter(
            doc_type='asset_depreciation', doc_id=run.pk,
            kind=Fact.Kind.ORIGINAL).count(), 1)

    def test_retirement_approval_and_rejection(self):
        self.policy('asset_retirement')
        asset = self.make_asset()
        retirement = asset_services.create_retirement(
            asset, proceeds=Decimal('500'), operator=self.admin)
        retirement = asset_services.complete_retirement(retirement, operator=self.admin)
        retirement.refresh_from_db()
        self.assertEqual(retirement.doc_status, DocStatus.IN_PROGRESS)

        record = services.pending_approval_for(retirement)
        services.reject_record(record, self.approver, comment='暂不处置')
        retirement.refresh_from_db()
        asset.refresh_from_db()
        self.assertEqual(retirement.doc_status, DocStatus.NOT_APPROVED)
        self.assertEqual(asset.status, Asset.Status.IN_SERVICE)
        self.assertFalse(Fact.objects.filter(
            doc_type='asset_retirement', doc_id=retirement.pk).exists())

    def test_retirement_approve_retires_asset_and_posts_once(self):
        self.policy('asset_retirement')
        asset = self.make_asset()
        retirement = asset_services.create_retirement(
            asset, proceeds=Decimal('500'), operator=self.admin)
        retirement = asset_services.complete_retirement(retirement, operator=self.admin)
        record = services.pending_approval_for(retirement)
        services.approve_record(record, self.approver)

        retirement.refresh_from_db()
        asset.refresh_from_db()
        self.assertEqual(retirement.doc_status, DocStatus.COMPLETED)
        self.assertEqual(retirement.posted, Posted.POSTED)
        self.assertEqual(asset.status, Asset.Status.RETIRED)
        self.assertEqual(Fact.objects.filter(
            doc_type='asset_retirement', doc_id=retirement.pk,
            kind=Fact.Kind.ORIGINAL).count(), 1)

    def test_auto_flow_posts_only_once(self):
        auto_flow = ApprovalFlow.objects.create(name='全自动审批流')
        ApprovalNode.objects.create(
            flow=auto_flow, name='自动通过', order=1, node_type='auto')
        ApprovalPolicy.objects.create(
            name='资产处置自动审批', doc_type='asset_retirement', flow=auto_flow,
            priority=0,
        )
        asset = self.make_asset()
        retirement = asset_services.create_retirement(
            asset, proceeds=Decimal('300'), operator=self.admin)
        retirement = asset_services.complete_retirement(retirement, operator=self.admin)

        retirement.refresh_from_db()
        asset.refresh_from_db()
        self.assertEqual(retirement.doc_status, DocStatus.COMPLETED)
        self.assertEqual(retirement.posted, Posted.POSTED)
        self.assertEqual(asset.status, Asset.Status.RETIRED)
        self.assertEqual(Fact.objects.filter(
            doc_type='asset_retirement', doc_id=retirement.pk,
            kind=Fact.Kind.ORIGINAL).count(), 1)


class PayrollApprovalTests(DocApprovalBase):
    def make_payroll(self):
        payroll = Payroll.objects.create(
            code='PAY-APPROVAL-1', period=PERIOD, doc_date=TODAY,
            total_gross=Decimal('8000'), total_net=Decimal('8000'),
            line_count=1, created_by=self.admin,
        )
        PayrollLine.objects.create(
            payroll=payroll, line_no=1, employee=self.employee,
            base_salary=Decimal('8000'), gross=Decimal('8000'),
            net_pay=Decimal('8000'),
        )
        return payroll

    def test_payroll_complete_requires_approval(self):
        self.policy('payroll')
        payroll = self.make_payroll()

        payroll = hr_services.complete_payroll(payroll, operator=self.admin)
        payroll.refresh_from_db()
        self.assertEqual(payroll.doc_status, DocStatus.IN_PROGRESS)
        self.assertIsNone(payroll.completed_at)

        record = services.pending_approval_for(payroll)
        self.assertEqual(record.doc_type, 'payroll')
        services.approve_record(record, self.approver)

        payroll.refresh_from_db()
        self.assertEqual(payroll.doc_status, DocStatus.COMPLETED)
        self.assertEqual(payroll.posted, Posted.POSTED)
        self.assertIsNotNone(payroll.completed_at)
        self.assertEqual(payroll.lines.exclude(payable__isnull=False).count(), 0)


class CRMContractApprovalTests(DocApprovalBase):
    def setUp(self):
        self.partner = BusinessPartner.objects.create(
            type=BusinessPartner.Type.CUSTOMER, name='合同审批客户')

    def test_signed_contract_waits_for_approval_then_activates(self):
        self.policy('crm_contract')
        contract = crm_services.create_contract(
            name='年度框架合同', partner=self.partner, amount=Decimal('5000'),
            signed_at=TODAY, operator=self.admin,
        )
        self.assertEqual(contract.status, CRMContract.Status.DRAFT)
        record = services.pending_approval_for(contract)
        self.assertIsNotNone(record)
        self.assertEqual(record.doc_type, 'crm_contract')

        services.approve_record(record, self.approver)
        contract.refresh_from_db()
        self.assertEqual(contract.status, CRMContract.Status.ACTIVE)

    def test_activate_via_update_and_reject_keeps_draft(self):
        self.policy('crm_contract')
        contract = crm_services.create_contract(
            name='补充协议', partner=self.partner, amount=Decimal('800'),
            operator=self.admin,
        )
        self.assertEqual(contract.status, CRMContract.Status.DRAFT)

        contract = crm_services.update_contract(
            contract, status=CRMContract.Status.ACTIVE, operator=self.admin)
        self.assertEqual(contract.status, CRMContract.Status.DRAFT)
        record = services.pending_approval_for(contract)
        self.assertIsNotNone(record)

        services.reject_record(record, self.approver, comment='条款需修改')
        contract.refresh_from_db()
        self.assertEqual(contract.status, CRMContract.Status.DRAFT)
        self.assertIn('审批驳回', contract.note)

    def test_cancel_contract_terminates_pending_approval(self):
        self.policy('crm_contract')
        contract = crm_services.create_contract(
            name='终止测试合同', partner=self.partner, amount=Decimal('100'),
            operator=self.admin,
        )
        crm_services.update_contract(
            contract, status=CRMContract.Status.ACTIVE, operator=self.admin)
        record = services.pending_approval_for(contract)

        crm_services.update_contract(
            contract, status=CRMContract.Status.CANCELLED, operator=self.admin)
        record.refresh_from_db()
        self.assertEqual(record.status, 'cancelled')


class AuctionTopicApprovalTests(DocApprovalBase):
    def make_topic(self):
        topic = auction_services.create_topic(
            name='钢材拍卖', deposit=100, min_increment=10, operator=self.admin)
        auction_services.create_offer(
            topic, name='螺纹钢 10 吨', quantity=10, start_price=100)
        return topic

    def test_start_topic_waits_for_approval_then_activates(self):
        self.policy('auction_topic')
        topic = self.make_topic()

        topic = auction_services.start_topic(topic, operator=self.admin)
        topic.refresh_from_db()
        self.assertEqual(topic.status, AuctionTopic.Status.DRAFT)
        record = services.pending_approval_for(topic)
        self.assertIsNotNone(record)
        self.assertEqual(record.doc_type, 'auction_topic')

        services.approve_record(record, self.approver)
        topic.refresh_from_db()
        self.assertEqual(topic.status, AuctionTopic.Status.ACTIVE)
        self.assertIsNotNone(topic.starts_at)
        self.assertIsNotNone(topic.ends_at)

    def test_rejected_start_keeps_draft(self):
        self.policy('auction_topic')
        topic = self.make_topic()
        auction_services.start_topic(topic, operator=self.admin)
        record = services.pending_approval_for(topic)

        services.reject_record(record, self.approver, comment='起拍价待核')
        topic.refresh_from_db()
        self.assertEqual(topic.status, AuctionTopic.Status.DRAFT)

    def test_cancel_topic_terminates_pending_approval(self):
        self.policy('auction_topic')
        topic = self.make_topic()
        auction_services.start_topic(topic, operator=self.admin)
        record = services.pending_approval_for(topic)

        auction_services.cancel_topic(topic, reason='取消')
        record.refresh_from_db()
        self.assertEqual(record.status, 'cancelled')
