"""M5-4 移动库存与经营报表 API 测试。"""
from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import Client, TestCase
from rest_framework.authtoken.models import Token

from common_doc.models import Currency
from finance.models import Receivable
from partners.models import BusinessPartner
from products.models import Product, Sku
from roles.models import Menu, Role, RoleMenu, UserRole
from sales.models import SalesOrder
from warehouse.models import InOut, Locator, Warehouse, WarehouseGoods
from warehouse.services import lock_stock, record_movement

User = get_user_model()


class MobileErpBusinessBase(TestCase):
    def setUp(self):
        super().setUp()
        # 权限缓存按 user.pk 缓存，TestCase 回滚后 pk 会复用，测试间需清空
        cache.clear()
        self.client = Client()
        self.user = User.objects.create_user(username='biz_user', password='pass123')
        self.admin = User.objects.create_superuser(
            username='biz_admin', password='admin123', email='biz@test.com',
        )
        self.user_token = Token.objects.create(user=self.user)
        self.admin_token = Token.objects.create(user=self.admin)

        self.product = Product.objects.create(title='库存测试商品', slug='stock-product')
        self.sku = Sku.objects.create(
            product=self.product, code='STOCK-SKU-1', barcode='690000000010', price=12,
        )
        self.warehouse = Warehouse.objects.create(
            name='库存测试仓', code='WH-STOCK', type='self', contact='李四',
            phone='13900000000', province='广东', city='深圳', district='南山',
            address='库存路 8 号',
        )
        self.locator = self.warehouse.default_locator()
        self.client.defaults['HTTP_AUTHORIZATION'] = f'Token {self.admin_token.key}'

    def _auth(self, token):
        self.client.defaults['HTTP_AUTHORIZATION'] = f'Token {token.key}'

    def _grant(self, user, *keys):
        role = Role.objects.create(
            role_code=f'role-{user.id}-{Role.objects.count()}', name='业务角色',
            data_scope='all',
        )
        UserRole.objects.create(user=user, role=role)
        for key in keys:
            menu, _ = Menu.objects.get_or_create(
                permission_key=key,
                defaults={'menu_name': key, 'menu_type': Menu.MenuType.BUTTON},
            )
            RoleMenu.objects.create(role=role, menu=menu)
        cache.clear()

    def _stock(self, quantity=10, locked=0, unit_cost=None):
        movement = record_movement(
            self.sku, self.warehouse, 'purchase_in', quantity=quantity,
            unit_cost=unit_cost, operator=self.user,
        )
        if locked:
            lock_stock(self.sku, self.warehouse, locked, operator=self.user)
        return movement


