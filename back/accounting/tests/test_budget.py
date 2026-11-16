"""预算与预算控制（spec §5.8）：执行口径、预警留痕、拦截过账。"""
from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from accounting import budget as budget_service
from accounting import services
from accounting.models import Account, AcctSchema, Budget, BudgetAlert, BudgetLine, Fact, Journal, JournalLine
from common_doc.doc_status import DocAction, DocStatus
from common_doc.engine import apply_action
from common_doc.exceptions import DocActionError
from core.services import next_number

User = get_user_model()

DOC_DATE = date(2035, 3, 10)


class BudgetTestBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.schema = AcctSchema.objects.get(name='主账套')
        cls.bank = Account.objects.get(code='1002')
        cls.expense = Account.objects.get(code='6602')
        cls.admin = User.objects.create_superuser('budget_admin', 'budget@test.com', 'pwd12345')
        cls.admin_token = Token.objects.create(user=cls.admin)
        cls.plain = User.objects.create_user('budget_plain', 'bplain@test.com', 'pwd12345')
        cls.plain_token = Token.objects.create(user=cls.plain)
        services.ensure_year_periods(2035)

    def setUp(self):
        self.budget = Budget.objects.create(
            code='BUD-2035', name='费用预算', schema=self.schema, year=2035,
            control_mode=Budget.Control.WARN, status=Budget.Status.ACTIVE,
        )
        BudgetLine.objects.create(
            budget=self.budget, account=self.expense, period_no=3, amount=Decimal('100.00'),
        )

    def make_journal(self, amount=Decimal('120.00'), doc_date=DOC_DATE):
        journal = Journal.objects.create(
            doc_no=next_number('journal'), doc_date=doc_date, schema=self.schema,
            currency=self.schema.currency, conversion_rate=1,
        )
        JournalLine.objects.bulk_create([
            JournalLine(journal=journal, line_no=1, account=self.expense, debit=amount),
            JournalLine(journal=journal, line_no=2, account=self.bank, credit=amount),
        ])
        return journal

    def auth(self, token=None):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f'Token {(token or self.admin_token).key}')
        return client


class BudgetServiceTest(BudgetTestBase):
    def test_post_within_budget_creates_no_alert(self):
        journal = self.make_journal(Decimal('60.00'))
        apply_action(journal, DocAction.COMPLETE, operator=self.admin)
        self.assertEqual(BudgetAlert.objects.count(), 0)
        execution = budget_service.execution(self.budget)
        self.assertEqual(execution['totals']['actual'], '60.00')
        self.assertEqual(execution['rows'][0]['available'], '40.00')
        self.assertFalse(execution['rows'][0]['exceeded'])

    def test_warn_mode_posts_and_records_alert(self):
        journal = self.make_journal(Decimal('120.00'))
        result = apply_action(journal, DocAction.COMPLETE, operator=self.admin)
        self.assertEqual(result.doc_status, DocStatus.COMPLETED)
        self.assertTrue(Fact.objects.filter(doc_type='journal', doc_id=journal.pk).exists())
        self.assertEqual(BudgetAlert.objects.count(), 1)
        alert = BudgetAlert.objects.get()
        self.assertEqual(alert.over_amount, Decimal('20.00'))
        self.assertEqual(alert.document_amount, Decimal('120.00'))
        self.assertEqual(alert.account_id, self.expense.pk)
        execution = budget_service.execution(self.budget)
        self.assertEqual(execution['rows'][0]['over'], '20.00')
        self.assertTrue(execution['rows'][0]['exceeded'])

    def test_block_mode_rejects_before_posting(self):
        self.budget.control_mode = Budget.Control.BLOCK
        self.budget.save(update_fields=['control_mode'])
        journal = self.make_journal(Decimal('120.00'))
        with self.assertRaises(DocActionError) as ctx:
            apply_action(journal, DocAction.COMPLETE, operator=self.admin)
        self.assertIn('预算超支', str(ctx.exception))
        journal.refresh_from_db()
        self.assertEqual(journal.doc_status, DocStatus.DRAFTED)
        self.assertFalse(Fact.objects.filter(doc_type='journal', doc_id=journal.pk).exists())
        self.assertEqual(BudgetAlert.objects.count(), 0)

    def test_off_mode_allows_and_does_not_alert(self):
        self.budget.control_mode = Budget.Control.OFF
        self.budget.save(update_fields=['control_mode'])
        journal = self.make_journal(Decimal('120.00'))
        apply_action(journal, DocAction.COMPLETE, operator=self.admin)
        self.assertEqual(BudgetAlert.objects.count(), 0)

    def test_closing_entries_do_not_trigger_budget(self):
        journal = self.make_journal(Decimal('120.00'))
        apply_action(journal, DocAction.COMPLETE, operator=self.admin)
        from accounting import closing

        result = closing.close_period_with_checks(
            services.period_for_date(DOC_DATE), operator=self.admin,
        )
        self.assertTrue(result['balanced'])
        # 结账分录以 [结转] 开头，跳过预算校验；执行额仍按实际发生计
        execution = budget_service.execution(self.budget)
        self.assertEqual(execution['rows'][0]['actual'], '120.00')

    def test_draft_journal_counts_as_commitment(self):
        draft = self.make_journal(Decimal('90.00'))
        execution = budget_service.execution(self.budget)
        self.assertEqual(execution['rows'][0]['committed'], '90.00')
        with self.assertRaises(DocActionError):
            self.budget.control_mode = Budget.Control.BLOCK
            self.budget.save(update_fields=['control_mode'])
            journal = self.make_journal(Decimal('30.00'))
            apply_action(journal, DocAction.COMPLETE, operator=self.admin)
        draft.refresh_from_db()
        self.assertEqual(draft.doc_status, DocStatus.DRAFTED)


class BudgetApiTest(BudgetTestBase):
    def test_permissions_and_crud(self):
        list_url = '/api/accounting/budgets/'
        self.assertEqual(APIClient().get(list_url).status_code, 401)
        self.assertEqual(self.auth(self.plain_token).get(list_url).status_code, 403)

        admin = self.auth()
        res = admin.post('/api/accounting/budgets/create/', {
            'code': 'BUD-API', 'name': '接口预算', 'year': 2035,
            'control_mode': 'warn',
            'lines': [
                {'account': self.expense.pk, 'period_no': 4, 'amount': '50.00'},
            ],
        }, format='json')
        self.assertEqual(res.status_code, 201, res.data)
        budget_id = res.data['id']
        self.assertEqual(len(res.data['lines']), 1)
        res = admin.get(f'/api/accounting/budgets/{budget_id}/execution/')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['rows'][0]['budget'], '50.00')

        res = admin.post(
            f'/api/accounting/budgets/{budget_id}/action/', {'action': 'activate'}, format='json',
        )
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['status'], Budget.Status.ACTIVE)

        res = admin.delete(f'/api/accounting/budgets/{budget_id}/')
        self.assertEqual(res.status_code, 400)

    def test_journal_action_blocked_by_budget(self):
        self.budget.control_mode = Budget.Control.BLOCK
        self.budget.save(update_fields=['control_mode'])
        journal = self.make_journal(Decimal('120.00'))
        res = self.auth().post(
            f'/api/accounting/journals/{journal.pk}/action/', {'action': 'complete'}, format='json',
        )
        self.assertEqual(res.status_code, 400, res.data)
        self.assertIn('预算超支', str(res.data))
        journal.refresh_from_db()
        self.assertEqual(journal.doc_status, DocStatus.DRAFTED)
