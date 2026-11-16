"""M4-2 项目 + 工时费用：项目树 / 领料出库与成本归集 / 工时费用转应付 / 过账。"""
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from accounting.models import Fact, SchemaDefaultAccount
from accounting.services import ensure_year_periods
from common_doc.doc_status import DocAction, DocStatus, Posted
from common_doc.engine import apply_action
from finance.models import Payable
from partners.models import BusinessPartner
from products.models import Product
from products.services import ensure_default_sku
from warehouse.models import Warehouse
from warehouse.services import record_movement, stock_summary

from . import services
from .models import (
    ExpenseType,
    Project,
    ProjectIssue,
    ProjectPhase,
    TimeExpense,
)
from .posting import post_project_issue, post_time_expense

User = get_user_model()
TODAY = timezone.localdate()


def _make_sku(product, price='10.00'):
    return ensure_default_sku(product, price=price)


class ProjectBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_superuser('pjt_admin', 'pjt@test.com', 'pwd12345')
        cls.admin_token = Token.objects.create(user=cls.admin)
        cls.plain = User.objects.create_user('pjt_user', 'pjt2@test.com', 'pwd12345')
        cls.plain_token = Token.objects.create(user=cls.plain)
        cls.warehouse = Warehouse.objects.create(name='项目仓', code='PJT-WH', is_default=True)

        cls.product = Product.objects.create(
            title='项目物料', slug='pjt-mat', content='', status='published',
        )
        cls.sku = _make_sku(cls.product)
        cls.sku.cost = Decimal('5.00')
        cls.sku.save(update_fields=['cost'])
        record_movement(
            sku=cls.sku, warehouse=cls.warehouse, biz_type='purchase_in',
            quantity=20, unit_cost=Decimal('5.00'), operator=cls.admin, remark='项目备料',
        )

        cls.customer = BusinessPartner.objects.create(
            name='项目客户', type=BusinessPartner.Type.CUSTOMER,
        )
        cls.expense_type = ExpenseType.objects.create(
            code='LABOR', name='实施工时', unit=ExpenseType.Unit.HOUR,
            default_rate=Decimal('100.00'),
        )
        ensure_year_periods(TODAY.year)

    def make_project(self, **kwargs):
        defaults = dict(
            name='实施项目', partner=self.customer,
            project_type=Project.Type.FIXED_PRICE, operator=self.admin,
            start_date=TODAY, end_date=TODAY + timedelta(days=30),
            contract_amount=Decimal('1000.00'),
        )
        defaults.update(kwargs)
        project = services.create_project(**defaults)
        services.activate_project(project)
        project.refresh_from_db()
        return project

    def api(self, token=None):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f'Token {(token or self.admin_token).key}')
        return client


class ProjectTreeTests(ProjectBase):
    def test_create_project_number_and_totals(self):
        project = self.make_project()
        self.assertTrue(project.code.startswith('PJ'))
        self.assertEqual(project.status, Project.Status.ACTIVE)
        self.assertEqual(project.contract_amount, Decimal('1000.00'))
        self.assertEqual(project.total_cost(), Decimal('0.00'))
        self.assertEqual(project.margin(), Decimal('1000.00'))

    def test_phase_task_line_tree(self):
        project = self.make_project()
        phase = services.add_phase(
            project, name='蓝图', sequence=1, planned_start=TODAY,
            planned_end=TODAY + timedelta(days=5),
        )
        task = services.add_task(
            phase, name='需求调研', assignee=self.admin, planned_hours=Decimal('8'),
        )
        line = services.add_project_line(
            project, name='实施预算', phase=phase, task=task,
            planned_amount=Decimal('600.00'),
        )
        self.assertEqual(phase.tasks.count(), 1)
        self.assertEqual(task.project.pk, project.pk)
        self.assertEqual(line.phase_id, phase.pk)
        self.assertEqual(project.phases.count(), 1)

    def test_duplicate_phase_name_rejected(self):
        project = self.make_project()
        services.add_phase(project, name='施工')
        with self.assertRaisesMessage(ValueError, '阶段名称已存在'):
            services.add_phase(project, name='施工')
        other = services.add_phase(project, name='验收')
        with self.assertRaisesMessage(ValueError, '阶段名称已存在'):
            services.update_phase(other, name='施工')

    def test_project_guards(self):
        project = self.make_project()
        services.complete_project(project)
        project.refresh_from_db()
        self.assertEqual(project.status, Project.Status.COMPLETED)
        with self.assertRaisesMessage(ValueError, '已完成/已取消的项目不能编辑'):
            services.update_project(project, name='改名')
        with self.assertRaisesMessage(ValueError, '已完成的项目不能取消'):
            services.cancel_project(project)

    def test_open_documents_block_completion(self):
        project = self.make_project()
        services.create_project_issue(
            project=project, warehouse=self.warehouse, doc_date=TODAY,
            lines=[{'sku': self.sku, 'quantity': 1}], operator=self.admin,
        )
        with self.assertRaisesMessage(ValueError, '存在未完成的领料/工时费用单'):
            services.complete_project(project)

    def test_phase_with_tasks_cannot_delete(self):
        project = self.make_project()
        phase = services.add_phase(project, name='阶段一')
        services.add_task(phase, name='任务一')
        with self.assertRaisesMessage(ValueError, '阶段下存在任务'):
            services.delete_phase(phase)