class MobileInventoryReadTest(MobileErpBusinessBase):
    def test_requires_permission(self):
        self._auth(self.user_token)
        resp = self.client.get('/api/mobile/inventory/stock/')
        self.assertEqual(resp.status_code, 403)

    def test_stock_list_and_filters(self):
        self._stock(quantity=10, locked=2)
        resp = self.client.get('/api/mobile/inventory/stock/')
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data['count'], 1)
        row = data['results'][0]
        self.assertEqual(row['quantity'], 10)
        self.assertEqual(row['locked_quantity'], 2)
        self.assertEqual(row['available_quantity'], 8)
        self.assertEqual(row['sku']['code'], 'STOCK-SKU-1')
        self.assertEqual(row['warehouse']['code'], 'WH-STOCK')

        data = self.client.get(
            '/api/mobile/inventory/stock/', {'q': 'STOCK-SKU'},
        ).json()
        self.assertEqual(data['count'], 1)
        data = self.client.get(
            '/api/mobile/inventory/stock/', {'q': 'NO-SUCH'},
        ).json()
        self.assertEqual(data['count'], 0)

    def test_low_stock_filter_and_summary(self):
        self._stock(quantity=10, locked=2, unit_cost=Decimal('5'))
        WarehouseGoods.objects.update(min_quantity=20)
        self.client.defaults['HTTP_AUTHORIZATION'] = f'Token {self.admin_token.key}'
        data = self.client.get(
            '/api/mobile/inventory/stock/', {'low_stock': '1'},
        ).json()
        self.assertEqual(data['count'], 1)
        self.assertTrue(data['results'][0]['low_stock'])

        summary = self.client.get('/api/mobile/inventory/summary/').json()
        self.assertEqual(summary['warehouse_count'], 1)
        self.assertEqual(summary['sku_count'], 1)
        self.assertEqual(summary['total_quantity'], 10)
        self.assertEqual(summary['locked_quantity'], 2)
        self.assertEqual(summary['available_quantity'], 8)
        self.assertEqual(summary['low_stock_count'], 1)
        self.assertTrue(summary['stock_value_visible'])
        self.assertIsNotNone(summary['stock_value'])

    def test_role_permission_allows_read(self):
        self._grant(self.user, 'warehouse:warehouse:view')
        self._auth(self.user_token)
        resp = self.client.get('/api/mobile/inventory/warehouses/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()['count'], 1)

    def test_inout_only_user_can_read_meta_but_not_stock(self):
        self._grant(self.user, 'warehouse:inout:create')
        self._auth(self.user_token)
        resp = self.client.get('/api/mobile/inventory/warehouses/')
        self.assertEqual(resp.status_code, 200)
        resp = self.client.get('/api/mobile/inventory/locators/')
        self.assertEqual(resp.status_code, 200)
        resp = self.client.get('/api/mobile/inventory/stock/')
        self.assertEqual(resp.status_code, 403)

    def test_meta_endpoints(self):
        data = self.client.get('/api/mobile/inventory/locators/').json()
        self.assertEqual(len(data['results']), 1)
        self.assertEqual(data['results'][0]['code'], self.locator.code)
        self._stock(quantity=1)
        from warehouse.models import Lot

        lot = Lot.objects.create(sku=self.sku, code='LOT-STOCK-1')
        data = self.client.get(
            '/api/mobile/inventory/lots/', {'sku_id': self.sku.id},
        ).json()
        self.assertEqual(len(data['results']), 1)
        self.assertEqual(data['results'][0]['id'], lot.id)


class MobileQuickInoutTest(MobileErpBusinessBase):
    def test_requires_create_permission(self):
        self._auth(self.user_token)
        resp = self.client.post(
            '/api/mobile/inventory/inout/',
            {'warehouse_id': self.warehouse.id,
             'lines': [{'sku_id': self.sku.id, 'quantity': 1}]},
            content_type='application/json',
        )
        self.assertEqual(resp.status_code, 403)

    def test_quick_receipt_completes_stock(self):
        resp = self.client.post(
            '/api/mobile/inventory/inout/',
            {'io_type': 'in', 'warehouse_id': self.warehouse.id,
             'lines': [{'sku_id': self.sku.id, 'quantity': 3}]},
            content_type='application/json',
        )
        self.assertEqual(resp.status_code, 201)
        data = resp.json()
        self.assertEqual(data['io_type'], 'other_receipt')
        self.assertEqual(data['doc_status'], 'CO')
        self.assertEqual(data['total_quantity'], 3)
        self.assertEqual(WarehouseGoods.objects.get().quantity, 3)

    def test_failed_out_rolls_back_document(self):
        resp = self.client.post(
            '/api/mobile/inventory/inout/',
            {'io_type': 'out', 'warehouse_id': self.warehouse.id,
             'lines': [{'sku_id': self.sku.id, 'quantity': 999}]},
            content_type='application/json',
        )
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(InOut.objects.count(), 0)
        self.assertEqual(WarehouseGoods.objects.count(), 0)

    def test_lot_required(self):
        self.product.track_lot = True
        self.product.save(update_fields=['track_lot'])
        resp = self.client.post(
            '/api/mobile/inventory/inout/',
            {'io_type': 'in', 'warehouse_id': self.warehouse.id,
             'lines': [{'sku_id': self.sku.id, 'quantity': 1}]},
            content_type='application/json',
        )
        self.assertEqual(resp.status_code, 400)
        self.assertIn('批次', resp.json()['error'])
        self.assertEqual(InOut.objects.count(), 0)

    def test_create_only_can_save_draft_but_not_complete(self):
        self._grant(self.user, 'warehouse:inout:create')
        self._auth(self.user_token)
        base = {
            'io_type': 'in', 'warehouse_id': self.warehouse.id,
            'lines': [{'sku_id': self.sku.id, 'quantity': 2}],
        }
        resp = self.client.post(
            '/api/mobile/inventory/inout/', {**base, 'complete': False},
            content_type='application/json',
        )
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.json()['doc_status'], 'DR')

        resp = self.client.post(
            '/api/mobile/inventory/inout/', {**base, 'complete': True},
            content_type='application/json',
        )
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(InOut.objects.count(), 1)


