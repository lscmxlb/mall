"""多账套 + 小企业会计准则：准则科目落位、账套用途、复制凭证与报表隔离。"""
from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from accounting import coa, multiledger, reports, services
from accounting.models import (
    Account,
    AcctSchema,
    Invoice,
    Journal,
    JournalLine,
    SchemaDefaultAccount,
)
from common_doc.doc_status import DocAction, DocStatus, Posted
from common_doc.engine import apply_action
from common_doc.exceptions import DocActionError
from common_doc.models import Currency
from core.services import next_number
from partners.models import BusinessPartner

User = get_user_model()

YEAR = 2038
DOC_DATE = date(YEAR, 3, 10)


def make_journal(schema, currency, lines, *, operator=None, doc_date=DOC_DATE):
    """按 (standard, code, debit, credit) 建凭证；operator 为空时保持草稿。"""
    journal = Journal.objects.create(
        doc_no=next_number('journal'),
        doc_date=doc_date,
        schema=schema,
        currency=currency,
        conversion_rate=1,
    )
    JournalLine.objects.bulk_create([
        JournalLine(
            journal=journal,
            line_no=index + 1,
            account=Account.objects.get(standard=standard, code=code),
            debit=debit,
            credit=credit,
        )
        for index, (standard, code, debit, credit) in enumerate(lines)
    ])
    if operator is not None:
        apply_action(journal, DocAction.COMPLETE, operator=operator)
        journal.refresh_from_db()
    return journal


class MultiLedgerTestBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.cny = Currency.objects.get(code='CNY')
        cls.main = AcctSchema.objects.get(name='主账套')
        cls.admin = User.objects.create_superuser('ml_admin', 'ml@test.com', 'pwd12345')
        cls.admin_token = Token.objects.create(user=cls.admin)
        cls.plain = User.objects.create_user('ml_plain', 'mlp@test.com', 'pwd12345')
        cls.plain_token = Token.objects.create(user=cls.plain)
        services.ensure_year_periods(YEAR)

    def setUp(self):
        self.client = APIClient()
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {self.admin_token.key}')

    def make_secondary(self, name='税务账套', standard=Account.Standard.CAS2024,
                       purpose=AcctSchema.Purpose.TAX, **kwargs):
        return AcctSchema.objects.create(
            name=name,
            standard=standard,
            purpose=purpose,
            currency=self.cny,
            **kwargs,
        )


