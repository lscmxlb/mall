"""现金流量表：直接法归类、期初期末勾稽、间接法补充与科目映射 API。"""
from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from accounting import reports, services
from accounting.models import (
    Account,
    AcctSchema,
    CashFlowItem,
    Journal,
    JournalLine,
)
from common_doc.doc_status import DocAction
from common_doc.engine import apply_action
from common_doc.models import Currency
from core.services import next_number

User = get_user_model()

PRIOR_DATE = date(2037, 2, 15)
DOC_DATE = date(2037, 3, 10)


class CashFlowTestBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.schema = AcctSchema.objects.get(name='主账套')
        cls.cny = Currency.objects.get(code='CNY')
        cls.admin = User.objects.create_superuser('cf_admin', 'cf@test.com', 'pwd12345')
        cls.admin_token = Token.objects.create(user=cls.admin)
        cls.plain = User.objects.create_user('cf_plain', 'cf2@test.com', 'pwd12345')
        cls.plain_token = Token.objects.create(user=cls.plain)
        services.ensure_year_periods(DOC_DATE.year)

    def auth(self, token=None):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f'Token {(token or self.admin_token).key}')
        return client

    def acc(self, code):
        return Account.objects.get(code=code)

    def journal(self, lines, doc_date=DOC_DATE):
        journal = Journal.objects.create(
            doc_no=next_number('journal'), doc_date=doc_date,
            schema=self.schema, currency=self.cny, conversion_rate=1,
        )
        JournalLine.objects.bulk_create([
            JournalLine(
                journal=journal, line_no=index + 1, account=self.acc(code),
                debit=debit, credit=credit,
            )
            for index, (code, debit, credit) in enumerate(lines)
        ])
        return apply_action(journal, DocAction.COMPLETE, operator=self.admin)

    def book_flows(self):
        d = Decimal
        # 期初：2 月股东投入 1000（3 月期初现金 = 1000）
        self.journal([('1002', d('1000'), d('0')), ('4001', d('0'), d('1000'))],
                     doc_date=PRIOR_DATE)
        # 现销 113（收入 100 + 销项税 13）
        self.journal([
            ('1002', d('113'), d('0')),
            ('6001', d('0'), d('100')),
            ('22210102', d('0'), d('13')),
        ])
        # 现金采购存货 50
        self.journal([('1405', d('50'), d('0')), ('1002', d('0'), d('50'))])
        # 支付上月工资 30
        self.journal([('2211', d('30'), d('0')), ('1002', d('0'), d('30'))])
        # 取得借款 200
        self.journal([('1002', d('200'), d('0')), ('2001', d('0'), d('200'))])
        # 购置固定资产 80
        self.journal([('1601', d('80'), d('0')), ('1002', d('0'), d('80'))])

    def report(self, **kwargs):
        params = {
            'date_from': date(2037, 3, 1),
            'date_to': date(2037, 3, 31),
        }
        params.update(kwargs)
        return reports.cash_flow(self.schema, **params)

    @staticmethod
    def item_amount(data, code):
        for activity in data['direct']['activities']:
            for item in activity['items']:
                if item['code'] == code:
                    return item['amount']
        return None


class CashFlowReportTest(CashFlowTestBase):
    def test_direct_classification_and_reconciliation(self):
        self.book_flows()
        data = self.report()

        self.assertEqual(self.item_amount(data, 'CF01'), '113.00')
        self.assertEqual(self.item_amount(data, 'CF04'), '50.00')
        self.assertEqual(self.item_amount(data, 'CF05'), '30.00')
        self.assertEqual(self.item_amount(data, 'CF11'), '80.00')
        self.assertEqual(self.item_amount(data, 'CF14'), '200.00')

        activities = {row['code']: row for row in data['direct']['activities']}
        self.assertEqual(activities['operating']['net'], '33.00')
        self.assertEqual(activities['investing']['net'], '-80.00')
        self.assertEqual(activities['financing']['net'], '200.00')
        self.assertEqual(data['direct']['net_change'], '153.00')

        reconciliation = data['reconciliation']
        self.assertEqual(reconciliation['opening_cash'], '1000.00')
        self.assertEqual(reconciliation['closing_cash'], '1153.00')
        self.assertEqual(reconciliation['difference'], '0.00')
        self.assertTrue(reconciliation['balanced'])

    def test_indirect_method_matches_direct_operating(self):
        self.book_flows()
        data = self.report()
        indirect = data['indirect']
        self.assertEqual(indirect['net_profit'], '100.00')
        self.assertEqual(indirect['operating_net'], '33.00')
        self.assertEqual(indirect['direct_operating_net'], '33.00')
        self.assertTrue(indirect['matched'])

    def test_depreciation_added_back(self):
        self.book_flows()
        self.journal([
            ('6601', Decimal('10'), Decimal('0')),
            ('1602', Decimal('0'), Decimal('10')),
        ])
        data = self.report()
        self.assertEqual(data['indirect']['net_profit'], '90.00')
        self.assertEqual(data['indirect']['operating_net'], '33.00')
        self.assertTrue(data['indirect']['matched'])
        depreciation = next(
            row for row in data['indirect']['adjustments'] if '折旧' in row['name'])
        self.assertEqual(depreciation['amount'], '10.00')

    def test_internal_cash_transfer_does_not_change_net(self):
        self.book_flows()
        before = self.report()
        # 银行 → 现金内部划转 20：现金总额不变、直接法不产生外部项目
        self.journal([('1001', Decimal('20'), Decimal('0')), ('1002', Decimal('0'), Decimal('20'))])
        after = self.report()
        self.assertEqual(after['direct']['net_change'], before['direct']['net_change'])
        self.assertEqual(
            after['reconciliation']['closing_cash'], before['reconciliation']['closing_cash'])
        self.assertEqual(self.item_amount(after, 'CF01'), '113.00')
        self.assertEqual(self.item_amount(after, 'CF11'), '80.00')
        self.assertTrue(after['reconciliation']['balanced'])

    def test_empty_period_still_reconciles(self):
        self.book_flows()
        data = self.report(
            date_from=date(2037, 4, 1), date_to=date(2037, 4, 30))
        self.assertEqual(data['direct']['net_change'], '0.00')
        self.assertEqual(data['reconciliation']['difference'], '0.00')
        self.assertTrue(data['reconciliation']['balanced'])


