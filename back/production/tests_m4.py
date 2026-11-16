"""M4-1 生产增强：独立需求 / 销售预测 / 资源排程 / MRP 净需求 / DocProduction 过账。"""
from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db.models import Sum
from django.test import TestCase
from django.utils import timezone
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from accounting.models import Fact, SchemaDefaultAccount
from accounting.services import ensure_year_periods
from common_doc.doc_status import Posted
from partners.models import BusinessPartner
from products.models import Product
from products.services import ensure_default_sku
from purchase.models import PurchaseOrder, PurchaseOrderItem
from warehouse.models import Replenish, Warehouse
from warehouse.services import record_movement

from . import costing, planning, services
from .models import Demand, Forecast, ProductionOrder, Resource, ResourceAssignment
from .posting import post_production

User = get_user_model()
TODAY = timezone.localdate()


def _make_sku(product, price='10.00'):
    return ensure_default_sku(product, price=price)


class PlanningBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_superuser('m4_admin', 'm4@test.com', 'pwd12345')
        cls.admin_token = Token.objects.create(user=cls.admin)
        cls.warehouse = Warehouse.objects.create(name='计划仓', code='M4-WH', is_default=True)

        cls.raw_product = Product.objects.create(
            title='原料 M4', slug='m4-raw', content='', status='published',
        )
        cls.raw_sku = _make_sku(cls.raw_product)
        cls.raw_sku.cost = Decimal('5.00')
        cls.raw_sku.save(update_fields=['cost'])
        record_movement(
            sku=cls.raw_sku, warehouse=cls.warehouse, biz_type='purchase_in',
            quantity=100, unit_cost=Decimal('5.00'), operator=cls.admin, remark='M4 备料',
        )

        cls.fg_product = Product.objects.create(
            title='成品 M4', slug='m4-fg', content='', status='published',
        )
        cls.fg_sku = _make_sku(cls.fg_product, price='30.00')
        cls.bom = services.create_bom(
            sku=cls.fg_sku,
            items=[{'sku': cls.raw_sku, 'quantity': Decimal('2'), 'loss_rate': Decimal('0')}],
            operator=cls.admin,
        )
        services.activate_bom(cls.bom, operator=cls.admin)

        cls.buy_product = Product.objects.create(
            title='外购件 M4', slug='m4-buy', content='', status='published',
        )
        cls.buy_sku = _make_sku(cls.buy_product)
        cls.buy_sku.cost = Decimal('8.00')
        cls.buy_sku.save(update_fields=['cost'])
        record_movement(
            sku=cls.buy_sku, warehouse=cls.warehouse, biz_type='purchase_in',
            quantity=3, unit_cost=Decimal('8.00'), operator=cls.admin, remark='M4 外购备货',
        )

        cls.supplier = BusinessPartner.objects.create(
            name='M4 供应商', type=BusinessPartner.Type.SUPPLIER,
        )

    def api(self):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f'Token {self.admin_token.key}')
        return client


class DemandTests(PlanningBase):
    def test_create_demand_number_and_lines(self):
        demand = planning.create_demand(
            lines=[
                {'sku': self.buy_sku, 'quantity': 5, 'required_date': TODAY + timedelta(days=3)},
                {'sku': self.raw_sku, 'quantity': 2},
            ],
            warehouse=self.warehouse, operator=self.admin, note='M4 测试',
        )
        self.assertTrue(demand.code.startswith('DM'))
        self.assertEqual(demand.status, Demand.Status.DRAFT)
        self.assertEqual(demand.lines.count(), 2)
        self.assertEqual(demand.lines.first().required_date, demand.demand_date)

    def test_demand_rejects_empty_and_duplicate_lines(self):
        with self.assertRaisesMessage(ValueError, '至少需要一条明细'):
            planning.create_demand(lines=[], warehouse=self.warehouse, operator=self.admin)
        with self.assertRaisesMessage(ValueError, '同一 SKU 不能重复出现'):
            planning.create_demand(
                lines=[
                    {'sku': self.buy_sku, 'quantity': 1},
                    {'sku': self.buy_sku, 'quantity': 2},
                ],
                warehouse=self.warehouse, operator=self.admin,
            )
        with self.assertRaisesMessage(ValueError, '数量必须大于 0'):
            planning.create_demand(
                lines=[{'sku': self.buy_sku, 'quantity': 0}],
                warehouse=self.warehouse, operator=self.admin,
            )

    def test_demand_lifecycle_and_guards(self):
        demand = planning.create_demand(
            lines=[{'sku': self.buy_sku, 'quantity': 4}],
            warehouse=self.warehouse, operator=self.admin,
        )
        planning.activate_demand(demand)
        demand.refresh_from_db()
        self.assertEqual(demand.status, Demand.Status.ACTIVE)
        with self.assertRaisesMessage(ValueError, '仅草稿状态的独立需求可以编辑'):
            planning.update_demand(demand, note='x')
        with self.assertRaisesMessage(ValueError, '仅草稿状态的独立需求可以删除'):
            planning.delete_demand(demand)
        planning.close_demand(demand)
        demand.refresh_from_db()
        self.assertEqual(demand.status, Demand.Status.CLOSED)

    def test_empty_demand_cannot_activate(self):
        demand = Demand.objects.create(
            code='DM-TEST-1', demand_date=TODAY, warehouse=self.warehouse,
        )
        with self.assertRaisesMessage(ValueError, '空需求单不能生效'):
            planning.activate_demand(demand)


