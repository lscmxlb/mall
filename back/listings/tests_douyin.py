"""P4-6 抖音渠道测试：模型默认值、网关守卫与回填（mock 适配器）、API 权限与筛选。

插件启用态下的真实调用链（apply→approve→enable→invoke→mock）由
`back/docs/test/p4_6_douyin_e2e.sh` HTTP 级覆盖；此处用 mock.patch 隔离控制平面。
"""
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from listings.douyin import (
    DouyinError,
    build_push_payload,
    plugin_enabled,
    set_douyin_shelf,
    sync_douyin_listing,
)
from listings.models import DouyinListing
from listings.services import ensure_douyin_listing
from products.models import Product, Sku
from roles.services import invalidate_permissions
from service_plugins.protocol import ServicePluginError

User = get_user_model()


def _product(**kwargs):
    defaults = dict(title='P4-6 测试商品', content='测试内容', status='draft')
    defaults.update(kwargs)
    product = Product.objects.create(**defaults)
    Sku.objects.create(
        product=product, code=f'P46-{product.pk}', price=Decimal('19.90'), is_active=True,
    )
    return product


class DouyinListingModelTest(TestCase):
    def test_ensure_creates_defaults_and_is_idempotent(self):
        p = _product()
        listing = ensure_douyin_listing(p)
        self.assertEqual(listing.status, 'off_sale')
        self.assertEqual(listing.external_id, '')
        self.assertEqual(listing.external_status, '')
        self.assertIsNone(listing.last_synced_at)
        again = ensure_douyin_listing(Product.objects.get(pk=p.pk))
        self.assertEqual(again.pk, listing.pk)
        self.assertEqual(DouyinListing.objects.filter(product=p).count(), 1)

    def test_reverse_accessor(self):
        p = _product()
        ensure_douyin_listing(p)
        self.assertEqual(Product.objects.get(pk=p.pk).douyin_listing.status, 'off_sale')


class BuildPushPayloadTest(TestCase):
    def test_payload_contains_spu_and_skus(self):
        p = _product(title='P4-6 载荷商品', summary='摘要文本')
        listing = ensure_douyin_listing(p)
        payload = build_push_payload(Product.objects.get(pk=p.pk), listing)
        self.assertEqual(payload['product_id'], p.pk)
        self.assertEqual(payload['title'], 'P4-6 载荷商品')
        self.assertEqual(payload['description'], '摘要文本')
        self.assertEqual(payload['local_listing_id'], listing.pk)
        self.assertEqual(len(payload['skus']), 1)
        self.assertEqual(payload['skus'][0]['code'], f'P46-{p.pk}')
        self.assertEqual(payload['skus'][0]['price'], '19.90')


class SyncGatewayTest(TestCase):
    def test_draft_product_rejected_before_plugin(self):
        p = _product(status='draft')
        with self.assertRaisesMessage(DouyinError, '商品未发布'):
            sync_douyin_listing(p, tenant=None)

    def test_sync_failure_backfills_message(self):
        p = _product(status='published')
        with patch('listings.douyin.invoke_plugin',
                   side_effect=ServicePluginError('租户未开通插件：douyin')):
            with self.assertRaisesMessage(DouyinError, '租户未开通插件：douyin'):
                sync_douyin_listing(p, tenant=None)
        listing = DouyinListing.objects.get(product=p)
        self.assertEqual(listing.external_id, '')
        self.assertIn('未开通插件', listing.sync_message)

    def test_sync_success_backfills_external_fields(self):
        p = _product(status='published')
        with patch('listings.douyin.invoke_plugin', return_value={
            'external_id': f'mock_douyin_{p.pk}', 'external_status': 'approved',
            'message': '调试环境模拟同步成功', 'debug': True,
        }) as mocked:
            listing = sync_douyin_listing(p, tenant=None)
        mocked.assert_called_once()
        self.assertEqual(listing.external_id, f'mock_douyin_{p.pk}')
        self.assertEqual(listing.external_status, 'approved')
        self.assertIsNotNone(listing.last_synced_at)
        self.assertEqual(listing.status, 'off_sale')

    def test_shelf_requires_synced(self):
        p = _product(status='published')
        with self.assertRaisesMessage(DouyinError, '请先将商品同步到抖音'):
            set_douyin_shelf(p, tenant=None, status='on_sale')

    def test_shelf_invalid_status(self):
        p = _product(status='published')
        ensure_douyin_listing(p)
        with self.assertRaisesMessage(DouyinError, '无效的抖音状态'):
            set_douyin_shelf(p, tenant=None, status='unknown')

    def test_shelf_same_status_noop(self):
        p = _product(status='published')
        listing = ensure_douyin_listing(p)
        listing.external_id = f'mock_douyin_{p.pk}'
        listing.save(update_fields=['external_id'])
        with patch('listings.douyin.invoke_plugin') as mocked:
            result = set_douyin_shelf(p, tenant=None, status='off_sale')
        mocked.assert_not_called()
        self.assertEqual(result.status, 'off_sale')

    def test_shelf_on_sale_success(self):
        p = _product(status='published')
        listing = ensure_douyin_listing(p)
        listing.external_id = f'mock_douyin_{p.pk}'
        listing.save(update_fields=['external_id'])
        with patch('listings.douyin.invoke_plugin', return_value={
            'success': True, 'external_status': 'on_sale', 'debug': True,
        }) as mocked:
            listing = set_douyin_shelf(p, tenant=None, status='on_sale')
        self.assertEqual(mocked.call_args[0][2], 'set_status')
        self.assertEqual(listing.status, 'on_sale')
        self.assertEqual(listing.external_status, 'on_sale')
        self.assertIn('上架', listing.sync_message)

    def test_shelf_failure_raises_douyin_error(self):
        p = _product(status='published')
        listing = ensure_douyin_listing(p)
        listing.external_id = f'mock_douyin_{p.pk}'
        listing.save(update_fields=['external_id'])
        with patch('listings.douyin.invoke_plugin',
                   side_effect=ServicePluginError('租户未开通插件：douyin')):
            with self.assertRaisesMessage(DouyinError, '未开通插件'):
                set_douyin_shelf(p, tenant=None, status='on_sale')

    def test_plugin_enabled_false_without_tenant(self):
        self.assertFalse(plugin_enabled(None))


