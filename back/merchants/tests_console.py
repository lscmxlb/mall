"""P4-5 入驻商工作台测试：账号开通、merchant:* 权限门控、行级数据隔离、上下架与履约约束。"""
import datetime
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from listings.models import MallListing
from merchants.models import Merchant
from merchants.serializers import MerchantDetailSerializer
from merchants.services import (
    MerchantError,
    approve_merchant,
    assign_listing_merchant,
    bind_merchant_account,
    create_merchant,
    suspend_merchant,
)
from orders.models import Channel, Order
from products.models import Product, Sku
from roles.models import Role, UserRole
from roles.services import (
    invalidate_permissions,
    user_data_scope,
    user_menu_tree,
    user_permission_keys,
)
from settlement.models import Settlement

User = get_user_model()


def _product(title='P4-5 测试商品', **kwargs):
    defaults = dict(title=title, content='测试内容', status='published')
    defaults.update(kwargs)
    product = Product.objects.create(**defaults)
    Sku.objects.create(
        product=product, code=f'P45-{product.pk}-S1', price=Decimal('10.00'), is_active=True,
    )
    return product


def _order(user, merchant, number, status='pending', **kwargs):
    channel, _ = Channel.objects.get_or_create(code='mall', defaults={'name': '商城'})
    return Order.objects.create(
        user=user, merchant=merchant, channel=channel, order_number=number,
        status=status, total_amount=Decimal('10.00'), final_amount=Decimal('10.00'), **kwargs,
    )


class MerchantAccountServiceTest(TestCase):
    def setUp(self):
        invalidate_permissions()
        self.merchant = create_merchant(name='账号入驻商')
        approve_merchant(self.merchant)

    def test_bind_requires_approved(self):
        pending = create_merchant(name='未审核账号商')
        with self.assertRaises(MerchantError):
            bind_merchant_account(pending, username='p45_pending', password='secret123')

    def test_bind_creates_user_role_and_owner(self):
        owner, created = bind_merchant_account(
            self.merchant, username='p45_owner_a', password='secret123',
        )
        self.assertTrue(created)
        self.merchant.refresh_from_db()
        self.assertEqual(self.merchant.owner_id, owner.pk)
        role = Role.objects.get(role_code='merchant_owner')
        self.assertTrue(UserRole.objects.filter(user=owner, role=role).exists())
        keys = user_permission_keys(owner)
        for key in ('merchant:product:view', 'merchant:product:shelf',
                    'merchant:order:view', 'merchant:order:confirm',
                    'merchant:order:ship', 'merchant:settlement:view'):
            self.assertIn(key, keys)
        self.assertNotIn('mall:order:update', keys)
        self.assertEqual(user_data_scope(owner), 'self')

    def test_bind_rejects_short_password(self):
        with self.assertRaises(MerchantError):
            bind_merchant_account(self.merchant, username='p45_short', password='12345')

    def test_bind_rejects_taken_username(self):
        User.objects.create_user(username='p45_taken', password='x')
        with self.assertRaises(MerchantError):
            bind_merchant_account(self.merchant, username='p45_taken', password='secret123')

    def test_rebind_resets_password_and_renames(self):
        owner, created = bind_merchant_account(
            self.merchant, username='p45_owner_old', password='secret123',
        )
        again, created2 = bind_merchant_account(
            self.merchant, username='p45_owner_new', password='newsecret123',
        )
        self.assertFalse(created2)
        self.assertEqual(again.pk, owner.pk)
        again.refresh_from_db()
        self.assertEqual(again.username, 'p45_owner_new')
        self.assertTrue(again.check_password('newsecret123'))

    def test_rebind_rejects_other_users_username(self):
        bind_merchant_account(self.merchant, username='p45_owner_c', password='secret123')
        other = create_merchant(name='另一账号商')
        approve_merchant(other)
        bind_merchant_account(other, username='p45_owner_d', password='secret123')
        with self.assertRaises(MerchantError):
            bind_merchant_account(self.merchant, username='p45_owner_d', password='secret123')