class ForecastTests(PlanningBase):
    def test_create_forecast_and_period_validation(self):
        forecast = planning.create_forecast(
            lines=[{'sku': self.fg_sku, 'quantity': 8}],
            period_start=TODAY, period_end=TODAY + timedelta(days=30),
            operator=self.admin,
        )
        self.assertTrue(forecast.code.startswith('FC'))
        self.assertEqual(forecast.lines.count(), 1)
        with self.assertRaisesMessage(ValueError, '不能早于开始日期'):
            planning.create_forecast(
                lines=[{'sku': self.fg_sku, 'quantity': 1}],
                period_start=TODAY, period_end=TODAY - timedelta(days=1),
                operator=self.admin,
            )

    def test_forecast_status_and_delete_guard(self):
        forecast = planning.create_forecast(
            lines=[{'sku': self.fg_sku, 'quantity': 3}],
            period_start=TODAY, period_end=TODAY + timedelta(days=7),
            operator=self.admin,
        )
        planning.activate_forecast(forecast)
        forecast.refresh_from_db()
        self.assertEqual(forecast.status, Forecast.Status.ACTIVE)
        with self.assertRaisesMessage(ValueError, '仅草稿状态的预测可以删除'):
            planning.delete_forecast(forecast)
        planning.close_forecast(forecast)
        forecast.refresh_from_db()
        self.assertEqual(forecast.status, Forecast.Status.CLOSED)


class ResourceTests(PlanningBase):
    def _order(self):
        return services.create_order(
            sku=self.fg_sku, quantity=2, operator=self.admin,
            warehouse=self.warehouse, order_date=TODAY,
        )

    def test_create_resource_and_assignment(self):
        resource = planning.create_resource(
            name='注塑机 A', daily_capacity='8', resource_type='machine',
            warehouse=self.warehouse, note='',
        )
        self.assertTrue(resource.code.startswith('RS'))
        order = self._order()
        assignment = planning.assign_resource(
            resource=resource, order=order, start_date=TODAY,
            end_date=TODAY + timedelta(days=2), hours_per_day=Decimal('4'), operator=self.admin,
        )
        self.assertEqual(ResourceAssignment.objects.count(), 1)
        self.assertEqual(assignment.order_id, order.pk)

    def test_assignment_conflict_detected(self):
        resource = planning.create_resource(
            name='装配线 B', daily_capacity='8', resource_type='labor',
        )
        order1 = self._order()
        order2 = self._order()
        planning.assign_resource(
            resource=resource, order=order1, start_date=TODAY,
            end_date=TODAY + timedelta(days=1), hours_per_day=Decimal('5'),
        )
        with self.assertRaisesMessage(ValueError, '资源冲突'):
            planning.assign_resource(
                resource=resource, order=order2, start_date=TODAY,
                end_date=TODAY + timedelta(days=1), hours_per_day=Decimal('4'),
            )
        # 不重叠区间可排
        later = planning.assign_resource(
            resource=resource, order=order2, start_date=TODAY + timedelta(days=2),
            end_date=TODAY + timedelta(days=3), hours_per_day=Decimal('6'),
        )
        self.assertIsNotNone(later.pk)

    def test_assignment_rejects_bad_ranges_and_inactive_resource(self):
        resource = planning.create_resource(name='闲置设备', daily_capacity='8')
        order = self._order()
        with self.assertRaisesMessage(ValueError, '结束日期不能早于开始日期'):
            planning.assign_resource(
                resource=resource, order=order, start_date=TODAY,
                end_date=TODAY - timedelta(days=1), hours_per_day=Decimal('2'),
            )
        with self.assertRaisesMessage(ValueError, '日投入工时必须大于 0'):
            planning.assign_resource(
                resource=resource, order=order, start_date=TODAY,
                end_date=TODAY, hours_per_day=Decimal('0'),
            )
        resource.is_active = False
        resource.save(update_fields=['is_active'])
        with self.assertRaisesMessage(ValueError, '资源已停用'):
            planning.assign_resource(
                resource=resource, order=order, start_date=TODAY,
                end_date=TODAY, hours_per_day=Decimal('1'),
            )

    def test_schedule_daily_loads(self):
        resource = planning.create_resource(name='负荷设备', daily_capacity='10')
        order = self._order()
        planning.assign_resource(
            resource=resource, order=order, start_date=TODAY,
            end_date=TODAY + timedelta(days=1), hours_per_day=Decimal('3'),
        )
        payload = planning.resource_schedule(resource)
        self.assertEqual(len(payload['daily_loads']), 2)
        self.assertEqual(payload['daily_loads'][0]['used'], Decimal('3'))


