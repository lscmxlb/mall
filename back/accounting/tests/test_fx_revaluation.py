"""期末调汇（spec §5.8）：外币往来按期末汇率重估、幂等重算、关期拦截。"""
from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from accounting import closing, fx_revaluation, services
from accounting.models import Account, AcctSchema, Fact, Journal, Period
from common_doc.doc_status import DocStatus, Posted
from common_doc.models import ConversionRate, Currency
from finance.models import Payable, Receivable
from partners.models import BusinessPartner

User = get_user_model()

DOC_DATE = date(2035, 1, 15)
PERIOD_END = date(2035, 1, 31)


class FxRevaluationTestBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.schema = AcctSchema.objects.get(name='主账套')
        cls.cny = Currency.objects.get(code='CNY')
        cls.usd = Currency.objects.get(code='USD')
        cls.bank = Account.objects.get(code='1002')
        cls.revenue = Account.objects.get(code='6001')
        cls.fx_account = Account.objects.get(code='6604')
        cls.admin = User.objects.create_superuser('fx_admin', 'fx@test.com', 'pwd12345')
        cls.admin_token = Token.objects.create(user=cls.admin)
        cls.plain = User.objects.create_user('fx_plain', 'fxplain@test.com', 'pwd12345')
        cls.plain_token = Token.objects.create(user=cls.plain)
        cls.customer = BusinessPartner.objects.create(
            name='调汇客户', type=BusinessPartner.Type.CUSTOMER,
        )
        cls.supplier = BusinessPartner.objects.create(
            name='调汇供应商', type=BusinessPartner.Type.SUPPLIER,
        )
        services.ensure_year_periods(2035)
        ConversionRate.objects.create(
            from_currency=cls.usd, to_currency=cls.cny,
            rate_date=date(2035, 1, 1), multiply=Decimal('7.1'), divide=Decimal('1'),
        )
        ConversionRate.objects.create(
            from_currency=cls.usd, to_currency=cls.cny,
            rate_date=PERIOD_END, multiply=Decimal('7.3'), divide=Decimal('1'),
        )

    def setUp(self):
        self.period = Period.objects.get(year=2035, period_no=1)
        self.receivable = Receivable.objects.create(
            code='AR-FX-1', partner=self.customer, amount=Decimal('100.00'),
            currency=self.usd, conversion_rate=Decimal('7.0'),
        )
        self.payable = Payable.objects.create(
            code='AP-FX-1', partner=self.supplier, amount=Decimal('50.00'),
            currency=self.usd, conversion_rate=Decimal('7.0'),
        )

    def auth(self, token=None):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f'Token {(token or self.admin_token).key}')
        return client


