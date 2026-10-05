"""P4-2 入驻商档案测试：D20 取号、状态机、归属分配、序列化器写穿与 API 权限。"""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from content.models import MediaFile
from listings.models import MallListing
from merchants.models import Merchant
from merchants.services import (
    MerchantError,
    approve_merchant,
    assign_listing_merchant,
    create_merchant,
    reject_merchant,
    resume_merchant,
    suspend_merchant,
    update_merchant,
)
from products.models import Product

User = get_user_model()


def _product(**kwargs):
    defaults = dict(title='测试商品', content='测试内容', status='published')
    defaults.update(kwargs)
    return Product.objects.create(**defaults)


class MerchantCreateServiceTest(TestCase):
    def test_create_assigns_code_with_mt_prefix(self):
        merchant = create_merchant(name='测试入驻商')
        self.assertTrue(merchant.code.startswith('MT'))
        self.assertEqual(merchant.status, 'pending')
        self.assertIsNone(merchant.approved_at)

    def test_create_auto_increments_code(self):
        first = create_merchant(name='入驻商甲')
        second = create_merchant(name='入驻商乙')
        self.assertNotEqual(first.code, second.code)
        self.assertEqual(int(second.code[-4:]), int(first.code[-4:]) + 1)

    def test_create_rejects_empty_name(self):
        with self.assertRaises(MerchantError):
            create_merchant(name='')

    def test_create_stores_profile_fields(self):
        merchant = create_merchant(
            name='完整档案', contact_name='张三', phone='13800000000',
            description='简介', license_number='91320000XXXX',
        )
        self.assertEqual(merchant.contact_name, '张三')
        self.assertEqual(merchant.phone, '13800000000')
        self.assertEqual(merchant.license_number, '91320000XXXX')
        self.assertIsNone(merchant.commission_rate)


class MerchantStateMachineTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='auditor', password='x')
        self.merchant = create_merchant(name='状态机入驻商')

    def test_approve_sets_status_and_auditor(self):
        approve_merchant(self.merchant, user=self.user, comment='通过')
        self.merchant.refresh_from_db()
        self.assertEqual(self.merchant.status, 'approved')
        self.assertIsNotNone(self.merchant.approved_at)
        self.assertEqual(self.merchant.approved_by_id, self.user.pk)
        self.assertEqual(self.merchant.review_comment, '通过')

    def test_reject_sets_rejected(self):
        reject_merchant(self.merchant, user=self.user, comment='资料不全')
        self.merchant.refresh_from_db()
        self.assertEqual(self.merchant.status, 'rejected')
        self.assertEqual(self.merchant.review_comment, '资料不全')

    def test_suspend_and_resume_flow(self):
        approve_merchant(self.merchant)
        suspend_merchant(self.merchant)
        self.merchant.refresh_from_db()
        self.assertEqual(self.merchant.status, 'suspended')
        resume_merchant(self.merchant)
        self.merchant.refresh_from_db()
        self.assertEqual(self.merchant.status, 'approved')

    def test_approve_twice_rejected(self):
        approve_merchant(self.merchant)
        with self.assertRaises(MerchantError):
            approve_merchant(self.merchant)

    def test_suspend_requires_approved(self):
        with self.assertRaises(MerchantError):
            suspend_merchant(self.merchant)

    def test_resume_requires_suspended(self):
        approve_merchant(self.merchant)
        with self.assertRaises(MerchantError):
            resume_merchant(self.merchant)

    def test_reject_requires_pending(self):
        approve_merchant(self.merchant)
        with self.assertRaises(MerchantError):
            reject_merchant(self.merchant)


class MerchantUpdateServiceTest(TestCase):
    def test_update_fields(self):
        merchant = create_merchant(name='旧名')
        update_merchant(merchant, name='新名', phone='13900000000')
        self.assertEqual(merchant.name, '新名')
        self.assertEqual(merchant.phone, '13900000000')

    def test_code_not_modifiable(self):
        merchant = create_merchant(name='不可改码')
        old_code = merchant.code
        update_merchant(merchant, code='MT-OTHER', name='新名')
        self.assertEqual(merchant.code, old_code)