class DouyinApiTest(TestCase):
    def setUp(self):
        invalidate_permissions()
        self.admin = User.objects.create_superuser(
            username='p46_admin', password='secret123', email='p46@example.com',
        )
        self.plain = User.objects.create_user(username='p46_plain', password='secret123')
        self.client = APIClient()
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {Token.objects.create(user=self.admin).key}')
        self.plain_client = APIClient()
        self.plain_client.credentials(HTTP_AUTHORIZATION=f'Token {Token.objects.create(user=self.plain).key}')

    def test_list_requires_authentication(self):
        self.assertEqual(APIClient().get('/api/media/douyin/listings/').status_code, 401)

    def test_list_forbidden_without_permission(self):
        resp = self.plain_client.get('/api/media/douyin/listings/')
        self.assertEqual(resp.status_code, 403)

    def test_list_empty_for_superuser(self):
        resp = self.client.get('/api/media/douyin/listings/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['count'], 0)

    def test_list_filters_and_serializer_fields(self):
        synced = _product(title='P4-6 已同步商品', status='published')
        pending = _product(title='P4-6 待同步商品', status='published')
        s1 = ensure_douyin_listing(synced)
        s1.status, s1.external_id, s1.external_status = 'on_sale', 'mock_douyin_1', 'approved'
        s1.save()
        ensure_douyin_listing(pending)

        resp = self.client.get('/api/media/douyin/listings/?status=on_sale')
        self.assertEqual(resp.data['count'], 1)
        row = resp.data['results'][0]
        self.assertEqual(row['product_title'], 'P4-6 已同步商品')
        self.assertEqual(row['external_id'], 'mock_douyin_1')
        self.assertEqual(row['status'], 'on_sale')

        resp = self.client.get('/api/media/douyin/listings/?synced=1')
        self.assertEqual(resp.data['count'], 1)
        resp = self.client.get('/api/media/douyin/listings/?synced=0')
        self.assertEqual(resp.data['count'], 1)
        resp = self.client.get('/api/media/douyin/listings/?search=待同步')
        self.assertEqual(resp.data['count'], 1)

    def test_sync_missing_product_404(self):
        resp = self.client.post('/api/media/douyin/listings/999999/sync/')
        self.assertEqual(resp.status_code, 404)

    def test_sync_requires_permission(self):
        p = _product(status='published')
        self.assertEqual(self.plain_client.post(f'/api/media/douyin/listings/{p.pk}/sync/').status_code, 403)
        self.assertEqual(self.plain_client.post(f'/api/media/douyin/listings/{p.pk}/on-sale/').status_code, 403)

    def test_sync_draft_product_400(self):
        p = _product(status='draft')
        resp = self.client.post(f'/api/media/douyin/listings/{p.pk}/sync/')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('商品未发布', resp.data['error'])

    def test_sync_plugin_error_400(self):
        p = _product(status='published')
        with patch('listings.douyin.invoke_plugin',
                   side_effect=ServicePluginError('租户未开通插件：douyin')):
            resp = self.client.post(f'/api/media/douyin/listings/{p.pk}/sync/')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('未开通插件', resp.data['error'])

    def test_sync_and_shelf_flow_with_mocked_plugin(self):
        p = _product(status='published')
        with patch('listings.douyin.invoke_plugin', return_value={
            'external_id': f'mock_douyin_{p.pk}', 'external_status': 'approved', 'debug': True,
        }):
            resp = self.client.post(f'/api/media/douyin/listings/{p.pk}/sync/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['listing']['external_id'], f'mock_douyin_{p.pk}')

        with patch('listings.douyin.invoke_plugin',
                   side_effect=ServicePluginError('租户未开通插件：douyin')):
            resp = self.client.post(f'/api/media/douyin/listings/{p.pk}/on-sale/')
        self.assertEqual(resp.status_code, 400)  # 插件拒绝（模拟未开通）

        with patch('listings.douyin.invoke_plugin', return_value={
            'success': True, 'external_status': 'on_sale', 'debug': True,
        }):
            resp = self.client.post(f'/api/media/douyin/listings/{p.pk}/on-sale/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['status'], 'on_sale')

        with patch('listings.douyin.invoke_plugin',
                   side_effect=ServicePluginError('租户未开通插件：douyin')):
            resp = self.client.post(f'/api/media/douyin/listings/{p.pk}/off-sale/')
        self.assertEqual(resp.status_code, 400)

        with patch('listings.douyin.invoke_plugin', return_value={
            'success': True, 'external_status': 'off_sale', 'debug': True,
        }):
            resp = self.client.post(f'/api/media/douyin/listings/{p.pk}/off-sale/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['status'], 'off_sale')
