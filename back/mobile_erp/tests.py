"""移动 ERP 基座（M5-3）：bootstrap / badges / 扫码解析。"""
from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.test import Client, TestCase
from rest_framework.authtoken.models import Token

from interaction.models import Message
from orders.models import Channel, Order
from products.models import Product, Sku
from request.models import Request, RequestType
from warehouse.models import Locator, Lot, Warehouse
from workflow.models import ApprovalAssignment, ApprovalFlow, ApprovalNode, ApprovalRecord

User = get_user_model()


class MobileErpBaseTest(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(username='erp_user', password='pass123')
        self.superuser = User.objects.create_superuser(
            username='erp_admin', password='admin123', email='erp@test.com',
        )
        self.user_token = Token.objects.create(user=self.user)
        self.admin_token = Token.objects.create(user=self.superuser)

    def _auth(self, token):
        self.client.defaults['HTTP_AUTHORIZATION'] = f'Token {token.key}'

    def test_bootstrap_requires_auth(self):
        resp = self.client.get('/api/mobile/bootstrap/')
        self.assertEqual(resp.status_code, 401)

    def test_bootstrap_regular_user(self):
        Message.objects.create(user=self.user, title='通知', content='内容')
        self._auth(self.user_token)
        resp = self.client.get('/api/mobile/bootstrap/')
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data['user']['username'], 'erp_user')
        self.assertIsNone(data['tenant'])
        self.assertEqual(data['roles'], [])
        self.assertEqual(data['data_scope'], 'self')
        self.assertEqual(data['menu_tree'], [])
        self.assertIn('permission_keys', data)
        self.assertEqual(data['badges']['messages'], 1)
        self.assertEqual(data['badges']['approvals'], 0)
        self.assertEqual(data['badges']['tickets'], 0)
        self.assertEqual(data['badges']['todo_total'], 0)
        self.assertFalse(data['features']['approvals'])
        self.assertFalse(data['features']['inventory'])

    def test_bootstrap_superuser_features_and_badges(self):
        flow = ApprovalFlow.objects.create(name='测试流程', created_by=self.superuser)
        node = ApprovalNode.objects.create(
            flow=flow, name='审批节点', order=1, node_type='user',
            user_id=self.superuser.id,
        )
        record = ApprovalRecord.objects.create(
            flow=flow,
            content_type=ContentType.objects.get_for_model(User),
            object_id=self.superuser.id,
            status='pending',
            created_by=self.superuser,
            current_node=node,
        )
        ApprovalAssignment.objects.create(
            record=record, node=node, assigned_to=self.superuser, status='pending',
        )
        request_type = RequestType.objects.create(code='RT-ERP', name='测试工单')
        Request.objects.create(
            code='TKT-ERP-1', request_type=request_type, summary='打印机故障',
            assigned_to=self.superuser,
        )
        self._auth(self.admin_token)
        data = self.client.get('/api/mobile/bootstrap/').json()
        self.assertEqual(data['data_scope'], 'all')
        self.assertTrue(all(data['features'].values()))
        self.assertEqual(data['badges']['approvals'], 1)
        self.assertEqual(data['badges']['tickets'], 1)
        self.assertEqual(data['badges']['todo_total'], 2)

    def test_badges_endpoint(self):
        Message.objects.create(user=self.user, title='未读', content='x')
        Message.objects.create(user=self.user, title='已读', content='y', is_read=True)
        self._auth(self.user_token)
        data = self.client.get('/api/mobile/badges/').json()
        self.assertEqual(data['messages'], 1)
        self.assertEqual(data['todo_total'], 0)


class MobileErpScanTest(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(username='scanner', password='pass123')
        self.admin = User.objects.create_superuser(
            username='scan_admin', password='admin123', email='scan@test.com',
        )
        self.token = Token.objects.create(user=self.admin)
        self.client.defaults['HTTP_AUTHORIZATION'] = f'Token {self.token.key}'

        self.product = Product.objects.create(title='扫码测试商品', slug='scan-product')
        self.sku = Sku.objects.create(
            product=self.product, code='SCAN-SKU-1', barcode='690000000001', price=10,
        )
        self.warehouse = Warehouse.objects.create(
            name='扫码测试仓', code='WH-SCAN', type='self', contact='张三',
            phone='13800000000', province='广东', city='深圳', district='南山',
            address='测试路 1 号',
        )
        self.locator = Locator.objects.create(
            warehouse=self.warehouse, code='A-01', name='A区01位',
        )
        self.lot = Lot.objects.create(sku=self.sku, code='LOT-SCAN-1')
        channel = Channel.objects.get_or_create(code='mall', defaults={'name': '商城'})[0]
        self.order = Order.objects.create(
            user=self.user, channel=channel, order_number='ORD-SCAN-1',
            status='confirmed', total_amount=100, final_amount=100,
            payment_method='alipay',
        )
        request_type = RequestType.objects.create(code='RT-SCAN', name='扫码工单')
        self.ticket = Request.objects.create(
            code='TKT-SCAN-1', request_type=request_type, summary='扫码测试工单',
            assigned_to=self.user,
        )

    def _resolve(self, code):
        return self.client.get('/api/mobile/scan/resolve/', {'code': code})

    def test_requires_auth(self):
        self.client.defaults.pop('HTTP_AUTHORIZATION', None)
        resp = self._resolve('690000000001')
        self.assertEqual(resp.status_code, 401)

    def test_empty_code(self):
        resp = self._resolve('')
        self.assertEqual(resp.status_code, 400)

    def test_requires_erp_permission(self):
        token = Token.objects.create(user=self.user)
        self.client.defaults['HTTP_AUTHORIZATION'] = f'Token {token.key}'
        resp = self._resolve('690000000001')
        self.assertEqual(resp.status_code, 403)

    def test_resolve_sku_by_barcode_and_code(self):
        for code in ('690000000001', 'SCAN-SKU-1'):
            data = self._resolve(code).json()
            self.assertEqual(data['type'], 'sku')
            self.assertEqual(data['data']['sku_id'], self.sku.id)
            self.assertIn('sku_id=', data['route'])

    def test_resolve_lot(self):
        data = self._resolve('LOT-SCAN-1').json()
        self.assertEqual(data['type'], 'lot')
        self.assertEqual(data['data']['lot_id'], self.lot.id)

    def test_resolve_locator_with_and_without_warehouse_prefix(self):
        data = self._resolve('WH-SCAN/A-01').json()
        self.assertEqual(data['type'], 'locator')
        self.assertEqual(data['data']['locator_id'], self.locator.id)
        data = self._resolve('A-01').json()
        self.assertEqual(data['type'], 'locator')

    def test_resolve_warehouse(self):
        data = self._resolve('WH-SCAN').json()
        self.assertEqual(data['type'], 'warehouse')
        self.assertEqual(data['data']['warehouse_id'], self.warehouse.id)

    def test_resolve_order(self):
        data = self._resolve('ORD-SCAN-1').json()
        self.assertEqual(data['type'], 'order')
        self.assertEqual(data['data']['order_id'], self.order.id)
        self.assertEqual(data['route'], f'/pages/order/detail?id={self.order.id}')

    def test_resolve_ticket(self):
        data = self._resolve('TKT-SCAN-1').json()
        self.assertEqual(data['type'], 'ticket')
        self.assertEqual(data['data']['ticket_id'], self.ticket.id)

    def test_resolve_unknown(self):
        data = self._resolve('NO-SUCH-CODE').json()
        self.assertEqual(data['type'], 'unknown')
        self.assertIsNone(data['route'])