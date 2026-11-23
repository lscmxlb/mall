"""M4-3 资产：分组/卡片/领用/折旧计提（直线法/工作量法）/处置与过账。"""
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

from . import services
from .models import Asset, AssetGroup, DepreciationRun

User = get_user_model()
TODAY = timezone.localdate()
PERIOD = TODAY.strftime('%Y%m')


class AssetBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_superuser('ast_admin', 'ast@test.com', 'pwd12345')
        cls.admin_token = Token.objects.create(user=cls.admin)
        cls.plain = User.objects.create_user('ast_user', 'ast2@test.com', 'pwd12345')
        cls.plain_token = Token.objects.create(user=cls.plain)
        ensure_year_periods(TODAY.year)

    def api(self, token=None):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f'Token {(token or self.admin_token).key}')
        return client

    def make_group(self, **kwargs):
        defaults = dict(
            code='IT-EQ', name='IT 设备', useful_life_months=12,
            salvage_rate=Decimal('0'), operator=self.admin,
        )
        defaults.update(kwargs)
        return services.create_group(**defaults)

    def make_asset(self, **kwargs):
        defaults = dict(
            name='笔记本电脑', cost=Decimal('1200.00'), useful_life_months=12,
            operator=self.admin, activate=True,
        )
        defaults.update(kwargs)
        return services.create_asset(**defaults)


class AssetMasterTests(AssetBase):
    def test_create_group_and_asset_defaults(self):
        group = self.make_group(salvage_rate=Decimal('0.1'))
        asset = self.make_asset(group=group)
        asset.refresh_from_db()
        self.assertTrue(asset.code.startswith('AS'))
        self.assertEqual(asset.status, Asset.Status.IN_SERVICE)
        self.assertEqual(asset.useful_life_months, 12)
        self.assertEqual(asset.salvage_value, Decimal('120.00'))
        self.assertEqual(asset.depreciable_base, Decimal('1080.00'))
        self.assertEqual(asset.monthly_depreciation, Decimal('90.00'))

    def test_group_code_unique_and_delete_guard(self):
        group = self.make_group()
        with self.assertRaisesMessage(ValueError, '分组编码已存在'):
            self.make_group()
        asset = self.make_asset(group=group, activate=False)
        with self.assertRaisesMessage(ValueError, '分组下存在资产'):
            services.delete_group(group)
        services.delete_asset(asset)
        services.delete_group(group)
        self.assertFalse(AssetGroup.objects.filter(code='IT-EQ').exists())

    def test_asset_validation(self):
        with self.assertRaisesMessage(ValueError, '资产原值必须大于 0'):
            self.make_asset(cost=0)
        with self.assertRaisesMessage(ValueError, '残值应大于等于 0 且小于原值'):
            self.make_asset(cost=Decimal('100'), salvage_value=Decimal('100'))
        asset = self.make_asset(activate=False)
        services.activate_asset(asset)
        asset.refresh_from_db()
        self.assertEqual(asset.status, Asset.Status.IN_SERVICE)
        with self.assertRaisesMessage(ValueError, '仅在用前（草稿）资产可以删除'):
            services.delete_asset(asset)

    def test_delivery_and_return(self):
        asset = self.make_asset()
        delivery = services.deliver_asset(asset, employee=self.plain)
        self.assertTrue(delivery.code.startswith('ADL'))
        with self.assertRaisesMessage(ValueError, '资产已领用未归还'):
            services.deliver_asset(asset, employee=self.plain)
        services.return_asset(delivery)
        delivery.refresh_from_db()
        self.assertEqual(delivery.status, 'returned')
        services.deliver_asset(asset, employee=self.plain)

    def test_registration_unique(self):
        asset = self.make_asset()
        services.add_registration(asset, registration_no='SN-001', provider='联想')
        with self.assertRaisesMessage(ValueError, '已存在相同注册编号'):
            services.add_registration(asset, registration_no='SN-001')