class AssignListingMerchantTest(TestCase):
    def setUp(self):
        self.merchant = create_merchant(name='归属入驻商')

    def test_assign_writes_listing_merchant(self):
        product = _product()
        changed = assign_listing_merchant([product], self.merchant)
        self.assertEqual(changed, 1)
        self.assertEqual(
            MallListing.objects.get(product=product).merchant_id, self.merchant.pk,
        )

    def test_assign_creates_listing_for_legacy_product(self):
        product = _product()
        MallListing.objects.filter(product=product).delete()
        changed = assign_listing_merchant([Product.objects.get(pk=product.pk)], self.merchant)
        self.assertEqual(changed, 1)
        self.assertEqual(
            MallListing.objects.get(product=product).merchant_id, self.merchant.pk,
        )

    def test_assign_none_resets_to_self_operated(self):
        product = _product()
        assign_listing_merchant([product], self.merchant)
        changed = assign_listing_merchant([product], None)
        self.assertEqual(changed, 1)
        self.assertIsNone(MallListing.objects.get(product=product).merchant_id)

    def test_assign_same_merchant_counts_zero(self):
        product = _product()
        assign_listing_merchant([product], self.merchant)
        changed = assign_listing_merchant([product], self.merchant)
        self.assertEqual(changed, 0)

    def test_delete_merchant_clears_listing_assignment(self):
        product = _product()
        assign_listing_merchant([product], self.merchant)
        self.merchant.delete()
        self.assertIsNone(MallListing.objects.get(product=product).merchant_id)


class MerchantSerializerTest(TestCase):
    def test_create_serializer_generates_code(self):
        from merchants.serializers import MerchantCreateSerializer
        ser = MerchantCreateSerializer(data={
            'name': '序列化创建', 'contact_name': '李四', 'commission_rate': '0.05',
        })
        self.assertTrue(ser.is_valid(), ser.errors)
        merchant = ser.save()
        self.assertTrue(merchant.code.startswith('MT'))
        self.assertEqual(merchant.status, 'pending')
        self.assertEqual(merchant.commission_rate, Decimal('0.05'))

    def test_commission_rate_range_validated(self):
        from merchants.serializers import MerchantCreateSerializer
        ser = MerchantCreateSerializer(data={'name': '超范围', 'commission_rate': '1.5'})
        self.assertFalse(ser.is_valid())
        self.assertIn('commission_rate', ser.errors)

    def test_update_serializer_writes_logo(self):
        from merchants.serializers import MerchantDetailSerializer
        media = MediaFile.objects.create(title='logo', external_url='https://cdn.example.com/logo.png')
        merchant = create_merchant(name='带 Logo')
        ser = MerchantDetailSerializer(merchant, data={'logo_id': media.pk}, partial=True)
        self.assertTrue(ser.is_valid(), ser.errors)
        ser.save()
        merchant.refresh_from_db()
        self.assertEqual(merchant.logo_id, media.pk)

    def test_update_serializer_clears_logo_with_null(self):
        from merchants.serializers import MerchantDetailSerializer
        media = MediaFile.objects.create(title='logo', external_url='https://cdn.example.com/logo.png')
        merchant = create_merchant(name='清 Logo', logo=media)
        ser = MerchantDetailSerializer(merchant, data={'logo_id': None}, partial=True)
        self.assertTrue(ser.is_valid(), ser.errors)
        ser.save()
        merchant.refresh_from_db()
        self.assertIsNone(merchant.logo_id)

    def test_update_serializer_rejects_missing_media(self):
        from merchants.serializers import MerchantDetailSerializer
        merchant = create_merchant(name='素材不存在')
        ser = MerchantDetailSerializer(merchant, data={'logo_id': 999999}, partial=True)
        self.assertFalse(ser.is_valid())
        self.assertIn('logo_id', ser.errors)

    def test_list_serializer_fields(self):
        from merchants.serializers import MerchantListSerializer
        merchant = create_merchant(name='列表字段', contact_name='王五', phone='13700000000')
        data = MerchantListSerializer(merchant).data
        for field in ('id', 'code', 'name', 'status', 'contact_name', 'phone', 'logo_url'):
            self.assertIn(field, data)
        self.assertIsNone(data['logo_url'])