class CashFlowApiTest(CashFlowTestBase):
    def test_report_api_permissions(self):
        self.book_flows()
        self.assertEqual(
            APIClient().get('/api/accounting/reports/cash-flow/').status_code, 401)
        self.assertEqual(
            self.auth(self.plain_token).get('/api/accounting/reports/cash-flow/').status_code,
            403,
        )
        res = self.auth().get(
            '/api/accounting/reports/cash-flow/?year=2037&period_no=3')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertTrue(res.data['reconciliation']['balanced'])
        self.assertEqual(res.data['direct']['net_change'], '153.00')
        self.assertEqual(res.data['schema'], self.schema.name)

    def test_items_and_mappings(self):
        res = self.auth().get('/api/accounting/cash-flow/items/')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(len(res.data['results']), 18)
        codes = {row['code'] for row in res.data['results']}
        self.assertIn('CF01', codes)
        self.assertIn('CF16', codes)

        res = self.auth().get('/api/accounting/cash-flow/mappings/?q=6001')
        self.assertEqual(res.status_code, 200, res.data)
        row = res.data['results'][0]
        self.assertEqual(row['code'], '6001')
        self.assertEqual(row['credit_item_code'], 'CF01')

    def test_mapping_update_changes_report(self):
        self.book_flows()
        revenue = Account.objects.get(code='6001')
        cf09 = CashFlowItem.objects.get(code='CF09')
        denied = self.auth(self.plain_token).put(
            '/api/accounting/cash-flow/mappings/',
            {'items': [{'account_id': revenue.id, 'credit_item': cf09.id}]},
            format='json')
        self.assertEqual(denied.status_code, 403)

        bad = self.auth().put(
            '/api/accounting/cash-flow/mappings/',
            {'items': [{'account_id': revenue.id, 'credit_item': 99999}]},
            format='json')
        self.assertEqual(bad.status_code, 400)

        ok = self.auth().put(
            '/api/accounting/cash-flow/mappings/',
            {'items': [{'account_id': revenue.id, 'credit_item': cf09.id}]},
            format='json')
        self.assertEqual(ok.status_code, 200, ok.data)
        self.assertEqual(ok.data['updated'], 1)

        data = self.report()
        self.assertEqual(self.item_amount(data, 'CF01'), '13.00')
        self.assertEqual(self.item_amount(data, 'CF09'), '100.00')
        self.assertTrue(data['reconciliation']['balanced'])


class CashFlowSeedTest(TestCase):
    def test_default_mapping_covers_core_accounts(self):
        from accounting.models import CashFlowAccountMap

        expectations = {
            '1002': (None, None),
            '1122': ('CF07', 'CF01'),
            '2202': ('CF04', None),
            '22210102': (None, 'CF01'),
            '2001': ('CF15', 'CF14'),
            '1601': ('CF11', 'CF10'),
            '4001': (None, 'CF13'),
        }
        for code, (debit, credit) in expectations.items():
            account = Account.objects.get(code=code)
            mapping = CashFlowAccountMap.objects.filter(account=account).first()
            if debit is None and credit is None:
                self.assertIsNone(mapping)
                continue
            self.assertIsNotNone(mapping, code)
            self.assertEqual(
                mapping.debit_item.code if mapping.debit_item_id else None, debit, code)
            self.assertEqual(
                mapping.credit_item.code if mapping.credit_item_id else None, credit, code)