class SmallBusinessChartTest(MultiLedgerTestBase):
    def test_apply_standard_seeds_accounts_and_defaults(self):
        schema = self.make_secondary(
            name='小企业税务账', standard=Account.Standard.SMALL_BUSINESS,
        )
        self.assertFalse(
            Account.objects.filter(standard=Account.Standard.SMALL_BUSINESS).exists(),
        )
        result = coa.apply_standard(schema)
        self.assertEqual(result['standard'], Account.Standard.SMALL_BUSINESS)
        self.assertGreater(result['accounts_created'], 60)
        self.assertEqual(result['defaults_applied'], len(coa.DEFAULT_CODES[schema.standard]))
        self.assertEqual(result['missing'], [])

        revenue = services.resolve_account(schema, SchemaDefaultAccount.Key.REVENUE)
        self.assertEqual((revenue.standard, revenue.code, revenue.name),
                         ('small_business', '5001', '主营业务收入'))
        cogs = services.resolve_account(schema, SchemaDefaultAccount.Key.COGS)
        self.assertEqual(cogs.code, '5401')
        retained = services.resolve_account(schema, SchemaDefaultAccount.Key.RETAINED_EARNINGS)
        self.assertEqual(retained.code, '310401')

        again = coa.apply_standard(schema)
        self.assertEqual(again['accounts_created'], 0)
        self.assertEqual(again['defaults_applied'], result['defaults_applied'])
        self.assertEqual(
            SchemaDefaultAccount.objects.filter(schema=schema).count(),
            result['defaults_applied'],
        )

    def test_same_code_allowed_across_standards(self):
        schema = self.make_secondary(
            name='小企业管理账', standard=Account.Standard.SMALL_BUSINESS,
            purpose=AcctSchema.Purpose.MANAGEMENT,
        )
        coa.apply_standard(schema)
        cas_cash = Account.objects.get(standard=Account.Standard.CAS2024, code='1001')
        sb_cash = Account.objects.get(standard=Account.Standard.SMALL_BUSINESS, code='1001')
        self.assertNotEqual(cas_cash.pk, sb_cash.pk)
        self.assertEqual(sb_cash.account_type, Account.Type.ASSET)
        sb_cash.full_clean()

    def test_api_rejects_duplicate_code_within_standard(self):
        schema = self.make_secondary(
            name='小企业账套B', standard=Account.Standard.SMALL_BUSINESS,
        )
        coa.apply_standard(schema)
        res = self.client.post(
            '/api/accounting/accounts/create/',
            {'standard': 'small_business', 'code': '1001', 'name': '重复现金',
             'account_type': 'asset'},
            format='json',
        )
        self.assertEqual(res.status_code, 400, res.data)
        # 另一准则下同编码允许
        res = self.client.post(
            '/api/accounting/accounts/create/',
            {'standard': 'cas2024', 'code': '9501', 'name': '测试新增', 'account_type': 'asset'},
            format='json',
        )
        self.assertEqual(res.status_code, 201, res.data)

    def test_account_list_filter_by_standard(self):
        schema = self.make_secondary(
            name='小企业账套C', standard=Account.Standard.SMALL_BUSINESS,
        )
        coa.apply_standard(schema)
        res = self.client.get('/api/accounting/accounts/?standard=small_business')
        self.assertEqual(res.status_code, 200)
        self.assertGreater(res.data['count'], 60)
        self.assertTrue(all(row['standard'] == 'small_business' for row in res.data['results']))
        res = self.client.get('/api/accounting/accounts/?standard=cas2024')
        self.assertTrue(all(row['standard'] == 'cas2024' for row in res.data['results']))


class SchemaPurposeTest(MultiLedgerTestBase):
    def test_secondary_ledger_never_default(self):
        tax = self.make_secondary(name='税务账套D', is_default=True)
        self.assertFalse(tax.is_default)
        self.assertEqual(tax.purpose, AcctSchema.Purpose.TAX)
        self.main.refresh_from_db()
        self.assertTrue(self.main.is_default)

    def test_primary_ledger_steals_default(self):
        other = self.make_secondary(
            name='第二主账套', purpose=AcctSchema.Purpose.PRIMARY, is_default=True,
        )
        self.assertTrue(other.is_default)
        self.main.refresh_from_db()
        self.assertFalse(self.main.is_default)
        # 改成税务用途后自动失去主账套标记
        other.purpose = AcctSchema.Purpose.TAX
        other.save()
        self.assertFalse(other.is_default)

    def test_journal_with_foreign_standard_rejected(self):
        schema = self.make_secondary(
            name='小企业账套E', standard=Account.Standard.SMALL_BUSINESS,
        )
        coa.apply_standard(schema)
        draft = make_journal(schema, self.cny, [
            ('cas2024', '1001', Decimal('10'), Decimal('0')),
            ('cas2024', '4001', Decimal('0'), Decimal('10')),
        ])
        with self.assertRaises(DocActionError) as ctx:
            apply_action(draft, DocAction.COMPLETE, operator=self.admin)
        self.assertEqual(ctx.exception.code, 'journal_not_postable')
        self.assertIn('小企业会计准则', str(ctx.exception))

    def test_invoice_only_posts_to_primary(self):
        tax = self.make_secondary(name='税务账套F')
        partner = BusinessPartner.objects.create(name='测试客户', type=BusinessPartner.Type.CUSTOMER)
        invoice = Invoice.objects.create(
            doc_no=next_number('sales_invoice'),
            direction=Invoice.Direction.SALES,
            doc_date=DOC_DATE,
            schema=tax,
            currency=self.cny,
            partner=partner,
            conversion_rate=1,
        )
        with self.assertRaises(DocActionError) as ctx:
            apply_action(invoice, DocAction.COMPLETE, operator=self.admin)
        self.assertEqual(ctx.exception.code, 'invoice_not_postable')