class MrpTests(PlanningBase):
    def test_net_requirement_purchase_action(self):
        demand = planning.create_demand(
            lines=[{'sku': self.buy_sku, 'quantity': 10}],
            warehouse=self.warehouse, operator=self.admin,
        )
        planning.activate_demand(demand)
        Replenish.objects.create(
            warehouse=self.warehouse, sku=self.buy_sku, safety_qty=2,
            min_qty=0, max_qty=0, reorder_point=0,
        )
        payload = planning.run_mrp(warehouse=self.warehouse, horizon_days=30)
        row = next(r for r in payload['rows'] if r['sku_id'] == self.buy_sku.pk)
        # 10 需求 + 2 安全 − 3 在库 = 9
        self.assertEqual(row['gross_qty'], 10)
        self.assertEqual(row['on_hand'], 3)
        self.assertEqual(row['safety_qty'], 2)
        self.assertEqual(row['net_qty'], 9)
        self.assertEqual(row['action'], 'purchase')
        self.assertEqual(payload['summary']['purchase'], 1)

    def test_in_transit_purchase_reduces_net(self):
        demand = planning.create_demand(
            lines=[{'sku': self.buy_sku, 'quantity': 10}],
            warehouse=self.warehouse, operator=self.admin,
        )
        planning.activate_demand(demand)
        po = PurchaseOrder.objects.create(
            code='PO-M4-TEST', partner=self.supplier, warehouse=self.warehouse,
            status=PurchaseOrder.Status.CONFIRMED, order_date=TODAY,
        )
        PurchaseOrderItem.objects.create(
            order=po, sku=self.buy_sku, quantity=4, unit_price=Decimal('8.00'),
        )
        payload = planning.run_mrp(warehouse=self.warehouse, horizon_days=30)
        row = next(r for r in payload['rows'] if r['sku_id'] == self.buy_sku.pk)
        self.assertEqual(row['in_transit_purchase'], 4)
        self.assertEqual(row['net_qty'], 3)

    def test_forecast_and_bom_gives_produce_action(self):
        forecast = planning.create_forecast(
            lines=[{'sku': self.fg_sku, 'quantity': 5}],
            period_start=TODAY, period_end=TODAY + timedelta(days=20),
            operator=self.admin,
        )
        planning.activate_forecast(forecast)
        payload = planning.run_mrp(warehouse=self.warehouse, horizon_days=30)
        row = next(r for r in payload['rows'] if r['sku_id'] == self.fg_sku.pk)
        self.assertEqual(row['forecast_qty'], 5)
        self.assertEqual(row['net_qty'], 5)
        self.assertEqual(row['action'], 'produce')

    def test_component_demand_and_production_supply(self):
        order = services.create_order(
            sku=self.fg_sku, quantity=2, operator=self.admin,
            warehouse=self.warehouse, order_date=TODAY,
        )
        services.confirm_order(order, operator=self.admin)
        order.refresh_from_db()
        self.assertEqual(order.status, ProductionOrder.Status.CONFIRMED)

        forecast = planning.create_forecast(
            lines=[{'sku': self.fg_sku, 'quantity': 1}],
            period_start=TODAY, period_end=TODAY + timedelta(days=10),
            operator=self.admin,
        )
        planning.activate_forecast(forecast)

        payload = planning.run_mrp(warehouse=self.warehouse, horizon_days=30)
        rows = {row['sku_id']: row for row in payload['rows']}
        # 2 个成品在制：原料需 4（在库 100 → 净 0）；成品预测 1 由在制供应 2 覆盖
        self.assertEqual(rows[self.raw_sku.pk]['production_qty'], 4)
        self.assertEqual(rows[self.raw_sku.pk]['net_qty'], 0)
        self.assertEqual(rows[self.fg_sku.pk]['forecast_qty'], 1)
        self.assertEqual(rows[self.fg_sku.pk]['in_transit_production'], 2)
        self.assertEqual(rows[self.fg_sku.pk]['net_qty'], 0)

    def test_forecast_consumed_by_independent_demand(self):
        demand = planning.create_demand(
            lines=[{
                'sku': self.fg_sku, 'quantity': 8,
                'required_date': TODAY + timedelta(days=3),
            }],
            warehouse=self.warehouse, operator=self.admin,
        )
        planning.activate_demand(demand)
        forecast = planning.create_forecast(
            lines=[{'sku': self.fg_sku, 'quantity': 7}],
            period_start=TODAY, period_end=TODAY + timedelta(days=20),
            operator=self.admin,
        )
        planning.activate_forecast(forecast)
        payload = planning.run_mrp(warehouse=self.warehouse, horizon_days=30)
        row = next(r for r in payload['rows'] if r['sku_id'] == self.fg_sku.pk)
        # 独立需求 8 先消化预测 7 → 预测剩余 0，毛需求 8
        self.assertEqual(row['demand_qty'], 8)
        self.assertEqual(row['forecast_qty'], 0)
        self.assertEqual(row['gross_qty'], 8)
        self.assertEqual(row['net_qty'], 8)
        self.assertEqual(row['action'], 'produce')

    def test_draft_docs_and_out_of_horizon_ignored(self):
        draft = planning.create_demand(
            lines=[{'sku': self.buy_sku, 'quantity': 50}],
            warehouse=self.warehouse, operator=self.admin,
        )
        far = planning.create_demand(
            lines=[{'sku': self.buy_sku, 'quantity': 50}],
            warehouse=self.warehouse, operator=self.admin,
        )
        planning.activate_demand(far)
        far.lines.update(required_date=TODAY + timedelta(days=200))
        payload = planning.run_mrp(warehouse=self.warehouse, horizon_days=30)
        self.assertEqual(payload['rows'], [])
        self.assertIsNotNone(draft.pk)

    def test_mrp_api_endpoints(self):
        demand = planning.create_demand(
            lines=[{'sku': self.buy_sku, 'quantity': 6}],
            warehouse=self.warehouse, operator=self.admin,
        )
        planning.activate_demand(demand)
        client = self.api()
        view = client.get('/api/production/mrp/', {'horizon_days': 30})
        self.assertEqual(view.status_code, 200)
        self.assertEqual(view.data['summary']['purchase'], 1)
        run = client.post('/api/production/mrp/run/', {'horizon_days': 30}, format='json')
        self.assertEqual(run.status_code, 200)
        row = next(r for r in run.data['rows'] if r['sku_id'] == self.buy_sku.pk)
        self.assertEqual(row['net_qty'], 3)