class ProjectIssueTests(ProjectBase):
    def test_complete_issue_stock_cost_and_posting(self):
        project = self.make_project()
        phase = services.add_phase(project, name='施工')
        issue = services.create_project_issue(
            project=project, warehouse=self.warehouse, doc_date=TODAY,
            phase=phase,
            lines=[
                {'sku': self.sku, 'quantity': 2},
                {'sku': self.sku, 'quantity': 1, 'description': '补充'},
            ],
            description='项目领料', operator=self.admin,
        )
        self.assertTrue(issue.doc_no.startswith('PJI'))
        self.assertEqual(issue.lines.count(), 2)

        issue = apply_action(issue, DocAction.COMPLETE, operator=self.admin)
        issue.refresh_from_db()
        self.assertEqual(issue.doc_status, DocStatus.COMPLETED)
        self.assertEqual(issue.posted, Posted.POSTED)
        self.assertEqual(issue.total_cost, Decimal('15.00'))
        quantity, _ = stock_summary(self.sku, self.warehouse)
        self.assertEqual(quantity, 17)

        fact = Fact.objects.get(doc_type='project_issue', doc_id=issue.pk,
                                kind=Fact.Kind.ORIGINAL)
        self.assertTrue(fact.lines.exists())
        debit = sum(line.amount_acct_dr for line in fact.lines.all())
        credit = sum(line.amount_acct_cr for line in fact.lines.all())
        self.assertEqual(debit, Decimal('15.00'))
        self.assertEqual(credit, Decimal('15.00'))
        cost_account = SchemaDefaultAccount.objects.get(
            schema=fact.schema, key='project_cost').account
        self.assertEqual(
            sum(line.amount_acct_dr for line in fact.lines.filter(account=cost_account)),
            Decimal('15.00'),
        )
        self.assertEqual(project.material_cost(), 15)

    def test_issue_insufficient_stock_rolls_back(self):
        project = self.make_project()
        issue = services.create_project_issue(
            project=project, warehouse=self.warehouse, doc_date=TODAY,
            lines=[{'sku': self.sku, 'quantity': 999}], operator=self.admin,
        )
        with self.assertRaisesMessage(ValueError, '库存不足'):
            apply_action(issue, DocAction.COMPLETE, operator=self.admin)
        issue.refresh_from_db()
        self.assertEqual(issue.doc_status, DocStatus.DRAFTED)
        quantity, _ = stock_summary(self.sku, self.warehouse)
        self.assertEqual(quantity, 20)
        self.assertFalse(Fact.objects.filter(doc_type='project_issue', doc_id=issue.pk).exists())

    def test_reverse_issue_returns_stock_and_reversal_fact(self):
        project = self.make_project()
        issue = services.create_project_issue(
            project=project, warehouse=self.warehouse, doc_date=TODAY,
            lines=[{'sku': self.sku, 'quantity': 4}], operator=self.admin,
        )
        issue = apply_action(issue, DocAction.COMPLETE, operator=self.admin)
        issue = apply_action(issue, DocAction.VOID, operator=self.admin)
        issue.refresh_from_db()
        self.assertEqual(issue.doc_status, DocStatus.REVERSED)
        quantity, _ = stock_summary(self.sku, self.warehouse)
        self.assertEqual(quantity, 20)
        self.assertEqual(issue.total_cost, Decimal('0.00'))
        self.assertEqual(project.material_cost(), 0)
        reversal = Fact.objects.get(doc_type='project_issue', doc_id=issue.pk,
                                    kind=Fact.Kind.REVERSAL)
        self.assertEqual(
            sum(line.amount_acct_dr for line in reversal.lines.all()),
            Decimal('20.00'),
        )

    def test_inactive_project_rejects_issue(self):
        project = self.make_project()
        services.cancel_project(project)
        project.refresh_from_db()
        with self.assertRaisesMessage(ValueError, '仅进行中的项目可以领料'):
            services.create_project_issue(
                project=project, warehouse=self.warehouse, doc_date=TODAY,
                lines=[{'sku': self.sku, 'quantity': 1}], operator=self.admin,
            )


