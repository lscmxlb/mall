"""M4-7 HR：职类/职位/任职/薪资项/薪资单→应付→过账/冲销。"""
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from accounting.models import Fact, SchemaDefaultAccount
from accounting.services import ensure_year_periods
from common_doc.doc_status import Posted
from finance.models import Payable

from . import services
from .models import JobAssignment, Payroll, PayrollType

User = get_user_model()
TODAY = timezone.localdate()
PERIOD = TODAY.strftime('%Y%m')


class HRBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_superuser('hr_admin', 'hr@test.com', 'pwd12345')
        cls.admin_token = Token.objects.create(user=cls.admin)
        cls.plain = User.objects.create_user('hr_user', 'hr2@test.com', 'pwd12345')
        cls.plain_token = Token.objects.create(user=cls.plain)
        cls.emp1 = User.objects.create_user(
            'emp_zhang', 'z@test.com', 'pwd12345', first_name='张三')
        cls.emp2 = User.objects.create_user(
            'emp_li', 'l@test.com', 'pwd12345', first_name='李四')
        ensure_year_periods(TODAY.year)

    def api(self, token=None):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f'Token {(token or self.admin_token).key}')
        return client

    def make_job(self, code='DEV', name='开发工程师'):
        category = services.create_job_category(code=f'CAT-{code}', name='技术')
        return services.create_job(code=code, name=name, category=category)


class HRMasterTests(HRBase):
    def setUp(self):
        self.job = self.make_job_shared()

    def make_job_shared(self):
        job = getattr(self, '_job', None)
        if job is None:
            job = self.make_job()
            self._job = job
        return job

    def test_category_job_assignment(self):
        assignment = services.create_assignment(
            employee=self.emp1, job=self.job, start_date=TODAY.replace(day=1),
            salary=Decimal('10000'))
        self.assertTrue(assignment.is_primary)
        self.assertEqual(assignment.salary, Decimal('10000.00'))
        with self.assertRaisesMessage(ValueError, '已有主职任职'):
            services.create_assignment(
                employee=self.emp1, job=self.job, start_date=TODAY.replace(day=1),
                salary=Decimal('12000'))
        services.end_assignment(assignment)
        assignment.refresh_from_db()
        self.assertIsNotNone(assignment.end_date)

    def test_job_category_delete_guards(self):
        services.create_assignment(
            employee=self.emp1, job=self.job, start_date=TODAY.replace(day=1))
        with self.assertRaisesMessage(ValueError, '职位已有任职记录'):
            services.delete_job(self.job)
        with self.assertRaisesMessage(ValueError, '职类下存在职位'):
            services.delete_job_category(self.job.category)
        with self.assertRaisesMessage(ValueError, '职位编码已存在'):
            services.create_job(code='DEV', name='重复')

    def test_payroll_types(self):
        bonus = services.create_payroll_type(
            code='BONUS', name='绩效奖金', default_amount=100, sort_order=1)
        social = services.create_payroll_type(
            code='SOCIAL', name='社保', type=PayrollType.Type.DEDUCTION,
            default_amount=200, sort_order=2)
        self.assertEqual(bonus.type, PayrollType.Type.EARNING)
        self.assertEqual(social.default_amount, Decimal('200.00'))
        with self.assertRaisesMessage(ValueError, '薪资项编码已存在'):
            services.create_payroll_type(code='BONUS', name='重复')


