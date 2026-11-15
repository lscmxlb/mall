"""财务会计主数据：科目 / 会计方案 / 期间（spec §5.2）。"""
from datetime import date

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from accounting import services
from accounting.models import Account, AcctSchema, Period, PeriodControl, SchemaDefaultAccount
from common_doc.models import Currency

User = get_user_model()


class AccountModelTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.asset = Account.objects.create(code='9001', name='测试资产', account_type=Account.Type.ASSET)
        cls.liability = Account.objects.create(code='9002', name='测试负债', account_type=Account.Type.LIABILITY)

    def test_direction_derived_by_type(self):
        self.assertEqual(self.asset.direction, Account.Direction.DEBIT)
        self.assertEqual(self.liability.direction, Account.Direction.CREDIT)
        revenue = Account.objects.create(code='9003', name='测试收入', account_type=Account.Type.REVENUE)
        self.assertEqual(revenue.direction, Account.Direction.CREDIT)

    def test_explicit_direction_kept(self):
        contra = Account.objects.create(
            code='9004', name='测试备抵', account_type=Account.Type.ASSET,
            direction=Account.Direction.CREDIT,
        )
        self.assertEqual(contra.direction, Account.Direction.CREDIT)

    def test_parent_type_must_match(self):
        child = Account(code='900101', name='测试负债明细', account_type=Account.Type.LIABILITY, parent=self.asset)
        with self.assertRaises(ValidationError):
            child.full_clean()

    def test_self_parent_rejected(self):
        self.asset.parent = self.asset
        with self.assertRaises(ValidationError):
            self.asset.full_clean()

    def test_cycle_rejected(self):
        parent = Account.objects.create(code='9901', name='测试父级', account_type=Account.Type.EXPENSE)
        child = Account.objects.create(
            code='990101', name='测试子级', account_type=Account.Type.EXPENSE, parent=parent,
        )
        parent.parent = child
        with self.assertRaises(ValidationError):
            parent.full_clean()


class SchemaTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.cny = Currency.objects.get(code='CNY')
        cls.main = AcctSchema.objects.get(name='主账套')

    def test_seed_chart_loaded(self):
        self.assertGreaterEqual(Account.objects.count(), 100)
        self.assertTrue(Account.objects.filter(code='1001').exists())
        receivable = Account.objects.get(code='1122')
        self.assertFalse(receivable.is_summary)
        self.assertEqual(Account.objects.get(code='2202').is_summary, True)

    def test_seed_default_mapping(self):
        self.assertEqual(services.resolve_account(self.main, SchemaDefaultAccount.Key.INVENTORY).code, '1405')
        self.assertEqual(services.resolve_account(self.main, SchemaDefaultAccount.Key.TAX_INPUT).code, '22210101')
        self.assertEqual(
            services.default_schema().pk, self.main.pk,
        )

    def test_single_default_schema(self):
        other = AcctSchema.objects.create(
            name='管理账套', currency=self.cny, is_default=True,
        )
        self.main.refresh_from_db()
        self.assertFalse(self.main.is_default)
        self.assertTrue(other.is_default)
        services.default_schema()
        self.assertTrue(AcctSchema.objects.get(pk=other.pk).is_default)

    def test_summary_account_rejected_as_default(self):
        summary = Account.objects.get(code='2202')
        mapping = SchemaDefaultAccount(schema=self.main, key=SchemaDefaultAccount.Key.GRIR, account=summary)
        with self.assertRaises(ValidationError):
            mapping.full_clean()

    def test_inactive_account_rejected_as_default(self):
        account = Account.objects.create(
            code='9902', name='停用科目', account_type=Account.Type.EXPENSE, is_active=False,
        )
        mapping = SchemaDefaultAccount(schema=self.main, key=SchemaDefaultAccount.Key.ROUNDING, account=account)
        with self.assertRaises(ValidationError):
            mapping.full_clean()

    def test_resolve_missing_key(self):
        other = AcctSchema.objects.create(name='空账套', currency=self.cny)
        with self.assertRaises(services.AccountingError):
            services.resolve_account(other, SchemaDefaultAccount.Key.CASH)

    def test_account_tree(self):
        parent = Account.objects.create(code='9701', name='树测试父级', account_type=Account.Type.EXPENSE)
        Account.objects.create(code='970101', name='树测试子级', account_type=Account.Type.EXPENSE, parent=parent)
        Account.objects.create(code='9702', name='树测试根级', account_type=Account.Type.EXPENSE)
        tree = services.account_tree(Account.objects.filter(code__startswith='970'))
        self.assertEqual([node['code'] for node in tree], ['9701', '9702'])
        self.assertEqual([child['code'] for child in tree[0]['children']], ['970101'])