class DepreciationTests(AssetBase):
    def test_straight_line_preview_and_complete(self):
        asset = self.make_asset()
        preview = services.preview_depreciation(PERIOD)
        self.assertEqual(preview['total_amount'], '100.00')
        self.assertEqual(len(preview['rows']), 1)

        run = services.create_depreciation_run(PERIOD, operator=self.admin)
        self.assertTrue(run.code.startswith('DEP'))
        self.assertEqual(run.total_amount, Decimal('100.00'))
        self.assertEqual(run.lines.count(), 1)

        apply_action(run, DocAction.COMPLETE, operator=self.admin)
        run.refresh_from_db()
        asset.refresh_from_db()
        self.assertEqual(run.doc_status, DocStatus.COMPLETED)
        self.assertEqual(run.posted, Posted.POSTED)
        self.assertEqual(asset.accumulated_depreciation, Decimal('100.00'))
        self.assertEqual(asset.last_depreciation_period, PERIOD)
        self.assertEqual(asset.net_book_value, Decimal('1100.00'))

        fact = Fact.objects.get(
            doc_type='asset_depreciation', doc_id=run.pk, kind=Fact.Kind.ORIGINAL)
        debit = sum(line.amount_acct_dr for line in fact.lines.all())
        credit = sum(line.amount_acct_cr for line in fact.lines.all())
        self.assertEqual(debit, Decimal('100.00'))
        self.assertEqual(credit, Decimal('100.00'))
        expense = SchemaDefaultAccount.objects.get(
            schema=fact.schema, key='depreciation_expense').account
        self.assertEqual(
            sum(line.amount_acct_dr for line in fact.lines.filter(account=expense)),
            Decimal('100.00'),
        )

    def test_duplicate_period_rejected(self):
        self.make_asset()
        services.create_depreciation_run(PERIOD, operator=self.admin)
        with self.assertRaisesMessage(ValueError, '已存在折旧计提单'):
            services.create_depreciation_run(PERIOD, operator=self.admin)

    def test_same_period_excluded_after_run(self):
        self.make_asset()
        services.create_depreciation_run(PERIOD, operator=self.admin)
        preview = services.preview_depreciation(PERIOD)
        self.assertEqual(preview['rows'], [])

    def test_monthly_run_idempotent(self):
        asset = self.make_asset()
        first = services.run_monthly_depreciation(PERIOD, operator=self.admin)
        second = services.run_monthly_depreciation(PERIOD, operator=self.admin)
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(DepreciationRun.objects.count(), 1)
        asset.refresh_from_db()
        self.assertEqual(asset.accumulated_depreciation, Decimal('100.00'))

    def test_void_reverses_accumulation_and_fact(self):
        asset = self.make_asset()
        run = services.run_monthly_depreciation(PERIOD, operator=self.admin)
        run = apply_action(run, DocAction.VOID, operator=self.admin)
        run.refresh_from_db()
        asset.refresh_from_db()
        self.assertEqual(run.doc_status, DocStatus.REVERSED)
        self.assertEqual(asset.accumulated_depreciation, Decimal('0.00'))
        self.assertEqual(asset.last_depreciation_period, '')
        self.assertTrue(Fact.objects.filter(
            doc_type='asset_depreciation', doc_id=run.pk,
            kind=Fact.Kind.REVERSAL).exists())

    def test_units_of_production_method(self):
        asset = self.make_asset(
            cost=Decimal('1000.00'), method=AssetGroup.Method.UNITS,
            total_units=Decimal('100'), useful_life_months=60,
        )
        run = services.create_depreciation_run(
            PERIOD, units_by_asset={asset.pk: Decimal('5')}, operator=self.admin,
        )
        line = run.lines.get()
        self.assertEqual(line.units, Decimal('5'))
        self.assertEqual(line.amount, Decimal('50.00'))
        apply_action(run, DocAction.COMPLETE, operator=self.admin)
        asset.refresh_from_db()
        self.assertEqual(asset.accumulated_depreciation, Decimal('50.00'))

    def test_double_declining_switches_to_straight_line(self):
        asset = self.make_asset(
            cost=Decimal('120000.00'), salvage_value=Decimal('6000.00'),
            useful_life_months=60, method=AssetGroup.Method.DOUBLE_DECLINING,
        )
        # 首月：期初净值 120000 × 2 / 60 = 4000
        self.assertEqual(services._depreciation_amount(asset), Decimal('4000.00'))
        # 已提 36 个月后进入最后两年：按（净值-残值）/剩余月数 转直线
        Asset.objects.filter(pk=asset.pk).update(
            depreciated_months=36, accumulated_depreciation=Decimal('100000.00'),
        )
        asset.refresh_from_db()
        self.assertEqual(services._depreciation_amount(asset), Decimal('583.33'))
        # 到期不再计提
        Asset.objects.filter(pk=asset.pk).update(depreciated_months=60)
        asset.refresh_from_db()
        self.assertEqual(services._depreciation_amount(asset), Decimal('0.00'))

    def test_sum_of_years_digits(self):
        asset = self.make_asset(
            cost=Decimal('120000.00'), salvage_value=Decimal('6000.00'),
            useful_life_months=60, method=AssetGroup.Method.SUM_OF_YEARS,
        )
        # 5 年总和 15：首年 114000×5/15/12
        self.assertEqual(services._depreciation_amount(asset), Decimal('3166.67'))
        Asset.objects.filter(pk=asset.pk).update(depreciated_months=12)
        asset.refresh_from_db()
        self.assertEqual(services._depreciation_amount(asset), Decimal('2533.33'))
        Asset.objects.filter(pk=asset.pk).update(depreciated_months=48)
        asset.refresh_from_db()
        self.assertEqual(services._depreciation_amount(asset), Decimal('633.33'))
        Asset.objects.filter(pk=asset.pk).update(depreciated_months=60)
        asset.refresh_from_db()
        self.assertEqual(services._depreciation_amount(asset), Decimal('0.00'))

    def test_run_increments_and_void_restores_depreciated_months(self):
        asset = self.make_asset(
            cost=Decimal('120000.00'), salvage_value=Decimal('6000.00'),
            useful_life_months=60, method=AssetGroup.Method.DOUBLE_DECLINING,
        )
        run = services.run_monthly_depreciation(PERIOD, operator=self.admin)
        asset.refresh_from_db()
        self.assertEqual(asset.depreciated_months, 1)
        self.assertEqual(asset.accumulated_depreciation, Decimal('4000.00'))
        apply_action(run, DocAction.VOID, operator=self.admin)
        asset.refresh_from_db()
        self.assertEqual(asset.depreciated_months, 0)
        self.assertEqual(asset.accumulated_depreciation, Decimal('0.00'))

    def test_fully_depreciated_assets_skipped(self):
        asset = self.make_asset(cost=Decimal('100.00'))
        Asset.objects.filter(pk=asset.pk).update(
            accumulated_depreciation=Decimal('100.00'),
            last_depreciation_period='200001',
        )
        with self.assertRaisesMessage(ValueError, '无可计提资产'):
            services.create_depreciation_run(PERIOD, operator=self.admin)


