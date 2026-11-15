"""账龄分析 / 催收（spec §5.9 §5.11）：分桶、级别匹配、批次生成、函件、API 权限。"""
from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from core.services import next_number
from finance.aging import aging_report
from finance.dunning import DunningError, run_dunning
from finance.models import Dunning, Payable, Receivable
from partners.models import BusinessPartner

User = get_user_model()

AS_OF = date(2035, 9, 30)


class DunningTestBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.customer = BusinessPartner.objects.create(
            name='催收测试客户', type=BusinessPartner.Type.CUSTOMER,
        )
        cls.customer2 = BusinessPartner.objects.create(
            name='大额催收客户', type=BusinessPartner.Type.CUSTOMER,
        )
        cls.supplier = BusinessPartner.objects.create(
            name='催收测试供应商', type=BusinessPartner.Type.SUPPLIER,
        )
        cls.admin = User.objects.create_superuser('dun_admin', 'dun@test.com', 'pwd12345')
        cls.admin_token = Token.objects.create(user=cls.admin)
        cls.plain = User.objects.create_user('dun_plain', 'dunplain@test.com', 'pwd12345')
        cls.plain_token = Token.objects.create(user=cls.plain)

    def setUp(self):
        self.r1 = self.receivable('R-1', '100.00', date(2035, 9, 20), self.customer)
        self.r2 = self.receivable('R-2', '200.00', date(2035, 8, 15), self.customer)
        self.r3 = self.receivable('R-3', '300.00', date(2035, 6, 1), self.customer2)
        self.r4 = self.receivable('R-4', '400.00', date(2035, 10, 15), self.customer2)
        self.paid = self.receivable('R-5', '100.00', date(2035, 5, 1), self.customer)
        self.paid.received_amount = Decimal('100.00')
        self.paid.refresh_status()
        self.payable = Payable.objects.create(
            code=next_number('payable'),
            partner=self.supplier,
            amount=Decimal('500.00'),
            paid_amount=Decimal('100.00'),
            due_date=date(2035, 8, 1),
        )

    def receivable(self, code, amount, due_date, partner):
        return Receivable.objects.create(
            code=code,
            partner=partner,
            amount=Decimal(amount),
            due_date=due_date,
        )

    def auth(self, token=None):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f'Token {(token or self.admin_token).key}')
        return client


class AgingTest(DunningTestBase):
    def test_receivable_buckets_exclude_paid(self):
        data = aging_report('receivable', as_of=AS_OF)
        self.assertEqual(data['total'], '1000.00')
        self.assertEqual(data['count'], 4)
        buckets = {row['key']: row['amount'] for row in data['buckets']}
        self.assertEqual(buckets['not_due'], '400.00')
        self.assertEqual(buckets['d1_30'], '100.00')
        self.assertEqual(buckets['d31_60'], '200.00')
        self.assertEqual(buckets['d90_plus'], '300.00')
        codes = {row['doc_no'] for row in data['details']}
        self.assertNotIn('R-5', codes)
        self.assertEqual(len(data['partners']), 2)

    def test_payable_buckets(self):
        data = aging_report('payable', as_of=AS_OF)
        self.assertEqual(data['total'], '400.00')
        buckets = {row['key']: row['amount'] for row in data['buckets']}
        self.assertEqual(buckets['d31_60'], '400.00')
        self.assertEqual(data['details'][0]['doc_no'], self.payable.code)


class DunningRunTest(DunningTestBase):
    def test_auto_levels_and_totals(self):
        run = run_dunning(as_of=AS_OF, operator=self.admin)
        self.assertEqual(run.line_count, 3)
        self.assertEqual(run.total_amount, Decimal('600.00'))
        self.assertEqual(run.total_fee, Decimal('3.00'))
        self.assertEqual(run.total_interest, Decimal('0.30'))
        self.assertEqual(run.doc_no[:2], 'DR')
        levels = {
            line.doc_no: line.level for line in run.lines.all()
        }
        self.assertEqual(levels, {'R-1': 1, 'R-2': 2, 'R-3': 4})
        self.r3.refresh_from_db()
        self.assertEqual(self.r3.dunning_level, 4)
        self.assertIsNotNone(self.r3.last_dunned_at)
        letter = run.lines.get(doc_no='R-3').letter_text
        self.assertIn('大额催收客户', letter)
        self.assertIn('催收费用：¥3.00', letter)

    def test_explicit_level_filters(self):
        level4 = Dunning.objects.get(code='D4')
        run = run_dunning(as_of=AS_OF, dunning=level4, operator=self.admin)
        self.assertEqual(run.line_count, 1)
        self.assertEqual(run.lines.first().doc_no, 'R-3')
        with self.assertRaises(DunningError):
            run_dunning(as_of=AS_OF, dunning=Dunning.objects.get(code='D3'), operator=self.admin)

    def test_no_overdue_raises(self):
        with self.assertRaises(DunningError):
            run_dunning(as_of=date(2035, 4, 1), operator=self.admin)

    def test_api_roundtrip_and_permissions(self):
        anon = APIClient()
        self.assertEqual(anon.get('/api/finance/reports/aging/').status_code, 401)
        plain = self.auth(self.plain_token)
        self.assertEqual(plain.get('/api/finance/reports/aging/').status_code, 403)
        admin = self.auth()
        res = admin.get('/api/finance/reports/aging/?direction=receivable&as_of=2035-09-30')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['total'], '1000.00')

        self.assertEqual(admin.get('/api/finance/dunnings/').status_code, 200)
        res = plain.post('/api/finance/dunnings/create/', {
            'code': 'DX', 'name': '测试级别', 'level': 9,
            'days_from': 200, 'days_to': 300,
        }, format='json')
        self.assertEqual(res.status_code, 403)
        res = admin.post('/api/finance/dunnings/create/', {
            'code': 'DX', 'name': '测试级别', 'level': 9,
            'days_from': 200, 'days_to': 300,
        }, format='json')
        self.assertEqual(res.status_code, 201, res.data)
        dunning_id = res.data['id']

        res = plain.post('/api/finance/dunning-runs/', {
            'as_of_date': '2035-09-30',
        }, format='json')
        self.assertEqual(res.status_code, 403)
        res = admin.post('/api/finance/dunning-runs/', {
            'as_of_date': '2035-09-30',
        }, format='json')
        self.assertEqual(res.status_code, 201, res.data)
        run_id = res.data['id']
        self.assertEqual(res.data['line_count'], 3)

        res = admin.get(f'/api/finance/dunning-runs/{run_id}/')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(len(res.data['lines']), 3)

        res = admin.get(f'/api/finance/dunning-runs/{run_id}/letter/')
        self.assertEqual(res.status_code, 200)
        self.assertIn('催收批次', res.content.decode('utf-8'))

        res = admin.delete(f'/api/finance/dunnings/{dunning_id}/')
        self.assertEqual(res.status_code, 204)