class MobileReportSummaryTest(MobileErpBusinessBase):
    def _sales_order(self, user, amount, status='confirmed'):
        currency, _ = Currency.objects.get_or_create(
            code='CNY', defaults={'name': '人民币', 'is_base': True},
        )
        partner = BusinessPartner.objects.create(name='报表客户', code='RP-1')
        return SalesOrder.objects.create(
            code=f'SO-RPT-{SalesOrder.objects.count() + 1}', partner=partner,
            warehouse=self.warehouse, status=status, order_date=date.today(),
            currency=currency, total_amount=amount, created_by=user,
        )

    def test_requires_permission(self):
        self._auth(self.user_token)
        resp = self.client.get('/api/mobile/reports/summary/')
        self.assertEqual(resp.status_code, 403)

    def test_superuser_sees_all_sections(self):
        self._stock(quantity=10, unit_cost=Decimal('5'))
        self._sales_order(self.admin, Decimal('100.00'))
        data = self.client.get('/api/mobile/reports/summary/').json()
        self.assertEqual(
            set(data['sections']),
            {'sales', 'purchase', 'finance', 'inventory', 'approvals', 'tickets'},
        )
        self.assertEqual(data['sales']['amount'], '100.00')
        self.assertEqual(data['inventory']['total_quantity'], 10)
        self.assertEqual(data['period']['days'], 30)

    def test_sales_only_user_gets_sales_section(self):
        self._sales_order(self.admin, Decimal('88.00'))
        self._grant(self.user, 'sales:order:view')
        self._auth(self.user_token)
        resp = self.client.get('/api/mobile/reports/summary/')
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data['sections'], ['sales'])
        self.assertEqual(data['sales']['amount'], '88.00')
        self.assertNotIn('finance', data)
        self.assertNotIn('inventory', data)

    def test_warehouse_user_gets_inventory_section(self):
        self._stock(quantity=4)
        self._grant(self.user, 'warehouse:warehouse:view')
        self._auth(self.user_token)
        data = self.client.get('/api/mobile/reports/summary/').json()
        self.assertEqual(data['sections'], ['inventory'])
        self.assertEqual(data['inventory']['total_quantity'], 4)

    def test_finance_outstanding(self):
        currency, _ = Currency.objects.get_or_create(
            code='CNY', defaults={'name': '人民币', 'is_base': True},
        )
        partner = BusinessPartner.objects.create(name='应收客户', code='RP-AR')
        Receivable.objects.create(
            code='AR-RPT-1', partner=partner, amount=Decimal('300.00'),
            received_amount=Decimal('120.00'), status='partial',
            due_date=date(2026, 1, 1),
        )
        data = self.client.get('/api/mobile/reports/summary/').json()
        finance = data['finance']
        self.assertEqual(finance['receivable_outstanding'], '180.00')
        self.assertEqual(finance['receivable_count'], 1)
        self.assertEqual(finance['receivable_overdue'], 1)