class RetirementTests(AssetBase):
    def _depreciated_asset(self, accumulated='200.00'):
        asset = self.make_asset(cost=Decimal('1000.00'), useful_life_months=60)
        Asset.objects.filter(pk=asset.pk).update(
            accumulated_depreciation=Decimal(accumulated),
            last_depreciation_period='200001',
        )
        asset.refresh_from_db()
        return asset

    def test_retirement_gain(self):
        asset = self._depreciated_asset()
        retirement = services.create_retirement(
            asset, proceeds=Decimal('900.00'), reason='出售', operator=self.admin)
        self.assertTrue(retirement.code.startswith('ART'))
        self.assertEqual(retirement.gain_loss, Decimal('100.00'))
        apply_action(retirement, DocAction.COMPLETE, operator=self.admin)
        retirement.refresh_from_db()
        asset.refresh_from_db()
        self.assertEqual(retirement.posted, Posted.POSTED)
        self.assertEqual(asset.status, Asset.Status.RETIRED)
        self.assertEqual(asset.retired_date, retirement.doc_date)

        fact = Fact.objects.get(
            doc_type='asset_retirement', doc_id=retirement.pk, kind=Fact.Kind.ORIGINAL)
        self.assertEqual(
            sum(line.amount_acct_dr for line in fact.lines.all()), Decimal('1100.00'))
        self.assertEqual(
            sum(line.amount_acct_cr for line in fact.lines.all()), Decimal('1100.00'))
        gain = SchemaDefaultAccount.objects.get(
            schema=fact.schema, key='disposal_gain_loss').account
        self.assertEqual(
            sum(line.amount_acct_cr for line in fact.lines.filter(account=gain)),
            Decimal('100.00'),
        )

    def test_retirement_loss(self):
        asset = self._depreciated_asset()
        retirement = services.create_retirement(
            asset, proceeds=Decimal('500.00'), operator=self.admin)
        self.assertEqual(retirement.gain_loss, Decimal('-300.00'))
        apply_action(retirement, DocAction.COMPLETE, operator=self.admin)
        fact = Fact.objects.get(
            doc_type='asset_retirement', doc_id=retirement.pk, kind=Fact.Kind.ORIGINAL)
        loss = SchemaDefaultAccount.objects.get(
            schema=fact.schema, key='disposal_gain_loss').account
        self.assertEqual(
            sum(line.amount_acct_dr for line in fact.lines.filter(account=loss)),
            Decimal('300.00'),
        )

    def test_retirement_guards(self):
        asset = self._depreciated_asset()
        first = services.create_retirement(asset, proceeds=0, operator=self.admin)
        apply_action(first, DocAction.COMPLETE, operator=self.admin)
        with self.assertRaisesMessage(ValueError, '仅在用资产可以处置'):
            services.create_retirement(asset, proceeds=0, operator=self.admin)

        # 有人把资产状态改回在用后，已有完成处置单仍应阻止再次处置过账
        Asset.objects.filter(pk=asset.pk).update(status=Asset.Status.IN_SERVICE)
        asset.refresh_from_db()
        second = services.create_retirement(asset, proceeds=0, operator=self.admin)
        with self.assertRaisesMessage(ValueError, '已有处置中的单据'):
            apply_action(second, DocAction.COMPLETE, operator=self.admin)

    def test_retirement_reverse_restores_asset(self):
        asset = self._depreciated_asset()
        retirement = services.create_retirement(
            asset, proceeds=Decimal('900.00'), operator=self.admin)
        retirement = apply_action(retirement, DocAction.COMPLETE, operator=self.admin)
        retirement = apply_action(retirement, DocAction.VOID, operator=self.admin)
        retirement.refresh_from_db()
        asset.refresh_from_db()
        self.assertEqual(retirement.doc_status, DocStatus.REVERSED)
        self.assertEqual(asset.status, Asset.Status.IN_SERVICE)
        self.assertIsNone(asset.retired_date)
        self.assertTrue(Fact.objects.filter(
            doc_type='asset_retirement', doc_id=retirement.pk,
            kind=Fact.Kind.REVERSAL).exists())

    def test_retired_asset_cannot_be_edited(self):
        asset = self._depreciated_asset()
        retirement = services.create_retirement(asset, proceeds=0, operator=self.admin)
        apply_action(retirement, DocAction.COMPLETE, operator=self.admin)
        asset.refresh_from_db()
        with self.assertRaisesMessage(ValueError, '已处置资产不能编辑'):
            services.update_asset(asset, name='改名')