class TimeExpenseTests(ProjectBase):
    def test_complete_time_expense_creates_payable_and_posts(self):
        project = self.make_project()
        doc = services.create_time_expense(
            employee=self.admin, project=project, doc_date=TODAY,
            lines=[
                {'expense_type': self.expense_type, 'hours': Decimal('4'),
                 'work_date': TODAY},
                {'expense_type': self.expense_type, 'hours': Decimal('2'),
                 'amount': Decimal('50.00'), 'work_date': TODAY},
            ],
            description='现场实施', operator=self.admin,
        )
        self.assertTrue(doc.doc_no.startswith('TE'))
        self.assertEqual(doc.total_hours, Decimal('6'))
        self.assertEqual(doc.total_amount, Decimal('450.00'))

        doc = apply_action(doc, DocAction.COMPLETE, operator=self.admin)
        doc.refresh_from_db()
        self.assertEqual(doc.doc_status, DocStatus.COMPLETED)
        self.assertIsNotNone(doc.payable_id)
        payable = Payable.objects.get(pk=doc.payable_id)
        self.assertEqual(payable.amount, Decimal('450.00'))
        self.assertEqual(payable.partner.type, BusinessPartner.Type.EMPLOYEE)
        self.assertEqual(doc.posted, Posted.POSTED)

        fact = Fact.objects.get(doc_type='time_expense', doc_id=doc.pk,
                                kind=Fact.Kind.ORIGINAL)
        payable_account = SchemaDefaultAccount.objects.get(
            schema=fact.schema, key='payable').account
        cost_account = SchemaDefaultAccount.objects.get(
            schema=fact.schema, key='project_cost').account
        self.assertEqual(
            sum(line.amount_acct_dr for line in fact.lines.filter(account=cost_account)),
            Decimal('450.00'),
        )
        self.assertEqual(
            sum(line.amount_acct_cr for line in fact.lines.filter(account=payable_account)),
            Decimal('450.00'),
        )
        self.assertEqual(project.labor_cost(), Decimal('450.00'))
        self.assertEqual(project.total_cost(), Decimal('450.00'))

    def test_reverse_time_expense_deletes_unpaid_payable(self):
        project = self.make_project()
        doc = services.create_time_expense(
            employee=self.admin, project=project, doc_date=TODAY,
            lines=[{'expense_type': self.expense_type, 'hours': Decimal('1')}],
            operator=self.admin,
        )
        doc = apply_action(doc, DocAction.COMPLETE, operator=self.admin)
        payable_id = doc.payable_id
        doc = apply_action(doc, DocAction.VOID, operator=self.admin)
        doc.refresh_from_db()
        self.assertEqual(doc.doc_status, DocStatus.REVERSED)
        self.assertIsNone(doc.payable_id)
        self.assertFalse(Payable.objects.filter(pk=payable_id).exists())
        self.assertTrue(Fact.objects.filter(
            doc_type='time_expense', doc_id=doc.pk, kind=Fact.Kind.REVERSAL).exists())

    def test_reverse_blocked_when_payable_paid(self):
        project = self.make_project()
        doc = services.create_time_expense(
            employee=self.admin, project=project, doc_date=TODAY,
            lines=[{'expense_type': self.expense_type, 'hours': Decimal('1')}],
            operator=self.admin,
        )
        doc = apply_action(doc, DocAction.COMPLETE, operator=self.admin)
        payable = doc.payable
        payable.paid_amount = Decimal('10.00')
        payable.save(update_fields=['paid_amount'])
        with self.assertRaisesMessage(ValueError, '已发生付款'):
            apply_action(doc, DocAction.VOID, operator=self.admin)
        doc.refresh_from_db()
        self.assertEqual(doc.doc_status, DocStatus.COMPLETED)

    def test_empty_or_zero_lines_rejected(self):
        project = self.make_project()
        with self.assertRaisesMessage(ValueError, '至少需要一行明细'):
            services.create_time_expense(
                employee=self.admin, project=project, doc_date=TODAY,
                lines=[], operator=self.admin,
            )
        with self.assertRaisesMessage(ValueError, '工时或金额必须大于 0'):
            services.create_time_expense(
                employee=self.admin, project=project, doc_date=TODAY,
                lines=[{'expense_type': self.expense_type, 'hours': 0}],
                operator=self.admin,
            )


