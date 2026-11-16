"""费用分摊（spec §5.8）：比例校验、尾差处理、幂等重执行与撤销。"""
from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from accounting import distribution as distribution_service
from accounting import services
from accounting.models import Account, AcctSchema, Distribution, DistributionLine, Fact, Journal
from common_doc.doc_status import DocStatus

User = get_user_model()

DOC_DATE = date(2035, 4, 20)


class DistributionTestBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.schema = AcctSchema.objects.get(name='主账套')
        cls.expense = Account.objects.get(code='6602')
        cls.rnd = Account.objects.get(code='6603')
        cls.admin = User.objects.create_superuser('dis_admin', 'dis@test.com', 'pwd12345')
        cls.admin_token = Token.objects.create(user=cls.admin)
        cls.plain = User.objects.create_user('dis_plain', 'dplain@test.com', 'pwd12345')
        cls.plain_token = Token.objects.create(user=cls.plain)
        services.ensure_year_periods(2035)

    def make_distribution(self, total='1000.00', rows=None):
        distribution = Distribution.objects.create(
            code='DIST-TEST',
            name='部门费用分摊', schema=self.schema, doc_date=DOC_DATE,
            source_account=self.expense, total_amount=Decimal(total),
        )
        rows = rows or [(self.rnd, '60.00'), (self.expense, '40.00')]
        DistributionLine.objects.bulk_create([
            DistributionLine(
                distribution=distribution, line_no=index + 1, account=account,
                percentage=Decimal(percentage),
            )
            for index, (account, percentage) in enumerate(rows)
        ])
        return distribution

    def auth(self, token=None):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f'Token {(token or self.admin_token).key}')
        return client


class DistributionServiceTest(DistributionTestBase):
    def test_execute_posts_balanced_journal(self):
        distribution = self.make_distribution()
        result = distribution_service.execute_distribution(distribution, operator=self.admin)
        self.assertEqual(result['total_amount'], '1000.00')
        self.assertEqual([row['amount'] for row in result['lines']], ['600.00', '400.00'])
        journal = Journal.objects.get(pk=result['journal_id'])
        self.assertTrue(journal.description.startswith('[分摊] DIST-TEST'))
        self.assertEqual(journal.doc_status, DocStatus.COMPLETED)
        self.assertEqual(journal.total_debit, Decimal('1000.00'))
        self.assertEqual(journal.total_credit, Decimal('1000.00'))
        credit = journal.lines.get(credit__gt=0)
        self.assertEqual(credit.account_id, self.expense.pk)
        amounts = sorted(line.debit for line in journal.lines.filter(debit__gt=0))
        self.assertEqual(amounts, [Decimal('400.00'), Decimal('600.00')])
        distribution.refresh_from_db()
        self.assertEqual(distribution.status, Distribution.Status.EXECUTED)
        self.assertEqual(distribution.journal_id, journal.pk)

    def test_rounding_difference_lands_on_last_line(self):
        distribution = self.make_distribution(
            total='100.00',
            rows=[(self.rnd, '33.33'), (self.expense, '33.33'), (self.rnd, '33.34')],
        )
        result = distribution_service.execute_distribution(distribution, operator=self.admin)
        self.assertEqual(
            [row['amount'] for row in result['lines']], ['33.33', '33.33', '33.34'],
        )
        journal = Journal.objects.get(pk=result['journal_id'])
        self.assertEqual(journal.total_debit, Decimal('100.00'))

    def test_percentage_total_must_be_100(self):
        distribution = self.make_distribution(rows=[(self.rnd, '60.00'), (self.expense, '30.00')])
        with self.assertRaises(services.AccountingError):
            distribution_service.execute_distribution(distribution, operator=self.admin)
        self.assertFalse(Journal.objects.filter(description__startswith='[分摊]').exists())

    def test_rerun_is_idempotent(self):
        distribution = self.make_distribution()
        first = distribution_service.execute_distribution(distribution, operator=self.admin)
        second = distribution_service.execute_distribution(
            Distribution.objects.get(pk=distribution.pk), operator=self.admin,
        )
        self.assertEqual(
            Journal.objects.filter(description__startswith='[分摊] DIST-TEST').count(), 1,
        )
        self.assertEqual(
            Fact.objects.filter(doc_type='journal', kind=Fact.Kind.ORIGINAL).count(), 1,
        )
        journal = Journal.objects.get(pk=second['journal_id'])
        self.assertEqual(journal.lines.count(), 3)
        self.assertEqual(second['total_amount'], first['total_amount'])

    def test_reset_removes_journal_and_restores_draft(self):
        distribution = self.make_distribution()
        distribution_service.execute_distribution(distribution, operator=self.admin)
        result = distribution_service.reset_distribution(
            Distribution.objects.get(pk=distribution.pk),
        )
        self.assertEqual(result['status'], Distribution.Status.DRAFT)
        self.assertFalse(Journal.objects.filter(description__startswith='[分摊]').exists())
        self.assertFalse(Fact.objects.filter(doc_type='journal').exists())
        distribution.refresh_from_db()
        self.assertIsNone(distribution.journal_id)
        self.assertIsNone(distribution.executed_at)


class DistributionApiTest(DistributionTestBase):
    def payload(self):
        return {
            'code': 'DIST-API', 'name': '接口分摊', 'doc_date': str(DOC_DATE),
            'source_account': self.expense.pk, 'total_amount': '500.00',
            'lines': [
                {'account': self.rnd.pk, 'percentage': '70.00'},
                {'account': self.expense.pk, 'percentage': '30.00'},
            ],
        }

    def test_permissions_and_execute(self):
        list_url = '/api/accounting/distributions/'
        self.assertEqual(APIClient().get(list_url).status_code, 401)
        self.assertEqual(self.auth(self.plain_token).get(list_url).status_code, 403)
        admin = self.auth()
        res = admin.post('/api/accounting/distributions/create/', self.payload(), format='json')
        self.assertEqual(res.status_code, 201, res.data)
        pk = res.data['id']
        res = admin.post(
            f'/api/accounting/distributions/{pk}/action/', {'action': 'execute'}, format='json',
        )
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['total_amount'], '500.00')
        self.assertIsNotNone(res.data['journal_id'])
        res = admin.get(f'/api/accounting/distributions/{pk}/')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['status'], Distribution.Status.EXECUTED)

        res = admin.post(
            f'/api/accounting/distributions/{pk}/action/', {'action': 'reset'}, format='json',
        )
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['status'], Distribution.Status.DRAFT)

    def test_edit_executed_distribution_rebuilds_on_next_run(self):
        admin = self.auth()
        res = admin.post('/api/accounting/distributions/create/', self.payload(), format='json')
        pk = res.data['id']
        admin.post(f'/api/accounting/distributions/{pk}/action/', {'action': 'execute'}, format='json')
        payload = self.payload()
        payload['total_amount'] = '800.00'
        res = admin.patch(f'/api/accounting/distributions/{pk}/', payload, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['status'], Distribution.Status.DRAFT)
        self.assertFalse(Journal.objects.filter(description__startswith='[分摊]').exists())
        res = admin.post(
            f'/api/accounting/distributions/{pk}/action/', {'action': 'execute'}, format='json',
        )
        self.assertEqual(res.data['total_amount'], '800.00')