class MerchantAccountApiTest(TestCase):
    def setUp(self):
        invalidate_permissions()
        self.admin = User.objects.create_superuser(username='p45_admin', password='x')
        self.plain = User.objects.create_user(username='p45_plain', password='x')
        self.client = APIClient()
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {Token.objects.create(user=self.admin).key}')
        self.plain_client = APIClient()
        self.plain_client.credentials(HTTP_AUTHORIZATION=f'Token {Token.objects.create(user=self.plain).key}')
        self.merchant = create_merchant(name='API 账号商')
        approve_merchant(self.merchant)

    def test_account_requires_authentication(self):
        resp = APIClient().post(f'/api/merchants/{self.merchant.pk}/account/', {})
        self.assertEqual(resp.status_code, 401)

    def test_account_forbidden_without_permission(self):
        resp = self.plain_client.post(f'/api/merchants/{self.merchant.pk}/account/', {
            'username': 'p45_x', 'password': 'secret123',
        })
        self.assertEqual(resp.status_code, 403)

    def test_account_create_and_reset_via_api(self):
        resp = self.client.post(f'/api/merchants/{self.merchant.pk}/account/', {
            'username': 'p45_api_owner', 'password': 'secret123',
        }, format='json')
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertTrue(resp.data['created'])
        self.assertEqual(resp.data['username'], 'p45_api_owner')

        resp = self.client.post(f'/api/merchants/{self.merchant.pk}/account/', {
            'username': 'p45_api_owner', 'password': 'newsecret123',
        }, format='json')
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertFalse(resp.data['created'])

        detail = self.client.get(f'/api/merchants/{self.merchant.pk}/')
        self.assertEqual(detail.data['owner_username'], 'p45_api_owner')

    def test_account_conflict_400(self):
        User.objects.create_user(username='p45_conflict', password='x')
        resp = self.client.post(f'/api/merchants/{self.merchant.pk}/account/', {
            'username': 'p45_conflict', 'password': 'secret123',
        }, format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('占用', resp.data['error'])

    def test_account_short_password_400(self):
        resp = self.client.post(f'/api/merchants/{self.merchant.pk}/account/', {
            'username': 'p45_pwd', 'password': '123',
        }, format='json')
        self.assertEqual(resp.status_code, 400)

    def test_account_missing_merchant_404(self):
        resp = self.client.post('/api/merchants/999999/account/', {
            'username': 'p45_404', 'password': 'secret123',
        }, format='json')
        self.assertEqual(resp.status_code, 404)

    def test_owner_field_read_only_in_update(self):
        hijack = User.objects.create_user(username='p45_hijack', password='x')
        ser = MerchantDetailSerializer(self.merchant, data={'owner': hijack.pk}, partial=True)
        self.assertTrue(ser.is_valid(), ser.errors)
        ser.save()
        self.merchant.refresh_from_db()
        self.assertIsNone(self.merchant.owner_id)


class MerchantConsoleTestBase(TestCase):
    def setUp(self):
        invalidate_permissions()
        self.merchant_a = create_merchant(name='控制台甲商')
        approve_merchant(self.merchant_a)
        self.merchant_b = create_merchant(name='控制台乙商')
        approve_merchant(self.merchant_b)
        self.owner_a, _ = bind_merchant_account(
            self.merchant_a, username='p45_console_a', password='secret123',
        )
        self.owner_b, _ = bind_merchant_account(
            self.merchant_b, username='p45_console_b', password='secret123',
        )
        self.buyer = User.objects.create_user(username='p45_buyer', password='x')
        self.plain = User.objects.create_user(username='p45_stray', password='x')

        self.client_a = APIClient()
        self.client_a.credentials(HTTP_AUTHORIZATION=f'Token {Token.objects.create(user=self.owner_a).key}')
        self.client_b = APIClient()
        self.client_b.credentials(HTTP_AUTHORIZATION=f'Token {Token.objects.create(user=self.owner_b).key}')
        self.client_plain = APIClient()
        self.client_plain.credentials(HTTP_AUTHORIZATION=f'Token {Token.objects.create(user=self.plain).key}')


class MerchantConsoleProductTest(MerchantConsoleTestBase):
    def setUp(self):
        super().setUp()
        self.p_on = _product('甲在售')
        assign_listing_merchant([self.p_on], self.merchant_a)
        self.p_off = _product('甲已下架')
        assign_listing_merchant([self.p_off], self.merchant_a)
        MallListing.objects.filter(product=self.p_off).update(status='off_sale')
        self.p_draft = _product('甲草稿', status='draft')
        assign_listing_merchant([self.p_draft], self.merchant_a)
        self.p_b = _product('乙在售')
        assign_listing_merchant([self.p_b], self.merchant_b)
        self.p_self = _product('自营商品')

    def test_list_scoped_to_owned_merchant(self):
        resp = self.client_a.get('/api/merchant/products/')
        self.assertEqual(resp.status_code, 200)
        ids = {row['id'] for row in resp.data['results']}
        self.assertEqual(ids, {self.p_on.pk, self.p_off.pk, self.p_draft.pk})
        self.assertNotIn(self.p_b.pk, ids)
        self.assertNotIn(self.p_self.pk, ids)

    def test_list_filters(self):
        resp = self.client_a.get('/api/merchant/products/', {'listing_status': 'on_sale'})
        ids = {row['id'] for row in resp.data['results']}
        self.assertEqual(ids, {self.p_on.pk})
        resp = self.client_a.get('/api/merchant/products/', {'status': 'draft'})
        self.assertEqual([row['id'] for row in resp.data['results']], [self.p_draft.pk])
        resp = self.client_a.get('/api/merchant/products/', {'search': '已下架'})
        self.assertEqual([row['id'] for row in resp.data['results']], [self.p_off.pk])

    def test_list_requires_permission(self):
        self.assertEqual(self.client_plain.get('/api/merchant/products/').status_code, 403)
        self.assertEqual(APIClient().get('/api/merchant/products/').status_code, 401)

    def test_shelf_off_and_on(self):
        resp = self.client_a.put(f'/api/merchant/products/{self.p_on.pk}/shelf/', {'status': 'off_sale'})
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertEqual(resp.data['listing_status'], 'off_sale')
        resp = self.client_a.put(f'/api/merchant/products/{self.p_off.pk}/shelf/', {'status': 'on_sale'})
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertEqual(resp.data['listing_status'], 'on_sale')

    def test_shelf_other_merchant_product_404(self):
        resp = self.client_a.put(f'/api/merchant/products/{self.p_b.pk}/shelf/', {'status': 'off_sale'})
        self.assertEqual(resp.status_code, 404)
        self.assertEqual(self.client_a.put(f'/api/merchant/products/{self.p_self.pk}/shelf/', {'status': 'on_sale'}).status_code, 404)

    def test_shelf_invalid_status_400(self):
        resp = self.client_a.put(f'/api/merchant/products/{self.p_on.pk}/shelf/', {'status': 'oops'})
        self.assertEqual(resp.status_code, 400)

    def test_shelf_unpublished_on_sale_400(self):
        resp = self.client_a.put(f'/api/merchant/products/{self.p_draft.pk}/shelf/', {'status': 'on_sale'})
        self.assertEqual(resp.status_code, 400)
        self.assertIn('未发布', resp.data['error'])

    def test_shelf_blocked_when_merchant_suspended(self):
        suspend_merchant(self.merchant_a)
        resp = self.client_a.put(f'/api/merchant/products/{self.p_on.pk}/shelf/', {'status': 'off_sale'})
        self.assertEqual(resp.status_code, 403)

    def test_list_empty_for_superuser_without_ownership(self):
        admin = User.objects.create_superuser(username='p45_super', password='x')
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f'Token {Token.objects.create(user=admin).key}')
        resp = client.get('/api/merchant/products/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['count'], 0)


class MerchantConsoleOrderTest(MerchantConsoleTestBase):
    def setUp(self):
        super().setUp()
        self.order_a = _order(self.buyer, self.merchant_a, 'P45-ORD-A1')
        self.order_b = _order(self.buyer, self.merchant_b, 'P45-ORD-B1')

    def test_order_list_scoped(self):
        resp = self.client_a.get('/api/merchant/orders/')
        self.assertEqual(resp.status_code, 200)
        ids = {row['id'] for row in resp.data['results']}
        self.assertEqual(ids, {self.order_a.pk})

    def test_confirm_own_order(self):
        resp = self.client_a.put(f'/api/merchant/orders/{self.order_a.pk}/confirm/')
        self.assertEqual(resp.status_code, 200, resp.data)
        self.order_a.refresh_from_db()
        self.assertEqual(self.order_a.status, 'confirmed')

    def test_confirm_other_merchant_order_404(self):
        resp = self.client_a.put(f'/api/merchant/orders/{self.order_b.pk}/confirm/')
        self.assertEqual(resp.status_code, 404)
        self.order_b.refresh_from_db()
        self.assertEqual(self.order_b.status, 'pending')

    def test_confirm_illegal_state_400(self):
        self.order_a.status = 'confirmed'
        self.order_a.save(update_fields=['status'])
        resp = self.client_a.put(f'/api/merchant/orders/{self.order_a.pk}/confirm/')
        self.assertEqual(resp.status_code, 400)

    def test_ship_after_confirm(self):
        self.client_a.put(f'/api/merchant/orders/{self.order_a.pk}/confirm/')
        resp = self.client_a.put(f'/api/merchant/orders/{self.order_a.pk}/ship/')
        self.assertEqual(resp.status_code, 200, resp.data)
        self.order_a.refresh_from_db()
        self.assertEqual(self.order_a.status, 'shipped')

    def test_ship_pending_rejected_400(self):
        resp = self.client_a.put(f'/api/merchant/orders/{self.order_a.pk}/ship/')
        self.assertEqual(resp.status_code, 400)

    def test_mutations_blocked_when_suspended(self):
        suspend_merchant(self.merchant_a)
        resp = self.client_a.put(f'/api/merchant/orders/{self.order_a.pk}/confirm/')
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(self.client_a.put(f'/api/merchant/orders/{self.order_a.pk}/ship/').status_code, 403)

    def test_order_list_requires_permission(self):
        self.assertEqual(self.client_plain.get('/api/merchant/orders/').status_code, 403)


class MerchantConsoleSettlementTest(MerchantConsoleTestBase):
    def setUp(self):
        super().setUp()
        self.settlement_a = Settlement.objects.create(
            number='ST-P45-A1', merchant=self.merchant_a,
            period_start=datetime.date(2026, 1, 1), period_end=datetime.date(2026, 1, 31),
            total_sales=Decimal('100.00'), platform_commission=Decimal('5.00'),
            refund_amount=Decimal('0.00'), settlement_amount=Decimal('95.00'),
        )
        self.settlement_b = Settlement.objects.create(
            number='ST-P45-B1', merchant=self.merchant_b,
            period_start=datetime.date(2026, 1, 1), period_end=datetime.date(2026, 1, 31),
            total_sales=Decimal('50.00'), platform_commission=Decimal('2.50'),
            refund_amount=Decimal('0.00'), settlement_amount=Decimal('47.50'),
        )

    def test_list_scoped(self):
        resp = self.client_a.get('/api/merchant/settlements/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual([row['id'] for row in resp.data['results']], [self.settlement_a.pk])

    def test_list_status_filter(self):
        resp = self.client_a.get('/api/merchant/settlements/', {'status': 'paid'})
        self.assertEqual(resp.data['count'], 0)

    def test_detail_own(self):
        resp = self.client_a.get(f'/api/merchant/settlements/{self.settlement_a.pk}/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['number'], 'ST-P45-A1')
        self.assertIn('entries', resp.data)

    def test_detail_other_404(self):
        resp = self.client_a.get(f'/api/merchant/settlements/{self.settlement_b.pk}/')
        self.assertEqual(resp.status_code, 404)

    def test_list_requires_permission(self):
        self.assertEqual(self.client_plain.get('/api/merchant/settlements/').status_code, 403)


class MerchantMenuTreeTest(MerchantConsoleTestBase):
    def test_merchant_tree_contains_console_only(self):
        tree = user_menu_tree(self.owner_a)
        names = {node['menu_name'] for node in tree}

        def collect(nodes, acc):
            for node in nodes:
                acc.add(node['menu_name'])
                collect(node['children'], acc)

        all_names = set()
        collect(tree, all_names)
        self.assertEqual(names, {'入驻商工作台'})
        self.assertEqual(all_names, {'入驻商工作台', '我的商品', '我的订单', '我的结算单'})
        keys = user_permission_keys(self.owner_a)
        self.assertIn('merchant:order:confirm', keys)
        self.assertNotIn('mall:product:view', keys)

    def test_tenant_admin_does_not_hold_console_keys(self):
        invalidate_permissions()
        admin = User.objects.create_user(username='p45_tenant_admin', password='x')
        UserRole.objects.create(user=admin, role=Role.objects.get(role_code='tenant_admin'))
        invalidate_permissions()
        keys = user_permission_keys(admin)
        self.assertIn('mall:order:view', keys)
        self.assertNotIn('merchant:product:view', keys)
        self.assertNotIn('merchant:order:view', keys)
