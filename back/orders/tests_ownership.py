"""P4-5 订单行级访问控制测试：买家本人 / 主理商户 / 平台权限键三类主体放行，其余一律拒绝。"""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from merchants.services import approve_merchant, bind_merchant_account, create_merchant
from orders.models import Channel, Order
from roles.models import Role, UserRole
from roles.services import invalidate_permissions

User = get_user_model()


class OrderAccessTestBase(TestCase):
    def setUp(self):
        invalidate_permissions()
        self.merchant_a = create_merchant(name='访问控制甲商')
        approve_merchant(self.merchant_a)
        self.merchant_b = create_merchant(name='访问控制乙商')
        approve_merchant(self.merchant_b)
        self.owner_a, _ = bind_merchant_account(
            self.merchant_a, username='p45_acc_owner_a', password='secret123',
        )
        self.owner_b, _ = bind_merchant_account(
            self.merchant_b, username='p45_acc_owner_b', password='secret123',
        )
        self.buyer = User.objects.create_user(username='p45_acc_buyer', password='x')
        self.stranger = User.objects.create_user(username='p45_acc_stray', password='x')
        self.admin = User.objects.create_user(username='p45_acc_admin', password='x')
        UserRole.objects.create(user=self.admin, role=Role.objects.get(role_code='tenant_admin'))
        self.superuser = User.objects.create_superuser(username='p45_acc_super', password='x')
        invalidate_permissions()

        self.order_a = self._order(self.merchant_a, 'P45-ACC-A1')
        self.order_b = self._order(self.merchant_b, 'P45-ACC-B1')

        self.client_buyer = self._client(self.buyer)
        self.client_stray = self._client(self.stranger)
        self.client_owner_a = self._client(self.owner_a)
        self.client_owner_b = self._client(self.owner_b)
        self.client_admin = self._client(self.admin)
        self.client_super = self._client(self.superuser)

    def _client(self, user):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f'Token {Token.objects.create(user=user).key}')
        return client

    def _order(self, merchant, number, status='pending', user=None):
        channel, _ = Channel.objects.get_or_create(code='mall', defaults={'name': '商城'})
        return Order.objects.create(
            user=user or self.buyer, merchant=merchant, channel=channel,
            order_number=number, status=status,
            total_amount=Decimal('10.00'), final_amount=Decimal('10.00'),
        )


class OrderDetailAccessTest(OrderAccessTestBase):
    def test_stranger_cannot_read(self):
        resp = self.client_stray.get(f'/api/orders/{self.order_a.pk}/')
        self.assertEqual(resp.status_code, 404)

    def test_buyer_reads_own_order(self):
        resp = self.client_buyer.get(f'/api/orders/{self.order_a.pk}/')
        self.assertEqual(resp.status_code, 200)

    def test_owning_merchant_reads_order(self):
        resp = self.client_owner_a.get(f'/api/orders/{self.order_a.pk}/')
        self.assertEqual(resp.status_code, 200)

    def test_other_merchant_cannot_read(self):
        resp = self.client_owner_b.get(f'/api/orders/{self.order_a.pk}/')
        self.assertEqual(resp.status_code, 404)

    def test_platform_permission_reads_any_order(self):
        self.assertEqual(self.client_admin.get(f'/api/orders/{self.order_a.pk}/').status_code, 200)
        self.assertEqual(self.client_super.get(f'/api/orders/{self.order_a.pk}/').status_code, 200)


class OrderMutationAccessTest(OrderAccessTestBase):
    def test_stranger_cannot_confirm(self):
        resp = self.client_stray.put(f'/api/orders/{self.order_a.pk}/confirm/')
        self.assertEqual(resp.status_code, 403)
        self.order_a.refresh_from_db()
        self.assertEqual(self.order_a.status, 'pending')

    def test_stranger_cannot_transition(self):
        resp = self.client_stray.put(
            f'/api/orders/{self.order_a.pk}/transition/', {'status': 'confirmed'}, format='json',
        )
        self.assertEqual(resp.status_code, 403)

    def test_owning_merchant_confirms_order(self):
        resp = self.client_owner_a.put(f'/api/orders/{self.order_a.pk}/confirm/')
        self.assertEqual(resp.status_code, 200, resp.data)
        self.order_a.refresh_from_db()
        self.assertEqual(self.order_a.status, 'confirmed')

    def test_other_merchant_cannot_confirm(self):
        resp = self.client_owner_b.put(f'/api/orders/{self.order_a.pk}/confirm/')
        self.assertEqual(resp.status_code, 403)
        self.order_a.refresh_from_db()
        self.assertEqual(self.order_a.status, 'pending')

    def test_buyer_can_operate_own_order(self):
        resp = self.client_buyer.put(f'/api/orders/{self.order_a.pk}/confirm/')
        self.assertEqual(resp.status_code, 200, resp.data)
        resp = self.client_buyer.put(f'/api/orders/{self.order_a.pk}/complete/')
        self.assertEqual(resp.status_code, 200, resp.data)
        self.order_a.refresh_from_db()
        self.assertEqual(self.order_a.status, 'delivered')

    def test_buyer_cancels_own_pending_order(self):
        own = self._order(None, 'P45-ACC-OWN', user=self.buyer)
        resp = self.client_buyer.put(f'/api/orders/{own.pk}/cancel/')
        self.assertEqual(resp.status_code, 200, resp.data)
        own.refresh_from_db()
        self.assertEqual(own.status, 'cancelled')

    def test_platform_permission_operates_any_order(self):
        resp = self.client_admin.put(
            f'/api/orders/{self.order_a.pk}/transition/', {'status': 'confirmed'}, format='json',
        )
        self.assertEqual(resp.status_code, 200, resp.data)
        self.order_a.refresh_from_db()
        self.assertEqual(self.order_a.status, 'confirmed')

    def test_superuser_operates_any_order(self):
        resp = self.client_super.put(f'/api/orders/{self.order_a.pk}/confirm/')
        self.assertEqual(resp.status_code, 200, resp.data)

    def test_merchant_cannot_operate_other_merchants_order(self):
        resp = self.client_owner_a.put(f'/api/orders/{self.order_b.pk}/cancel/')
        self.assertEqual(resp.status_code, 403)
        self.order_b.refresh_from_db()
        self.assertEqual(self.order_b.status, 'pending')

    def test_merchant_owner_has_no_platform_order_key(self):
        from roles.services import user_permission_keys

        keys = user_permission_keys(self.owner_a)
        self.assertIn('merchant:order:view', keys)
        self.assertNotIn('mall:order:view', keys)
        self.assertNotIn('mall:order:update', keys)