class CopyJournalTest(MultiLedgerTestBase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.source = make_journal(cls.main, cls.cny, [
            ('cas2024', '1002', Decimal('113'), Decimal('0')),
            ('cas2024', '6001', Decimal('0'), Decimal('100')),
            ('cas2024', '22210102', Decimal('0'), Decimal('13')),
        ], operator=cls.admin)

    def test_copy_is_idempotent_and_posted(self):
        tax = self.make_secondary(name='税务账套G')
        copy, created = multiledger.copy_journal(
            self.source, tax, operator=self.admin, post=True,
        )
        self.assertTrue(created)
        self.assertEqual(copy.schema_id, tax.pk)
        self.assertEqual(copy.copied_from_id, self.source.pk)
        self.assertEqual(copy.doc_status, self.source.doc_status)
        self.assertEqual(copy.posted, Posted.POSTED)
        self.assertEqual(copy.lines.count(), self.source.lines.count())
        self.assertIn('[复制自', copy.description)
        self.assertNotEqual(copy.doc_no, self.source.doc_no)

        again, created_again = multiledger.copy_journal(self.source, tax, operator=self.admin)
        self.assertFalse(created_again)
        self.assertEqual(again.pk, copy.pk)
        self.assertEqual(Journal.objects.filter(copied_from=self.source).count(), 1)

    def test_copy_rejects_draft_and_primary_target(self):
        draft = make_journal(self.main, self.cny, [
            ('cas2024', '1001', Decimal('1'), Decimal('0')),
            ('cas2024', '4001', Decimal('0'), Decimal('1')),
        ])
        tax = self.make_secondary(name='税务账套H')
        with self.assertRaises(multiledger.LedgerError):
            multiledger.copy_journal(draft, tax)
        with self.assertRaises(multiledger.LedgerError):
            multiledger.copy_journal(self.source, self.main)
        other_primary = self.make_secondary(
            name='另一主账套', purpose=AcctSchema.Purpose.PRIMARY,
        )
        with self.assertRaises(multiledger.LedgerError):
            multiledger.copy_journal(self.source, other_primary)

    def test_copy_maps_accounts_by_name_fallback(self):
        schema = self.make_secondary(
            name='小企业账套I', standard=Account.Standard.SMALL_BUSINESS,
        )
        coa.apply_standard(schema)
        copy, created = multiledger.copy_journal(self.source, schema, operator=self.admin)
        self.assertTrue(created)
        codes = {line.account.code for line in copy.lines.select_related('account')}
        # 1002/22210102 同编码映射；6001（企业准则）→ 5001（小企业同名收入科目）
        self.assertEqual(codes, {'1002', '5001', '22210102'})
        self.assertTrue(all(
            line.account.standard == Account.Standard.SMALL_BUSINESS
            for line in copy.lines.select_related('account')
        ))

    def test_reports_isolated_by_schema(self):
        tax = self.make_secondary(name='税务账套J')
        multiledger.copy_journal(self.source, tax, operator=self.admin, post=True)
        adjustment = make_journal(tax, self.cny, [
            ('cas2024', '6601', Decimal('20'), Decimal('0')),
            ('cas2024', '2241', Decimal('0'), Decimal('20')),
        ], operator=self.admin)

        main_tb = reports.trial_balance(self.main)
        tax_tb = reports.trial_balance(tax)
        self.assertEqual(Decimal(main_tb['totals']['period_debit']), Decimal('113'))
        self.assertEqual(
            Decimal(tax_tb['totals']['period_debit']),
            Decimal(tax_tb['totals']['period_credit']),
        )
        self.assertEqual(Decimal(tax_tb['totals']['period_debit']), Decimal('133'))
        expense_id = Account.objects.get(standard='cas2024', code='6601').pk
        self.assertFalse(any(row['account_id'] == expense_id for row in main_tb['rows']))
        self.assertTrue(any(row['account_id'] == expense_id for row in tax_tb['rows']))
        self.assertEqual(adjustment.doc_status, DocStatus.COMPLETED)


class MultiLedgerApiTest(MultiLedgerTestBase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.source = make_journal(cls.main, cls.cny, [
            ('cas2024', '1002', Decimal('100'), Decimal('0')),
            ('cas2024', '6001', Decimal('0'), Decimal('100')),
        ], operator=cls.admin)

    def test_bootstrap_endpoint(self):
        sb = AcctSchema.objects.create(
            name='小企业账套K', standard=Account.Standard.SMALL_BUSINESS,
            purpose=AcctSchema.Purpose.TAX, currency=self.cny,
        )
        res = self.client.post(f'/api/accounting/schemas/{sb.pk}/bootstrap/', {}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertGreater(res.data['accounts_created'], 60)
        self.assertEqual(res.data['defaults_applied'], len(coa.DEFAULT_CODES[sb.standard]))
        self.assertEqual(res.data['schema_name'], sb.name)

        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f'Token {self.plain_token.key}')
        res = client.post(f'/api/accounting/schemas/{sb.pk}/bootstrap/', {}, format='json')
        self.assertEqual(res.status_code, 403)

    def test_copy_endpoint(self):
        tax = self.make_secondary(name='税务账套L')
        res = self.client.post(
            f'/api/accounting/journals/{self.source.pk}/copy/',
            {'schema': tax.pk, 'post': True}, format='json',
        )
        self.assertEqual(res.status_code, 201, res.data)
        self.assertTrue(res.data['created'])
        payload = res.data['journal']
        self.assertEqual(payload['schema'], tax.pk)
        self.assertEqual(payload['schema_purpose'], 'tax')
        self.assertEqual(payload['copied_from'], self.source.pk)
        self.assertEqual(payload['posted'], Posted.POSTED)

        res = self.client.post(
            f'/api/accounting/journals/{self.source.pk}/copy/',
            {'schema': tax.pk}, format='json',
        )
        self.assertEqual(res.status_code, 200, res.data)
        self.assertFalse(res.data['created'])

        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f'Token {self.plain_token.key}')
        res = client.post(
            f'/api/accounting/journals/{self.source.pk}/copy/',
            {'schema': tax.pk}, format='json',
        )
        self.assertEqual(res.status_code, 403)

    def test_reports_accept_schema_param(self):
        tax = self.make_secondary(name='税务账套M')
        multiledger.copy_journal(self.source, tax, operator=self.admin, post=True)
        res = self.client.get(
            f'/api/accounting/reports/trial-balance/?schema={tax.pk}&year={YEAR}',
        )
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['schema_id'], tax.pk)
        self.assertEqual(res.data['schema_purpose'], 'tax')
        self.assertTrue(res.data['balanced'])
        res = self.client.get(
            f'/api/accounting/reports/income-statement/?schema={tax.pk}&year={YEAR}',
        )
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['schema_id'], tax.pk)
        res = self.client.get('/api/accounting/reports/trial-balance/?schema=999999')
        self.assertEqual(res.status_code, 400)

    def test_defaults_reject_cross_standard_account(self):
        sb = AcctSchema.objects.create(
            name='小企业账套N', standard=Account.Standard.SMALL_BUSINESS,
            purpose=AcctSchema.Purpose.TAX, currency=self.cny,
        )
        coa.apply_standard(sb)
        cas_cash = Account.objects.get(standard='cas2024', code='1001')
        res = self.client.put(
            f'/api/accounting/schemas/{sb.pk}/defaults/',
            {'defaults': {'cash': cas_cash.pk}}, format='json',
        )
        self.assertEqual(res.status_code, 400, res.data)
        sb_cash = Account.objects.get(standard='small_business', code='1001')
        res = self.client.put(
            f'/api/accounting/schemas/{sb.pk}/defaults/',
            {'defaults': {'cash': sb_cash.pk}}, format='json',
        )
        self.assertEqual(res.status_code, 200, res.data)

    def test_journal_list_filters_by_schema(self):
        tax = self.make_secondary(name='税务账套O')
        copy, _ = multiledger.copy_journal(self.source, tax, operator=self.admin, post=True)
        res = self.client.get(f'/api/accounting/journals/?schema={tax.pk}')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['count'], 1)
        self.assertEqual(res.data['results'][0]['id'], copy.pk)
        self.assertEqual(res.data['results'][0]['copied_from_no'], self.source.doc_no)
