"""售后模块测试"""
import json
from django.test import TestCase, Client
from django.conf import settings
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.authtoken.models import Token

User = get_user_model()

from orders.models import Channel, Order, OrderAftersale, OrderAftersaleStatusHistory, OrderStatusHistory
from merchants.models import Merchant


class AftersaleModelTest(TestCase):
    """售后模型测试"""

    def setUp(self):
        self.user = User.objects.create_user(username='buyer', password='pass123')
        self.admin = User.objects.create_superuser(username='admin', password='admin123', email='admin@test.com')
        self.merchant = Merchant.objects.create(
            code='MT-TEST-AFTERSALE', name='测试入驻商', owner=self.user, status='approved'
        )
        self.order = Order.objects.create(
            user=self.user,
            merchant=self.merchant,
            channel=Channel.objects.get_or_create(code='mall', defaults={'name': '商城'})[0],
            order_number='ORD-TEST-001',
            status='confirmed',
            total_amount=200,
            final_amount=200,
            payment_method='alipay',
        )

    def test_create_aftersale(self):
        aftersale = OrderAftersale.objects.create(
            order=self.order, user=self.user, type='only_refund', amount=200, reason='不想要了'
        )
        self.assertEqual(aftersale.status, 'pending')
        self.assertEqual(str(aftersale), f'售后#{aftersale.id} - ORD-TEST-001 - 仅退款')

    def test_status_history(self):
        aftersale = OrderAftersale.objects.create(
            order=self.order, user=self.user, type='return_refund', amount=100, reason='质量问题'
        )
        OrderAftersaleStatusHistory.objects.create(
            aftersale=aftersale, from_status='pending', to_status='completed',
            operator=self.admin, reason='审核通过'
        )
        self.assertEqual(aftersale.status_history.count(), 1)
        history = aftersale.status_history.first()
        self.assertEqual(history.from_status, 'pending')
        self.assertEqual(history.to_status, 'completed')