class FxRevaluationServiceTest(FxRevaluationTestBase):
    def test_revalue_creates_gain_and_loss_lines(self):
        result = fx_revaluation.revalue_period(self.period, operator=self.admin)
        self.assertEqual(result['gain'], '30.00')
        self.assertEqual(result['loss'], '15.00')
        self.assertEqual(result['net'], '15.00')
        self.assertEqual(len(result['adjusted']), 2)
        self.assertIsNotNone(result['journal_id'])

        journal = Journal.objects.get(pk=result['journal_id'])
        self.assertTrue(journal.description.startswith('[调汇]'))
        self.assertEqual(journal.doc_status, DocStatus.COMPLETED)
        self.assertEqual(journal.posted, Posted.POSTED)
        lines = list(journal.lines.order_by('line_no'))
        self.assertEqual(len(lines), 4)
        self.assertEqual(journal.total_debit, Decimal('45.00'))
        self.assertEqual(journal.total_credit, Decimal('45.00'))

        receivable = Account.objects.get(code='1122')
        payable = Account.objects.get(code='220201')
        by_account = {}
        for line in lines:
            by_account.setdefault(line.account_id, Decimal('0'))
            by_account[line.account_id] += line.debit - line.credit
        self.assertEqual(by_account[receivable.pk], Decimal('30.00'))
        self.assertEqual(by_account[payable.pk], Decimal('-15.00'))
        self.assertEqual(by_account[self.fx_account.pk], Decimal('-15.00'))
        self.assertEqual(
            sum(1 for line in lines if line.partner_id == self.customer.pk), 2,
        )

        fact = Fact.objects.get(
            doc_type='journal', doc_id=journal.pk, kind=Fact.Kind.ORIGINAL,
        )
        self.assertEqual(fact.lines.count(), 4)

    def test_revalue_is_idempotent(self):
        first = fx_revaluation.revalue_period(self.period, operator=self.admin)
        second = fx_revaluation.revalue_period(
            Period.objects.get(pk=self.period.pk), operator=self.admin,
        )
        self.assertEqual(Journal.objects.filter(description__startswith='[调汇]').count(), 1)
        self.assertIsNotNone(second['journal_id'])
        journal = Journal.objects.get(pk=second['journal_id'])
        self.assertEqual(journal.lines.count(), 4)
        self.assertEqual(
            Fact.objects.filter(
                doc_type='journal', doc_id=journal.pk, kind=Fact.Kind.ORIGINAL,
            ).count(), 1,
        )
        self.assertEqual(second['gain'], '30.00')
        self.assertEqual(second['loss'], '15.00')

    def test_partial_settlement_revalues_open_amount_only(self):
        self.receivable.received_amount = Decimal('40.00')
        self.receivable.save(update_fields=['received_amount'])
        result = fx_revaluation.revalue_period(self.period, operator=self.admin)
        # 未结 60 USD ×（7.3 − 7.0）= 18；应付 50 × 0.3 = 15
        self.assertEqual(result['gain'], '18.00')
        self.assertEqual(result['loss'], '15.00')
        row = next(item for item in result['adjusted'] if item['doc_no'] == 'AR-FX-1')
        self.assertEqual(row['open_amount'], '60.00')
        self.assertEqual(row['adjustment'], '18.00')

    def test_rate_unchanged_creates_no_journal(self):
        ConversionRate.objects.filter(rate_date=PERIOD_END).delete()
        ConversionRate.objects.filter(rate_date=date(2035, 1, 1)).update(multiply=Decimal('7.0'))
        result = fx_revaluation.revalue_period(self.period, operator=self.admin)
        self.assertEqual(result['gain'], '0.00')
        self.assertEqual(result['loss'], '0.00')
        self.assertEqual(result['adjusted'], [])
        self.assertEqual(len(result['unchanged']), 2)
        self.assertIsNone(result['journal_id'])
        self.assertFalse(Journal.objects.filter(description__startswith='[调汇]').exists())

    def test_dry_run_does_not_persist(self):
        result = fx_revaluation.revalue_period(
            self.period, operator=self.admin, dry_run=True,
        )
        self.assertTrue(result['dry_run'])
        self.assertEqual(result['net'], '15.00')
        self.assertIsNone(result['journal_id'])
        self.assertFalse(Journal.objects.filter(description__startswith='[调汇]').exists())

    def test_closed_period_rejected(self):
        services.close_period(self.period)
        with self.assertRaises(services.AccountingError):
            fx_revaluation.revalue_period(
                Period.objects.get(pk=self.period.pk), operator=self.admin,
            )

    def test_close_period_with_checks_runs_revaluation(self):
        result = closing.close_period_with_checks(self.period, operator=self.admin)
        self.assertTrue(result['balanced'])
        self.assertEqual(result['fx_revaluation']['gain'], '30.00')
        self.assertEqual(result['fx_revaluation']['loss'], '15.00')
        self.assertEqual(result['fx_revaluation']['adjusted'], 2)
        # 汇兑净收益 15 随损益结转进入本年利润
        self.assertEqual(result['profit'], '15.00')
        self.assertEqual(Journal.objects.filter(description__startswith='[调汇]').count(), 1)


class FxRevaluationApiTest(FxRevaluationTestBase):
    def test_permissions(self):
        url = f'/api/accounting/periods/{self.period.pk}/fx-revaluation/'
        self.assertEqual(APIClient().post(url, {}, format='json').status_code, 401)
        self.assertEqual(
            self.auth(self.plain_token).post(url, {}, format='json').status_code, 403,
        )

    def test_dry_run_then_apply(self):
        url = f'/api/accounting/periods/{self.period.pk}/fx-revaluation/'
        admin = self.auth()
        res = admin.post(url, {'dry_run': True}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['net'], '15.00')
        self.assertIsNone(res.data['journal_id'])
        res = admin.post(url, {}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertIsNotNone(res.data['journal_id'])
        self.assertEqual(res.data['gain'], '30.00')
        self.assertEqual(res.data['loss'], '15.00')