class HRPayrollTests(HRBase):
    def setUp(self):
        self.job = self.make_job()
        services.create_assignment(
            employee=self.emp1, job=self.job, start_date=TODAY.replace(day=1),
            salary=Decimal('10000'))
        services.create_assignment(
            employee=self.emp2, job=self.job, start_date=TODAY.replace(day=1),
            salary=Decimal('8000'))
        services.create_payroll_type(
            code='BONUS', name='绩效奖金', default_amount=100, sort_order=1)
        services.create_payroll_type(
            code='SOCIAL', name='社保', type=PayrollType.Type.DEDUCTION,
            default_amount=200, sort_order=2)

    def test_generate_payroll_totals(self):
        payroll = services.generate_payroll(PERIOD, operator=self.admin)
        self.assertEqual(payroll.line_count, 2)
        self.assertEqual(payroll.total_gross, Decimal('18200.00'))
        self.assertEqual(payroll.total_deduction, Decimal('400.00'))
        self.assertEqual(payroll.total_net, Decimal('17800.00'))
        lines = list(payroll.lines.order_by('line_no'))
        self.assertEqual(lines[0].employee, self.emp1)
        self.assertEqual(lines[0].gross, Decimal('10100.00'))
        self.assertEqual(lines[0].net_pay, Decimal('9900.00'))
        self.assertEqual(lines[0].items.count(), 2)
        with self.assertRaisesMessage(ValueError, '已存在薪资单'):
            services.generate_payroll(PERIOD, operator=self.admin)

    def test_complete_creates_payables_and_posts(self):
        payroll = services.generate_payroll(PERIOD, operator=self.admin)
        payroll = services.complete_payroll(payroll, operator=self.admin)
        payroll.refresh_from_db()
        self.assertEqual(payroll.doc_status, 'CO')
        self.assertEqual(payroll.posted, Posted.POSTED)
        payables = Payable.objects.filter(note__contains=payroll.code)
        self.assertEqual(payables.count(), 2)
        self.assertEqual(
            sum(p.amount for p in payables), Decimal('17800.00'))
        self.assertTrue(payroll.lines.exclude(payable__isnull=False).count() == 0)

        fact = Fact.objects.filter(
            doc_type='payroll', doc_id=payroll.pk, kind=Fact.Kind.ORIGINAL).first()
        self.assertIsNotNone(fact)
        by_code = {}
        for line in fact.lines.all():
            code = line.account.code
            by_code.setdefault(code, {'debit': Decimal('0'), 'credit': Decimal('0')})
            by_code[code]['debit'] += line.amount_acct_dr
            by_code[code]['credit'] += line.amount_acct_cr
        self.assertEqual(by_code['6601']['debit'], Decimal('18200.00'))
        self.assertEqual(by_code['2211']['credit'], Decimal('400.00'))
        self.assertEqual(
            sum(row['debit'] for row in by_code.values()),
            sum(row['credit'] for row in by_code.values()))

        salary_key = SchemaDefaultAccount.objects.filter(
            key=SchemaDefaultAccount.Key.SALARY_EXPENSE).first()
        self.assertIsNotNone(salary_key)
        self.assertEqual(salary_key.account.code, '6601')

    def test_void_payroll_reverses_and_releases_payables(self):
        payroll = services.generate_payroll(PERIOD, operator=self.admin)
        payroll = services.complete_payroll(payroll, operator=self.admin)
        payroll = services.void_payroll(payroll, operator=self.admin)
        payroll.refresh_from_db()
        self.assertEqual(payroll.doc_status, 'RE')
        self.assertFalse(Payable.objects.filter(note__contains=payroll.code).exists())
        self.assertTrue(Fact.objects.filter(
            doc_type='payroll', doc_id=payroll.pk, kind=Fact.Kind.REVERSAL).exists())

    def test_void_blocked_when_payable_paid(self):
        payroll = services.generate_payroll(PERIOD, operator=self.admin)
        payroll = services.complete_payroll(payroll, operator=self.admin)
        payable = payroll.lines.first().payable
        payable.paid_amount = Decimal('100.00')
        payable.save(update_fields=['paid_amount'])
        with self.assertRaisesMessage(ValueError, '已发生付款'):
            services.void_payroll(payroll, operator=self.admin)

    def test_delete_only_draft(self):
        payroll = services.generate_payroll(PERIOD, operator=self.admin)
        services.delete_payroll(payroll)
        self.assertFalse(Payroll.objects.filter(pk=payroll.pk).exists())


class HRAPITests(HRBase):
    def test_permissions(self):
        plain = self.api(self.plain_token)
        self.assertEqual(plain.get('/api/hr/payrolls/').status_code, 403)
        self.assertEqual(plain.get('/api/hr/jobs/').status_code, 403)

    def test_master_crud_api(self):
        client = self.api()
        resp = client.post('/api/hr/categories/create/', {'code': 'OPS', 'name': '运营'})
        self.assertEqual(resp.status_code, 201)
        category_id = resp.json()['id']
        resp = client.post('/api/hr/jobs/create/', {
            'code': 'OP', 'name': '运营专员', 'category_id': category_id})
        self.assertEqual(resp.status_code, 201)
        job_id = resp.json()['id']
        resp = client.post('/api/hr/assignments/create/', {
            'employee_id': self.emp1.pk, 'job_id': job_id,
            'start_date': TODAY.replace(day=1).isoformat(), 'salary': '9000'})
        self.assertEqual(resp.status_code, 201)
        resp = client.get('/api/hr/employees/')
        self.assertEqual(resp.status_code, 200)
        self.assertGreaterEqual(resp.json()['count'], 1)

    def test_payroll_generate_and_complete_api(self):
        client = self.api()
        category = services.create_job_category(code='TECH', name='技术')
        job = services.create_job(code='DEV', name='开发', category=category)
        services.create_assignment(
            employee=self.emp1, job=job, start_date=TODAY.replace(day=1), salary=5000)
        resp = client.post('/api/hr/payrolls/generate/', {'period': PERIOD})
        self.assertEqual(resp.status_code, 201)
        payroll_id = resp.json()['id']
        self.assertEqual(resp.json()['total_net'], '5000.00')
        resp = client.post(f'/api/hr/payrolls/{payroll_id}/complete/')
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data['doc_status'], 'CO')
        self.assertEqual(data['posted'], 'Y')
        resp = client.get(f'/api/hr/payrolls/{payroll_id}/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.json()['lines']), 1)