class ProjectSummaryTests(ProjectBase):
    def test_summary_combines_material_and_labor(self):
        project = self.make_project()
        issue = services.create_project_issue(
            project=project, warehouse=self.warehouse, doc_date=TODAY,
            lines=[{'sku': self.sku, 'quantity': 2}], operator=self.admin,
        )
        apply_action(issue, DocAction.COMPLETE, operator=self.admin)
        doc = services.create_time_expense(
            employee=self.admin, project=project, doc_date=TODAY,
            lines=[{'expense_type': self.expense_type, 'hours': Decimal('3')}],
            operator=self.admin,
        )
        apply_action(doc, DocAction.COMPLETE, operator=self.admin)
        summary = services.project_cost_summary(project)
        self.assertEqual(summary['material_cost'], Decimal('10.00'))
        self.assertEqual(summary['labor_cost'], Decimal('300.00'))
        self.assertEqual(summary['total_cost'], Decimal('310.00'))
        self.assertEqual(summary['margin'], Decimal('690.00'))
        self.assertEqual(summary['issue_count'], 1)
        self.assertEqual(summary['time_expense_count'], 1)


class ProjectApiTests(ProjectBase):
    def test_anonymous_and_plain_user_denied(self):
        client = APIClient()
        self.assertEqual(client.get('/api/project/projects/').status_code, 401)
        plain = self.api(self.plain_token)
        self.assertEqual(plain.get('/api/project/projects/').status_code, 403)

    def test_project_issue_time_expense_api_chain(self):
        client = self.api()
        created = client.post('/api/project/projects/create/', {
            'name': '接口项目', 'partner_id': self.customer.pk,
            'project_type': 'fixed_price', 'contract_amount': '800.00',
            'start_date': str(TODAY),
        }, format='json')
        self.assertEqual(created.status_code, 201)
        project_id = created.data['id']
        self.assertTrue(created.data['code'].startswith('PJ'))

        activated = client.post(f'/api/project/projects/{project_id}/activate/')
        self.assertEqual(activated.status_code, 200)
        self.assertEqual(activated.data['status'], 'active')

        phase = client.post(f'/api/project/projects/{project_id}/phases/', {
            'name': '阶段A', 'sequence': 1,
        }, format='json')
        self.assertEqual(phase.status_code, 201)

        issue = client.post('/api/project/issues/create/', {
            'project_id': project_id, 'warehouse_id': self.warehouse.pk,
            'doc_date': str(TODAY),
            'lines': [{'sku_id': self.sku.pk, 'quantity': 2}],
        }, format='json')
        self.assertEqual(issue.status_code, 201)
        issue_id = issue.data['id']
        done = client.post(f'/api/project/issues/{issue_id}/complete/')
        self.assertEqual(done.status_code, 200)
        self.assertEqual(done.data['doc_status'], DocStatus.COMPLETED)
        self.assertEqual(done.data['posted'], Posted.POSTED)

        expense = client.post('/api/project/time-expenses/create/', {
            'project_id': project_id, 'employee_id': self.admin.pk,
            'doc_date': str(TODAY),
            'lines': [{
                'expense_type_id': self.expense_type.pk, 'hours': '2',
                'work_date': str(TODAY),
            }],
        }, format='json')
        self.assertEqual(expense.status_code, 201)
        expense_id = expense.data['id']
        self.assertEqual(expense.data['total_amount'], '200.00')
        done = client.post(f'/api/project/time-expenses/{expense_id}/complete/')
        self.assertEqual(done.status_code, 200)
        self.assertEqual(done.data['posted'], Posted.POSTED)
        self.assertTrue(done.data['payable_code'].startswith('AP'))

        summary = client.get(f'/api/project/projects/{project_id}/summary/')
        self.assertEqual(summary.status_code, 200)
        self.assertEqual(summary.data['material_cost'], '10.00')
        self.assertEqual(summary.data['labor_cost'], '200.00')
        self.assertEqual(summary.data['total_cost'], '210.00')

        completed = client.post(f'/api/project/projects/{project_id}/complete/')
        self.assertEqual(completed.status_code, 200)
        self.assertEqual(completed.data['status'], 'completed')

    def test_expense_type_manage(self):
        client = self.api()
        created = client.post('/api/project/expense-types/create/', {
            'code': 'TRAVEL', 'name': '差旅', 'unit': 'day', 'default_rate': '800.00',
        }, format='json')
        self.assertEqual(created.status_code, 201)
        listing = client.get('/api/project/expense-types/?q=TRAVEL')
        self.assertEqual(listing.data['count'], 1)
        updated = client.put(
            f'/api/project/expense-types/{created.data["id"]}/update/',
            {'default_rate': '900.00'}, format='json')
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.data['default_rate'], '900.00')