class PeriodTest(TestCase):
    YEAR = 2031

    def test_ensure_year_idempotent(self):
        created = services.ensure_year_periods(self.YEAR)
        self.assertEqual(len(created), 12)
        self.assertEqual(services.ensure_year_periods(self.YEAR), [])
        self.assertEqual(Period.objects.filter(year=self.YEAR).count(), 12)
        feb = Period.objects.get(year=self.YEAR, period_no=2)
        self.assertEqual(feb.end_date, date(self.YEAR, 2, 28))
        jan = Period.objects.get(year=self.YEAR, period_no=1)
        self.assertEqual((jan.start_date, jan.end_date), (date(self.YEAR, 1, 1), date(self.YEAR, 1, 31)))

    def test_ensure_year_invalid(self):
        with self.assertRaises(services.AccountingError):
            services.ensure_year_periods(1899)

    def test_period_for_date_auto_creates(self):
        period = services.period_for_date(date(self.YEAR + 1, 7, 5))
        self.assertEqual((period.year, period.period_no), (self.YEAR + 1, 7))

    def test_close_reopen_and_permanent(self):
        services.ensure_year_periods(self.YEAR)
        period = Period.objects.get(year=self.YEAR, period_no=3)
        services.close_period(period)
        period.refresh_from_db()
        self.assertEqual(period.status, Period.Status.CLOSED)
        with self.assertRaises(services.AccountingError):
            services.close_period(period)
        with self.assertRaises(services.AccountingError):
            services.period_is_open(date(self.YEAR, 3, 10))
        services.reopen_period(period)
        period.refresh_from_db()
        self.assertEqual(period.status, Period.Status.OPEN)
        services.permanently_close_period(period)
        period.refresh_from_db()
        self.assertEqual(period.status, Period.Status.PERMANENTLY_CLOSED)
        with self.assertRaises(services.AccountingError):
            services.reopen_period(period)
        with self.assertRaises(services.AccountingError):
            services.close_period(period)

    def test_doc_type_control_overrides_period(self):
        services.ensure_year_periods(self.YEAR)
        period = Period.objects.get(year=self.YEAR, period_no=4)
        PeriodControl.objects.create(period=period, doc_type='purchase_invoice', status=PeriodControl.Status.CLOSED)
        self.assertFalse(period.is_open_for('purchase_invoice'))
        self.assertTrue(period.is_open_for('sales_invoice'))
        self.assertTrue(period.is_open_for())
        PeriodControl.objects.filter(period=period, doc_type='purchase_invoice').update(
            status=PeriodControl.Status.OPEN,
        )
        self.assertTrue(period.is_open_for('purchase_invoice'))
        services.close_period(period)
        self.assertFalse(period.is_open_for())


class AccountingApiTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_superuser('acct_admin', 'acct@test.com', 'pwd12345')
        cls.admin_token = Token.objects.create(user=cls.admin)
        cls.plain = User.objects.create_user('acct_plain', 'plain@test.com', 'pwd12345')
        cls.plain_token = Token.objects.create(user=cls.plain)

    def setUp(self):
        self.client = APIClient()
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {self.admin_token.key}')

    def test_unauthenticated_401(self):
        res = APIClient().get('/api/accounting/accounts/')
        self.assertEqual(res.status_code, 401)

    def test_missing_permission_403(self):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f'Token {self.plain_token.key}')
        res = client.post('/api/accounting/accounts/create/', {'code': '9801', 'name': 'x', 'account_type': 'expense'})
        self.assertEqual(res.status_code, 403)

    def test_account_crud(self):
        res = self.client.post(
            '/api/accounting/accounts/create/',
            {'code': '9801', 'name': '测试费用', 'account_type': 'expense'},
        )
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data['direction'], 'debit')
        pk = res.data['id']
        res = self.client.patch(f'/api/accounting/accounts/{pk}/', {'name': '测试费用改'})
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['name'], '测试费用改')
        res = self.client.delete(f'/api/accounting/accounts/{pk}/')
        self.assertEqual(res.status_code, 204)

    def test_account_tree_list(self):
        res = self.client.get('/api/accounting/accounts/?tree=1')
        self.assertEqual(res.status_code, 200)
        self.assertGreater(res.data['count'], 100)
        self.assertTrue(any(node['code'] == '1001' for node in res.data['results']))

    def test_account_delete_blocked_when_referenced(self):
        account = Account.objects.create(code='9802', name='引用科目', account_type=Account.Type.EXPENSE)
        schema = AcctSchema.objects.create(name='测试账套', currency=Currency.objects.get(code='CNY'))
        SchemaDefaultAccount.objects.create(
            schema=schema, key=SchemaDefaultAccount.Key.ROUNDING, account=account,
        )
        res = self.client.delete(f'/api/accounting/accounts/{account.pk}/')
        self.assertEqual(res.status_code, 400)

    def test_schema_list_and_defaults(self):
        res = self.client.get('/api/accounting/schemas/')
        self.assertEqual(res.status_code, 200)
        schema = next(row for row in res.data['results'] if row['is_default'])
        res = self.client.get(f"/api/accounting/schemas/{schema['id']}/defaults/")
        self.assertEqual(res.status_code, 200)
        self.assertGreaterEqual(len(res.data['results']), 20)

    def test_defaults_reject_summary_and_unknown_key(self):
        schema = AcctSchema.objects.get(name='主账套')
        summary = Account.objects.get(code='2202').pk
        res = self.client.put(
            f'/api/accounting/schemas/{schema.pk}/defaults/',
            {'defaults': {'grir': summary}}, format='json',
        )
        self.assertEqual(res.status_code, 400)
        res = self.client.put(
            f'/api/accounting/schemas/{schema.pk}/defaults/',
            {'defaults': {'not_a_key': summary}}, format='json',
        )
        self.assertEqual(res.status_code, 400)

    def test_period_ensure_and_actions(self):
        res = self.client.post('/api/accounting/periods/ensure-year/', {'year': 2032}, format='json')
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data['created'], 12)
        res = self.client.get('/api/accounting/periods/?year=2032')
        self.assertEqual(len(res.data['results']), 12)
        period = Period.objects.get(year=2032, period_no=1)
        res = self.client.post(f'/api/accounting/periods/{period.pk}/action/', {'action': 'close'}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['status'], 'closed')
        res = self.client.post(
            f'/api/accounting/periods/{period.pk}/controls/',
            {'doc_type': 'purchase_invoice', 'status': 'open'}, format='json',
        )
        self.assertEqual(res.status_code, 200)
        period.refresh_from_db()
        self.assertTrue(period.is_open_for('purchase_invoice'))