class AftersaleAPITest(TestCase):
    """售后API测试"""

    def setUp(self):
        self.user = User.objects.create_user(username='buyer', password='pass123')
        self.admin = User.objects.create_superuser(username='admin', password='admin123', email='admin@test.com')
        self.admin_token = Token.objects.create(user=self.admin)
        self.user_token = Token.objects.create(user=self.user)
        self.client = Client()
        self.merchant = Merchant.objects.create(
            code='MT-TEST-AFTERSALE', name='测试入驻商', owner=self.user, status='approved'
        )
        self.order = Order.objects.create(
            user=self.user, merchant=self.merchant,
            channel=Channel.objects.get_or_create(code='mall', defaults={'name': '商城'})[0],
            order_number='ORD-TEST-002',
            status='confirmed', total_amount=300, final_amount=300,
            payment_method='alipay',
        )

    def _auth_user(self):
        self.client.defaults['HTTP_AUTHORIZATION'] = f'Token {self.user_token.key}'

    def _auth_admin(self):
        self.client.defaults['HTTP_AUTHORIZATION'] = f'Token {self.admin_token.key}'

    def test_apply_aftersale(self):
        """正常申请售后"""
        self._auth_user()
        resp = self.client.post('/api/aftersale/apply/', {
            'order_id': self.order.id, 'type': 'only_refund', 'amount': 300, 'reason': '商品有问题'
        }, content_type='application/json')
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(OrderAftersale.objects.count(), 1)

    def test_apply_aftersale_missing_fields(self):
        """缺少必填字段"""
        self._auth_user()
        resp = self.client.post('/api/aftersale/apply/', {
            'order_id': self.order.id,
        }, content_type='application/json')
        self.assertEqual(resp.status_code, 400)

    def test_apply_aftersale_wrong_status(self):
        """不允许的订单状态"""
        self.order.status = 'pending'
        self.order.save()
        self._auth_user()
        resp = self.client.post('/api/aftersale/apply/', {
            'order_id': self.order.id, 'type': 'only_refund', 'amount': 300, 'reason': 'test'
        }, content_type='application/json')
        self.assertEqual(resp.status_code, 400)

    def test_apply_duplicate(self):
        """重复申请"""
        OrderAftersale.objects.create(order=self.order, user=self.user, type='only_refund', amount=300, reason='test')
        self._auth_user()
        resp = self.client.post('/api/aftersale/apply/', {
            'order_id': self.order.id, 'type': 'only_refund', 'amount': 300, 'reason': 'test2'
        }, content_type='application/json')
        self.assertEqual(resp.status_code, 400)

    def test_apply_amount_exceeds_order(self):
        """退款金额不得超过实付金额"""
        self._auth_user()
        resp = self.client.post('/api/aftersale/apply/', {
            'order_id': self.order.id, 'type': 'only_refund', 'amount': 301, 'reason': 'test'
        }, content_type='application/json')
        self.assertEqual(resp.status_code, 400)

    def test_apply_invalid_type(self):
        """非法售后类型"""
        self._auth_user()
        resp = self.client.post('/api/aftersale/apply/', {
            'order_id': self.order.id, 'type': 'exchange', 'amount': 100, 'reason': 'test'
        }, content_type='application/json')
        self.assertEqual(resp.status_code, 400)

    def test_apply_images_roundtrip(self):
        """凭证图片列表在申请与详情间保持一致"""
        self._auth_user()
        resp = self.client.post('/api/aftersale/apply/', {
            'order_id': self.order.id, 'type': 'return_refund', 'amount': 100,
            'reason': '破损', 'images': ['https://img.example.com/1.jpg', 'https://img.example.com/2.jpg'],
        }, content_type='application/json')
        self.assertEqual(resp.status_code, 201, resp.content)
        detail = self.client.get(f"/api/aftersale/{resp.json()['id']}/")
        self.assertEqual(detail.status_code, 200)
        body = detail.json()
        self.assertEqual(body['images'], ['https://img.example.com/1.jpg', 'https://img.example.com/2.jpg'])
        self.assertTrue(body['can_cancel'])
        self.assertEqual(body['status_history'][0]['to_status'], 'pending')

    def test_apply_too_many_images(self):
        self._auth_user()
        resp = self.client.post('/api/aftersale/apply/', {
            'order_id': self.order.id, 'type': 'only_refund', 'amount': 100,
            'reason': 'test', 'images': [f'https://img.example.com/{i}.jpg' for i in range(10)],
        }, content_type='application/json')
        self.assertEqual(resp.status_code, 400)

    def test_aftersale_list_user_scope(self):
        """用户只能看自己的售后"""
        user2 = User.objects.create_user(username='buyer2', password='pass123', first_name='买家2')
        OrderAftersale.objects.create(
            order=self.order, user=self.user, type='only_refund', amount=300, reason='test'
        )
        order2 = Order.objects.create(
            user=user2, merchant=self.merchant,
            channel=Channel.objects.get_or_create(code='mall', defaults={'name': '商城'})[0],
            order_number='ORD-TEST-003',
            status='confirmed', total_amount=100, final_amount=100,
            payment_method='alipay',
        )
        OrderAftersale.objects.create(
            order=order2, user=user2, type='only_refund', amount=100, reason='test'
        )
        self._auth_user()
        resp = self.client.get('/api/aftersale/list/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['count'], 1)

    def test_aftersale_detail(self):
        """售后详情"""
        aftersale = OrderAftersale.objects.create(
            order=self.order, user=self.user, type='only_refund', amount=300, reason='test'
        )
        self._auth_user()
        resp = self.client.get(f'/api/aftersale/{aftersale.id}/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['id'], aftersale.id)
        self.assertIn('status_history', resp.data)

    def test_cancel_aftersale(self):
        """用户取消售后"""
        aftersale = OrderAftersale.objects.create(
            order=self.order, user=self.user, type='only_refund', amount=300, reason='test'
        )
        self._auth_user()
        resp = self.client.post('/api/aftersale/cancel/', {'aftersale_id': aftersale.id}, content_type='application/json')
        self.assertEqual(resp.status_code, 200)
        aftersale.refresh_from_db()
        self.assertEqual(aftersale.status, 'cancelled')

    def test_cancel_non_pending(self):
        """不能取消非待审核的售后"""
        aftersale = OrderAftersale.objects.create(
            order=self.order, user=self.user, type='only_refund', amount=300, reason='test', status='completed'
        )
        self._auth_user()
        resp = self.client.post('/api/aftersale/cancel/', {'aftersale_id': aftersale.id}, content_type='application/json')
        self.assertEqual(resp.status_code, 400)

    def test_admin_audit_approve(self):
        """管理员批准售后"""
        aftersale = OrderAftersale.objects.create(
            order=self.order, user=self.user, type='only_refund', amount=300, reason='test'
        )
        self._auth_admin()
        resp = self.client.post('/api/admin/aftersale/audit/', {
            'aftersale_id': aftersale.id, 'action': 'approve'
        }, content_type='application/json')
        self.assertEqual(resp.status_code, 200)
        aftersale.refresh_from_db()
        self.assertEqual(aftersale.status, 'completed')
        self.assertEqual(aftersale.status_history.count(), 1)

    def test_admin_audit_reject(self):
        """管理员拒绝售后"""
        aftersale = OrderAftersale.objects.create(
            order=self.order, user=self.user, type='only_refund', amount=300, reason='test'
        )
        self._auth_admin()
        resp = self.client.post('/api/admin/aftersale/audit/', {
            'aftersale_id': aftersale.id, 'action': 'reject', 'reason': '不符合条件'
        }, content_type='application/json')
        self.assertEqual(resp.status_code, 200)
        aftersale.refresh_from_db()
        self.assertEqual(aftersale.status, 'rejected')

    def test_admin_audit_non_pending(self):
        """不能审核非待审核的售后"""
        aftersale = OrderAftersale.objects.create(
            order=self.order, user=self.user, type='only_refund', amount=300, reason='test', status='completed'
        )
        self._auth_admin()
        resp = self.client.post('/api/admin/aftersale/audit/', {
            'aftersale_id': aftersale.id, 'action': 'approve'
        }, content_type='application/json')
        self.assertEqual(resp.status_code, 400)

    def test_return_refund_flow(self):
        """退货退款完整流程"""
        aftersale = OrderAftersale.objects.create(
            order=self.order, user=self.user, type='return_refund', amount=300, reason='质量问题'
        )
        self._auth_admin()
        # 1. 批准 -> waiting_return
        resp = self.client.post('/api/admin/aftersale/audit/', {
            'aftersale_id': aftersale.id, 'action': 'approve'
        }, content_type='application/json')
        self.assertEqual(resp.status_code, 200)
        aftersale.refresh_from_db()
        self.assertEqual(aftersale.status, 'waiting_return')

        # 2. 确认退货 -> completed
        resp = self.client.post('/api/admin/aftersale/confirm_return/', {
            'aftersale_id': aftersale.id
        }, content_type='application/json')
        self.assertEqual(resp.status_code, 200)
        aftersale.refresh_from_db()
        self.assertEqual(aftersale.status, 'completed')
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, 'refunded')


class OrderStatusHistoryTest(TestCase):
    """订单状态历史测试"""

    def setUp(self):
        self.user = User.objects.create_user(username='buyer', password='pass123')
        self.merchant = Merchant.objects.create(
            code='MT-TEST-AFTERSALE', name='测试入驻商', owner=self.user, status='approved'
        )
        self.order = Order.objects.create(
            user=self.user, merchant=self.merchant,
            channel=Channel.objects.get_or_create(code='mall', defaults={'name': '商城'})[0],
            order_number='ORD-TEST-004',
            status='confirmed', total_amount=100, final_amount=100,
            payment_method='alipay',
        )

    def test_create_status_history(self):
        OrderStatusHistory.objects.create(
            order=self.order, from_status='pending', to_status='confirmed',
            operator=self.user, reason='确认订单'
        )
        self.assertEqual(self.order.status_history.count(), 1)