class AssetApiTests(AssetBase):
    def test_plain_user_forbidden(self):
        response = self.api(self.plain_token).get('/api/asset/assets/')
        self.assertEqual(response.status_code, 403)

    def test_admin_crud_flow(self):
        client = self.api()
        response = client.post('/api/asset/groups/create/', {
            'code': 'VEH', 'name': '车辆', 'useful_life_months': 48,
        }, format='json')
        self.assertEqual(response.status_code, 201)
        group_id = response.json()['id']

        response = client.post('/api/asset/assets/create/', {
            'name': '货车', 'cost': '240000.00', 'group_id': group_id,
            'activate': True,
        }, format='json')
        self.assertEqual(response.status_code, 201)
        asset_id = response.json()['id']

        response = client.get('/api/asset/assets/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['count'], 1)

        response = client.get('/api/asset/depreciations/preview/', {'period': PERIOD})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['total_amount'], '5000.00')

        response = client.post('/api/asset/depreciations/create/', {
            'period': PERIOD,
        }, format='json')
        self.assertEqual(response.status_code, 201)
        run_id = response.json()['id']

        response = client.post(f'/api/asset/depreciations/{run_id}/complete/', {},
                               format='json')
        self.assertEqual(response.status_code, 200)
        response = client.get(f'/api/asset/assets/{asset_id}/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['accumulated_depreciation'], '5000.00')

        response = client.post('/api/asset/retirements/create/', {
            'asset_id': asset_id, 'proceeds': '200000.00', 'reason': '转售',
        }, format='json')
        self.assertEqual(response.status_code, 201)
        retirement_id = response.json()['id']
        response = client.post(f'/api/asset/retirements/{retirement_id}/complete/', {},
                               format='json')
        self.assertEqual(response.status_code, 200)

    def test_invalid_period_rejected(self):
        response = self.api().get('/api/asset/depreciations/preview/', {'period': '2026-11'})
        self.assertEqual(response.status_code, 400)