class MerchantApiTest(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(username='p4admin', password='x')
        self.plain = User.objects.create_user(username='p4plain', password='x')
        self.client = APIClient()
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {Token.objects.create(user=self.admin).key}')
        self.plain_client = APIClient()
        self.plain_client.credentials(HTTP_AUTHORIZATION=f'Token {Token.objects.create(user=self.plain).key}')

    def test_list_requires_authentication(self):
        resp = APIClient().get('/api/merchants/')
        self.assertEqual(resp.status_code, 401)

    def test_list_forbidden_without_permission(self):
        resp = self.plain_client.get('/api/merchants/')
        self.assertEqual(resp.status_code, 403)

    def test_create_and_list(self):
        resp = self.client.post('/api/merchants/create/', {
            'name': 'API 入驻商', 'contact_name': '李四', 'commission_rate': '0.05',
        })
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertTrue(resp.data['code'].startswith('MT'))
        self.assertEqual(resp.data['status'], 'pending')
        self.assertEqual(resp.data['status_display'], '待审核')

        listing = self.client.get('/api/merchants/', {'search': 'API 入驻商'})
        self.assertEqual(listing.status_code, 200)
        self.assertEqual(listing.data['count'], 1)

    def test_list_search_and_status_filter(self):
        approved = create_merchant(name='搜索甲', contact_name='甲联系人')
        approve_merchant(approved)
        create_merchant(name='搜索乙')
        resp = self.client.get('/api/merchants/', {'status': 'pending'})
        self.assertEqual(resp.data['count'], 1)
        self.assertEqual(resp.data['results'][0]['name'], '搜索乙')
        resp = self.client.get('/api/merchants/', {'search': '甲联系人'})
        self.assertEqual(resp.data['count'], 1)
        self.assertEqual(resp.data['results'][0]['name'], '搜索甲')
        resp = self.client.get('/api/merchants/', {'search': 'MT'})
        self.assertEqual(resp.data['count'], 2)

    def test_detail_update_and_code_immutable(self):
        merchant = create_merchant(name='详情入驻商')
        resp = self.client.get(f'/api/merchants/{merchant.pk}/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['code'], merchant.code)

        resp = self.client.patch(f'/api/merchants/{merchant.pk}/update/', {
            'name': '改名入驻商', 'phone': '13600000000', 'code': 'MT-HACK',
        })
        self.assertEqual(resp.status_code, 200, resp.data)
        merchant.refresh_from_db()
        self.assertEqual(merchant.name, '改名入驻商')
        self.assertEqual(merchant.phone, '13600000000')
        self.assertNotEqual(merchant.code, 'MT-HACK')

    def test_transitions_via_api(self):
        merchant = create_merchant(name='API 状态机')
        resp = self.client.post(f'/api/merchants/{merchant.pk}/approve/', {'comment': '同意'})
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertEqual(resp.data['status'], 'approved')
        self.assertEqual(resp.data['approved_by'], self.admin.pk)

        resp = self.client.post(f'/api/merchants/{merchant.pk}/approve/')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('仅待审核', resp.data['error'])

        resp = self.client.post(f'/api/merchants/{merchant.pk}/suspend/')
        self.assertEqual(resp.data['status'], 'suspended')
        resp = self.client.post(f'/api/merchants/{merchant.pk}/resume/')
        self.assertEqual(resp.data['status'], 'approved')

    def test_reject_via_api(self):
        merchant = create_merchant(name='API 驳回')
        resp = self.client.post(f'/api/merchants/{merchant.pk}/reject/', {'comment': '资料不全'})
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertEqual(resp.data['status'], 'rejected')
        self.assertEqual(resp.data['review_comment'], '资料不全')

    def test_delete_via_api(self):
        merchant = create_merchant(name='待删除')
        resp = self.client.delete(f'/api/merchants/{merchant.pk}/delete/')
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(Merchant.objects.filter(pk=merchant.pk).exists())

    def test_delete_with_orders_rejected(self):
        from orders.models import Channel, Order

        merchant = create_merchant(name='有单入驻商')
        Order.objects.create(
            user=self.admin, merchant=merchant,
            channel=Channel.objects.get_or_create(code='mall', defaults={'name': '商城'})[0],
            order_number='MT-GUARD-001', total_amount=10, final_amount=10,
        )
        resp = self.client.delete(f'/api/merchants/{merchant.pk}/delete/')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('不可删除', resp.data['error'])
        self.assertTrue(Merchant.objects.filter(pk=merchant.pk).exists())

    def test_detail_missing_404(self):
        resp = self.client.get('/api/merchants/999999/')
        self.assertEqual(resp.status_code, 404)

    def test_assign_products_via_api(self):
        merchant = create_merchant(name='分配入驻商')
        approve_merchant(merchant)
        product = _product()
        resp = self.client.post('/api/merchants/assign-products/', {
            'product_ids': [product.pk], 'merchant_id': merchant.pk,
        }, format='json')
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertEqual(resp.data['changed'], 1)
        self.assertEqual(
            MallListing.objects.get(product=product).merchant_id, merchant.pk,
        )

    def test_assign_products_requires_approved_merchant(self):
        merchant = create_merchant(name='未审核')
        product = _product()
        resp = self.client.post('/api/merchants/assign-products/', {
            'product_ids': [product.pk], 'merchant_id': merchant.pk,
        }, format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('仅已通过', resp.data['error'])
        self.assertIsNone(MallListing.objects.get(product=product).merchant_id)

    def test_assign_products_null_merchant_resets_self_operated(self):
        merchant = create_merchant(name='改回自营')
        approve_merchant(merchant)
        product = _product()
        assign_listing_merchant([product], merchant)
        resp = self.client.post('/api/merchants/assign-products/', {
            'product_ids': [product.pk], 'merchant_id': None,
        }, format='json')
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertIsNone(resp.data['merchant_id'])
        self.assertIsNone(MallListing.objects.get(product=product).merchant_id)

    def test_assign_products_empty_ids_400(self):
        resp = self.client.post('/api/merchants/assign-products/', {
            'product_ids': [],
        }, format='json')
        self.assertEqual(resp.status_code, 400)

    def test_assign_products_missing_product_400(self):
        merchant = create_merchant(name='部分缺失')
        approve_merchant(merchant)
        product = _product()
        resp = self.client.post('/api/merchants/assign-products/', {
            'product_ids': [product.pk, 999999], 'merchant_id': merchant.pk,
        }, format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('部分商品不存在', resp.data['error'])


class ProductMerchantFieldTest(TestCase):
    def setUp(self):
        self.merchant = create_merchant(name='筛选入驻商')
        self.assigned = _product(title='归属商品')
        self.self_operated = _product(title='自营商品')
        assign_listing_merchant([self.assigned], self.merchant)
        self.client = APIClient()

    def test_serializer_exposes_merchant_fields(self):
        from products.serializers import ProductSerializer
        data = ProductSerializer(Product.objects.get(pk=self.assigned.pk)).data
        self.assertEqual(data['merchant_id'], self.merchant.pk)
        self.assertEqual(data['merchant_name'], self.merchant.name)
        data_self = ProductSerializer(Product.objects.get(pk=self.self_operated.pk)).data
        self.assertIsNone(data_self['merchant_id'])
        self.assertIsNone(data_self['merchant_name'])

    def test_product_list_filter_by_merchant(self):
        resp = self.client.get('/api/products/', {'merchant_id': self.merchant.pk})
        self.assertEqual(resp.status_code, 200)
        ids = [item['id'] for item in resp.data['results']]
        self.assertIn(self.assigned.pk, ids)
        self.assertNotIn(self.self_operated.pk, ids)

    def test_product_list_filter_self_operated(self):
        resp = self.client.get('/api/products/', {'merchant_id': 'self'})
        self.assertEqual(resp.status_code, 200)
        ids = [item['id'] for item in resp.data['results']]
        self.assertIn(self.self_operated.pk, ids)
        self.assertNotIn(self.assigned.pk, ids)