class ProductionPostingTests(PlanningBase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        ensure_year_periods(TODAY.year)

    def _completed_order(self):
        order = services.create_order(
            sku=self.fg_sku, quantity=10, operator=self.admin,
            warehouse=self.warehouse, order_date=TODAY,
        )
        services.confirm_order(order, operator=self.admin)
        order.refresh_from_db()
        line = order.lines.get()
        services.issue_materials(
            order, [{'line_id': line.id, 'quantity': line.required_quantity}],
            operator=self.admin,
        )
        costing.add_cost_line(
            order, cost_type='labor', amount='50', operator=self.admin, remark='M4 工费',
        )
        services.produce_output(order, quantity=10, operator=self.admin)
        order.refresh_from_db()
        return order

    def test_completion_posts_wip_entries(self):
        order = self._completed_order()
        self.assertEqual(order.status, ProductionOrder.Status.COMPLETED)
        self.assertEqual(order.posted, Posted.POSTED)

        fact = Fact.objects.get(doc_type='production', doc_id=order.pk)
        wip = SchemaDefaultAccount.objects.get(schema=fact.schema, key='production_wip').account
        inventory = SchemaDefaultAccount.objects.get(schema=fact.schema, key='inventory').account
        labor = SchemaDefaultAccount.objects.get(schema=fact.schema, key='labor_cost').account

        def total(account, field):
            return fact.lines.filter(account=account).aggregate(v=Sum(field))['v'] or Decimal('0')

        self.assertEqual(total(wip, 'amount_acct_dr'), Decimal('150.00'))   # 材料 100 + 工费 50
        self.assertEqual(total(wip, 'amount_acct_cr'), Decimal('150.00'))   # 产出结转
        self.assertEqual(total(inventory, 'amount_acct_cr'), Decimal('100.00'))
        self.assertEqual(total(inventory, 'amount_acct_dr'), Decimal('150.00'))
        self.assertEqual(total(labor, 'amount_acct_cr'), Decimal('50.00'))
        self.assertEqual(order.sku.cost, Decimal('15.00'))

    def test_posting_idempotent_and_manual_endpoint(self):
        order = self._completed_order()
        post_production(order, operator=self.admin)
        self.assertEqual(Fact.objects.filter(doc_type='production', doc_id=order.pk).count(), 1)
        client = self.api()
        response = client.post(f'/api/production/orders/{order.pk}/post/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Fact.objects.filter(doc_type='production', doc_id=order.pk).count(), 1)

    def test_unconfigured_accounting_leaves_error_then_retry(self):
        SchemaDefaultAccount.objects.filter(key='labor_cost').delete()
        order = self._completed_order()
        self.assertEqual(order.status, ProductionOrder.Status.COMPLETED)
        self.assertEqual(order.posted, Posted.ERROR)
        self.assertIn('labor_cost', order.posting_note)
        self.assertFalse(Fact.objects.filter(doc_type='production', doc_id=order.pk).exists())

        # 恢复映射后手动重试
        schema = SchemaDefaultAccount.objects.first().schema
        from accounting.models import Account

        SchemaDefaultAccount.objects.create(
            schema=schema, key='labor_cost', account=Account.objects.get(code='2211'),
        )
        client = self.api()
        response = client.post(f'/api/production/orders/{order.pk}/post/')
        self.assertEqual(response.status_code, 200)
        order.refresh_from_db()
        self.assertEqual(order.posted, Posted.POSTED)
        self.assertTrue(Fact.objects.filter(doc_type='production', doc_id=order.pk).exists())


class PlanningApiTests(PlanningBase):
    def test_demand_crud_api(self):
        client = self.api()
        created = client.post('/api/production/demands/create/', {
            'warehouse_id': self.warehouse.pk,
            'note': 'API 需求',
            'lines': [{'sku_id': self.buy_sku.pk, 'quantity': 4}],
        }, format='json')
        self.assertEqual(created.status_code, 201, created.data)
        demand_id = created.data['id']
        activated = client.post(f'/api/production/demands/{demand_id}/activate/')
        self.assertEqual(activated.status_code, 200)
        self.assertEqual(activated.data['status'], 'active')
        listing = client.get('/api/production/demands/', {'status': 'active'})
        self.assertEqual(listing.status_code, 200)
        self.assertEqual(listing.data['count'], 1)
        cancelled = client.post(f'/api/production/demands/{demand_id}/cancel/')
        self.assertEqual(cancelled.status_code, 200)
        self.assertEqual(cancelled.data['status'], 'cancelled')

    def test_forecast_crud_api(self):
        client = self.api()
        created = client.post('/api/production/forecasts/create/', {
            'period_start': str(TODAY),
            'period_end': str(TODAY + timedelta(days=10)),
            'lines': [{'sku_id': self.fg_sku.pk, 'quantity': 2}],
        }, format='json')
        self.assertEqual(created.status_code, 201, created.data)
        activated = client.post(f"/api/production/forecasts/{created.data['id']}/activate/")
        self.assertEqual(activated.status_code, 200)
        self.assertEqual(activated.data['status'], 'active')

    def test_resource_assignment_api_conflict(self):
        client = self.api()
        created = client.post('/api/production/resources/create/', {
            'name': 'API 设备', 'daily_capacity': '8', 'warehouse_id': self.warehouse.pk,
        }, format='json')
        self.assertEqual(created.status_code, 201, created.data)
        resource_id = created.data['id']
        order = services.create_order(
            sku=self.fg_sku, quantity=1, operator=self.admin,
            warehouse=self.warehouse, order_date=TODAY,
        )
        payload = {
            'order_id': order.pk, 'start_date': str(TODAY),
            'end_date': str(TODAY + timedelta(days=2)), 'hours_per_day': '5',
        }
        first = client.post(f'/api/production/resources/{resource_id}/assign/', payload, format='json')
        self.assertEqual(first.status_code, 201, first.data)
        second = client.post(f'/api/production/resources/{resource_id}/assign/', payload, format='json')
        self.assertEqual(second.status_code, 400)
        self.assertIn('资源冲突', second.data['error'])
        schedule = client.get(f'/api/production/resources/{resource_id}/schedule/')
        self.assertEqual(schedule.status_code, 200)
        self.assertEqual(len(schedule.data['daily_loads']), 3)
        removed = client.delete(f"/api/production/assignments/{first.data['id']}/delete/")
        self.assertEqual(removed.status_code, 200)
        self.assertEqual(ResourceAssignment.objects.count(), 0)
