"""P4-7 视频号/小红书渠道测试：模型默认值、通用网关、mock 适配器与 API 契约。

抖音（P4-6）已有 `tests_douyin.py` 覆盖同一套契约；本文件用参数化方式对
视频号与小红书重复关键断言，保证三渠道行为一致且互不串数据。
插件启用态下的真实调用链（apply→approve→enable→invoke→mock）由
`back/docs/test/p4_7_channels_e2e.sh` HTTP 级覆盖；此处用 mock.patch 隔离控制平面。
"""
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from listings import xiaohongshu, wechat_channels
from listings.channels import ChannelError, build_push_payload, plugin_enabled
from listings.models import DouyinListing, WechatChannelsListing, XiaohongshuListing
from listings.services import ensure_wechat_channels_listing, ensure_xiaohongshu_listing
from products.models import Product, Sku
from roles.services import invalidate_permissions
from service_plugins.models import TenantPlugin
from service_plugins.protocol import (
    ServicePluginError,
    get_adapter,
    registered_codes,
)

User = get_user_model()

CHANNELS = [
    {
        'key': 'wechat_channels',
        'label': '视频号',
        'prefix': 'wechat-channels',
        'mock_prefix': 'mock_wxch_',
        'model': WechatChannelsListing,
        'ensure': ensure_wechat_channels_listing,
        'reverse': 'wechat_channels_listing',
        'sync': wechat_channels.sync_wechat_channels_listing,
        'shelf': wechat_channels.set_wechat_channels_shelf,
        'error': wechat_channels.WechatChannelsError,
        'enabled': wechat_channels.plugin_enabled,
    },
    {
        'key': 'xiaohongshu',
        'label': '小红书',
        'prefix': 'xiaohongshu',
        'mock_prefix': 'mock_xhs_',
        'model': XiaohongshuListing,
        'ensure': ensure_xiaohongshu_listing,
        'reverse': 'xiaohongshu_listing',
        'sync': xiaohongshu.sync_xiaohongshu_listing,
        'shelf': xiaohongshu.set_xiaohongshu_shelf,
        'error': xiaohongshu.XiaohongshuError,
        'enabled': xiaohongshu.plugin_enabled,
    },
]


def _product(**kwargs):
    defaults = dict(title='P4-7 测试商品', content='测试内容', status='draft')
    defaults.update(kwargs)
    product = Product.objects.create(**defaults)
    Sku.objects.create(
        product=product, code=f'P47-{product.pk}', price=Decimal('29.90'), is_active=True,
    )
    return product


class ChannelModelTest(TestCase):
    def test_ensure_creates_defaults_and_is_idempotent(self):
        for ch in CHANNELS:
            with self.subTest(channel=ch['key']):
                p = _product(title=f"P4-7 {ch['label']}默认值商品")
                listing = ch['ensure'](p)
                self.assertEqual(listing.status, 'off_sale')
                self.assertEqual(listing.external_id, '')
                self.assertEqual(listing.external_status, '')
                self.assertIsNone(listing.last_synced_at)
                again = ch['ensure'](Product.objects.get(pk=p.pk))
                self.assertEqual(again.pk, listing.pk)
                self.assertEqual(ch['model'].objects.filter(product=p).count(), 1)

    def test_reverse_accessor(self):
        for ch in CHANNELS:
            with self.subTest(channel=ch['key']):
                p = _product(title=f"P4-7 {ch['label']}反向关联商品")
                ch['ensure'](p)
                self.assertEqual(getattr(Product.objects.get(pk=p.pk), ch['reverse']).status, 'off_sale')

    def test_channels_do_not_create_each_other(self):
        p = _product(title='P4-7 隔离商品')
        ensure_wechat_channels_listing(p)
        self.assertTrue(WechatChannelsListing.objects.filter(product=p).exists())
        self.assertFalse(XiaohongshuListing.objects.filter(product=p).exists())
        self.assertFalse(DouyinListing.objects.filter(product=p).exists())


class BuildPushPayloadTest(TestCase):
    def test_payload_contains_spu_and_skus(self):
        for ch in CHANNELS:
            with self.subTest(channel=ch['key']):
                p = _product(title=f"P4-7 {ch['label']}载荷商品", summary='摘要文本')
                listing = ch['ensure'](p)
                payload = build_push_payload(Product.objects.get(pk=p.pk), listing)
                self.assertEqual(payload['product_id'], p.pk)
                self.assertEqual(payload['title'], f"P4-7 {ch['label']}载荷商品")
                self.assertEqual(payload['description'], '摘要文本')
                self.assertEqual(payload['local_listing_id'], listing.pk)
                self.assertEqual(len(payload['skus']), 1)
                self.assertEqual(payload['skus'][0]['code'], f'P47-{p.pk}')
                self.assertEqual(payload['skus'][0]['price'], '29.90')


class SyncGatewayTest(TestCase):
    def test_draft_product_rejected_before_plugin(self):
        for ch in CHANNELS:
            with self.subTest(channel=ch['key']):
                p = _product(status='draft', title=f"P4-7 {ch['label']}草稿商品")
                with patch('listings.channels.invoke_plugin') as mocked:
                    with self.assertRaisesMessage(ch['error'], f"商品未发布，不能同步到{ch['label']}"):
                        ch['sync'](p, tenant=None)
                mocked.assert_not_called()

    def test_sync_failure_backfills_message(self):
        for ch in CHANNELS:
            with self.subTest(channel=ch['key']):
                p = _product(status='published', title=f"P4-7 {ch['label']}失败商品")
                with patch('listings.channels.invoke_plugin',
                           side_effect=ServicePluginError(f"租户未开通插件：{ch['key']}")):
                    with self.assertRaisesMessage(ch['error'], '未开通插件'):
                        ch['sync'](p, tenant=None)
                listing = ch['model'].objects.get(product=p)
                self.assertEqual(listing.external_id, '')
                self.assertIn('未开通插件', listing.sync_message)

    def test_sync_success_backfills_external_fields(self):
        for ch in CHANNELS:
            with self.subTest(channel=ch['key']):
                p = _product(status='published', title=f"P4-7 {ch['label']}成功商品")
                with patch('listings.channels.invoke_plugin', return_value={
                    'external_id': f"{ch['mock_prefix']}{p.pk}", 'external_status': 'approved',
                    'message': '调试环境模拟同步成功', 'debug': True,
                }) as mocked:
                    listing = ch['sync'](p, tenant=None)
                mocked.assert_called_once()
                self.assertEqual(mocked.call_args[0][1], ch['key'])
                self.assertEqual(mocked.call_args[0][2], 'push_product')
                self.assertEqual(listing.external_id, f"{ch['mock_prefix']}{p.pk}")
                self.assertEqual(listing.external_status, 'approved')
                self.assertIsNotNone(listing.last_synced_at)
                self.assertEqual(listing.status, 'off_sale')

    def test_plugin_enabled_false_without_tenant(self):
        self.assertFalse(plugin_enabled(None, 'wechat_channels'))
        self.assertFalse(plugin_enabled(None, 'xiaohongshu'))
        for ch in CHANNELS:
            with self.subTest(channel=ch['key']):
                self.assertFalse(ch['enabled'](None))

    def test_plugin_enabled_true_when_enabled(self):
        with patch('listings.channels.tenant_plugin_status',
                   return_value=TenantPlugin.Status.ENABLED):
            for ch in CHANNELS:
                with self.subTest(channel=ch['key']):
                    self.assertTrue(ch['enabled'](object()))


class ShelfGatewayTest(TestCase):
    def _synced_product(self, ch):
        p = _product(status='published', title=f"P4-7 {ch['label']}上下架商品")
        listing = ch['ensure'](p)
        listing.external_id = f"{ch['mock_prefix']}{p.pk}"
        listing.save(update_fields=['external_id'])
        return p

    def test_shelf_requires_synced(self):
        for ch in CHANNELS:
            with self.subTest(channel=ch['key']):
                p = _product(status='published', title=f"P4-7 {ch['label']}未同步商品")
                with self.assertRaisesMessage(ch['error'], f"请先将商品同步到{ch['label']}"):
                    ch['shelf'](p, tenant=None, status='on_sale')

    def test_shelf_invalid_status(self):
        for ch in CHANNELS:
            with self.subTest(channel=ch['key']):
                p = _product(status='published', title=f"P4-7 {ch['label']}非法状态商品")
                ch['ensure'](p)
                with self.assertRaisesMessage(ch['error'], f"无效的{ch['label']}状态"):
                    ch['shelf'](p, tenant=None, status='unknown')

    def test_shelf_same_status_noop(self):
        for ch in CHANNELS:
            with self.subTest(channel=ch['key']):
                p = self._synced_product(ch)
                with patch('listings.channels.invoke_plugin') as mocked:
                    result = ch['shelf'](p, tenant=None, status='off_sale')
                mocked.assert_not_called()
                self.assertEqual(result.status, 'off_sale')

    def test_shelf_on_sale_success(self):
        for ch in CHANNELS:
            with self.subTest(channel=ch['key']):
                p = self._synced_product(ch)
                with patch('listings.channels.invoke_plugin', return_value={
                    'success': True, 'external_status': 'on_sale', 'debug': True,
                }) as mocked:
                    listing = ch['shelf'](p, tenant=None, status='on_sale')
                self.assertEqual(mocked.call_args[0][1], ch['key'])
                self.assertEqual(mocked.call_args[0][2], 'set_status')
                self.assertEqual(listing.status, 'on_sale')
                self.assertEqual(listing.external_status, 'on_sale')
                self.assertIn('上架', listing.sync_message)

    def test_shelf_off_sale_success(self):
        for ch in CHANNELS:
            with self.subTest(channel=ch['key']):
                p = self._synced_product(ch)
                # 直接置位为在售，避免依赖插件调用
                listing = ch['model'].objects.get(product=p)
                listing.status = 'on_sale'
                listing.save(update_fields=['status'])
                with patch('listings.channels.invoke_plugin', return_value={
                    'success': True, 'external_status': 'off_sale', 'debug': True,
                }):
                    listing = ch['shelf'](Product.objects.get(pk=p.pk), tenant=None, status='off_sale')
                self.assertEqual(listing.status, 'off_sale')
                self.assertEqual(listing.external_status, 'off_sale')
                self.assertIn('下架', listing.sync_message)

    def test_shelf_platform_reject_raises(self):
        for ch in CHANNELS:
            with self.subTest(channel=ch['key']):
                p = self._synced_product(ch)
                with patch('listings.channels.invoke_plugin', return_value={
                    'success': False, 'message': '平台拒绝操作',
                }):
                    with self.assertRaisesMessage(ch['error'], '平台拒绝操作'):
                        ch['shelf'](p, tenant=None, status='on_sale')

    def test_shelf_failure_raises_channel_error(self):
        for ch in CHANNELS:
            with self.subTest(channel=ch['key']):
                p = self._synced_product(ch)
                with patch('listings.channels.invoke_plugin',
                           side_effect=ServicePluginError(f"租户未开通插件：{ch['key']}")):
                    with self.assertRaisesMessage(ch['error'], '未开通插件'):
                        ch['shelf'](p, tenant=None, status='on_sale')

    def test_error_hierarchy(self):
        self.assertTrue(issubclass(wechat_channels.WechatChannelsError, ChannelError))
        self.assertTrue(issubclass(xiaohongshu.XiaohongshuError, ChannelError))


class ChannelAdapterTest(TestCase):
    """适配器直连测试（不经过控制平面）：注册表 + 调试 mock 契约 + 生产拦截。"""

    def test_registered(self):
        codes = registered_codes()
        for code in ('douyin', 'wechat_channels', 'xiaohongshu'):
            self.assertIn(code, codes)

    def test_push_product_mock(self):
        for ch in CHANNELS:
            with self.subTest(channel=ch['key']):
                adapter = get_adapter(ch['key'])
                result = adapter.invoke(None, 'push_product', {
                    'product_id': 123, 'title': '适配器商品',
                    'skus': [{'code': 'A1', 'price': '10.00'}],
                }, config={})
                self.assertEqual(result['external_id'], f"{ch['mock_prefix']}123")
                self.assertEqual(result['external_status'], 'approved')
                self.assertTrue(result['debug'])

    def test_push_product_validation(self):
        for ch in CHANNELS:
            with self.subTest(channel=ch['key']):
                adapter = get_adapter(ch['key'])
                with self.assertRaisesMessage(ServicePluginError, '同步参数不完整'):
                    adapter.invoke(None, 'push_product', {'product_id': 1, 'title': ''})
                with self.assertRaisesMessage(ServicePluginError, '无有效 SKU'):
                    adapter.invoke(None, 'push_product', {
                        'product_id': 1, 'title': 'T', 'skus': [],
                    })

    def test_set_status_mock(self):
        for ch in CHANNELS:
            with self.subTest(channel=ch['key']):
                adapter = get_adapter(ch['key'])
                result = adapter.invoke(None, 'set_status', {
                    'external_id': 'ext-1', 'status': 'on_sale',
                })
                self.assertTrue(result['success'])
                self.assertEqual(result['external_status'], 'on_sale')
                with self.assertRaisesMessage(ServicePluginError, '上下架参数不完整'):
                    adapter.invoke(None, 'set_status', {'external_id': '', 'status': 'on_sale'})
                with self.assertRaisesMessage(ServicePluginError, '上下架参数不完整'):
                    adapter.invoke(None, 'set_status', {'external_id': 'ext-1', 'status': 'unknown'})

    def test_unknown_action(self):
        for ch in CHANNELS:
            with self.subTest(channel=ch['key']):
                with self.assertRaisesMessage(ServicePluginError, '不支持操作'):
                    get_adapter(ch['key']).invoke(None, 'no_such_action', {})

    def test_production_blocked(self):
        for ch in CHANNELS:
            with self.subTest(channel=ch['key']):
                module = f'service_plugins.adapters.{ch["key"]}'
                with patch(f'{module}.debug_fallback_enabled', return_value=False):
                    with self.assertRaises(ServicePluginError) as ctx:
                        get_adapter(ch['key']).invoke(None, 'push_product', {
                            'product_id': 1, 'title': 'T',
                            'skus': [{'code': 'A', 'price': '1.00'}],
                        })
                self.assertIn('生产', str(ctx.exception))


class ChannelApiTest(TestCase):
    """视频号/小红书 API 契约（权限门控、错误码、筛选、序列化字段、全链流程）。"""

    def setUp(self):
        invalidate_permissions()
        self.admin = User.objects.create_superuser(
            username='p47_admin', password='secret123', email='p47@example.com',
        )
        self.plain = User.objects.create_user(username='p47_plain', password='secret123')
        self.client = APIClient()
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {Token.objects.create(user=self.admin).key}')
        self.plain_client = APIClient()
        self.plain_client.credentials(
            HTTP_AUTHORIZATION=f'Token {Token.objects.create(user=self.plain).key}',
        )

    def _base(self, ch):
        return f"/api/media/{ch['prefix']}/listings/"

    def test_requires_authentication(self):
        for ch in CHANNELS:
            with self.subTest(channel=ch['key']):
                self.assertEqual(APIClient().get(self._base(ch)).status_code, 401)

    def test_forbidden_without_permission(self):
        for ch in CHANNELS:
            with self.subTest(channel=ch['key']):
                base = self._base(ch)
                self.assertEqual(self.plain_client.get(base).status_code, 403)
                self.assertEqual(self.plain_client.post(f'{base}1/sync/').status_code, 403)
                self.assertEqual(self.plain_client.post(f'{base}1/on-sale/').status_code, 403)
                self.assertEqual(self.plain_client.post(f'{base}1/off-sale/').status_code, 403)

    def test_list_empty_for_superuser(self):
        for ch in CHANNELS:
            with self.subTest(channel=ch['key']):
                resp = self.client.get(self._base(ch))
                self.assertEqual(resp.status_code, 200)
                self.assertEqual(resp.data['count'], 0)

    def test_list_filters_and_serializer_fields(self):
        for ch in CHANNELS:
            with self.subTest(channel=ch['key']):
                synced = _product(title=f"P4-7 {ch['label']}已同步商品", status='published')
                pending = _product(title=f"P4-7 {ch['label']}待同步商品", status='published')
                s1 = ch['ensure'](synced)
                s1.status = 'on_sale'
                s1.external_id = f"{ch['mock_prefix']}1"
                s1.external_status = 'approved'
                s1.save()
                ch['ensure'](pending)
                base = self._base(ch)

                resp = self.client.get(f'{base}?status=on_sale')
                self.assertEqual(resp.data['count'], 1)
                row = resp.data['results'][0]
                self.assertEqual(row['product_title'], f"P4-7 {ch['label']}已同步商品")
                self.assertEqual(row['external_id'], f"{ch['mock_prefix']}1")
                self.assertEqual(row['status'], 'on_sale')
                self.assertEqual(row['price_min'], '29.90')
                expected_keys = {
                    'id', 'product_id', 'product_title', 'price_min', 'image_url',
                    'status', 'external_id', 'external_status',
                    'last_synced_at', 'sync_message', 'created_at', 'updated_at',
                }
                self.assertTrue(expected_keys.issubset(set(row)))
                for key in ('count', 'page', 'page_size', 'results'):
                    self.assertIn(key, resp.data)

                resp = self.client.get(f'{base}?synced=1')
                self.assertEqual(resp.data['count'], 1)
                resp = self.client.get(f'{base}?synced=0')
                self.assertEqual(resp.data['count'], 1)
                resp = self.client.get(f'{base}?search=待同步')
                self.assertEqual(resp.data['count'], 1)

    def test_missing_product_404(self):
        for ch in CHANNELS:
            with self.subTest(channel=ch['key']):
                base = self._base(ch)
                self.assertEqual(self.client.post(f'{base}999999/sync/').status_code, 404)
                self.assertEqual(self.client.post(f'{base}999999/on-sale/').status_code, 404)
                self.assertEqual(self.client.post(f'{base}999999/off-sale/').status_code, 404)

    def test_sync_draft_product_400(self):
        for ch in CHANNELS:
            with self.subTest(channel=ch['key']):
                p = _product(status='draft', title=f"P4-7 {ch['label']}草稿接口商品")
                resp = self.client.post(f"{self._base(ch)}{p.pk}/sync/")
                self.assertEqual(resp.status_code, 400)
                self.assertIn('商品未发布', resp.data['error'])

    def test_sync_plugin_error_400(self):
        for ch in CHANNELS:
            with self.subTest(channel=ch['key']):
                p = _product(status='published', title=f"P4-7 {ch['label']}插件失败商品")
                with patch('listings.channels.invoke_plugin',
                           side_effect=ServicePluginError(f"租户未开通插件：{ch['key']}")):
                    resp = self.client.post(f"{self._base(ch)}{p.pk}/sync/")
                self.assertEqual(resp.status_code, 400)
                self.assertIn('未开通插件', resp.data['error'])

    def test_sync_and_shelf_flow_with_mocked_plugin(self):
        for ch in CHANNELS:
            with self.subTest(channel=ch['key']):
                p = _product(status='published', title=f"P4-7 {ch['label']}全链商品")
                base = self._base(ch)
                with patch('listings.channels.invoke_plugin', return_value={
                    'external_id': f"{ch['mock_prefix']}{p.pk}",
                    'external_status': 'approved', 'message': '模拟同步成功', 'debug': True,
                }):
                    resp = self.client.post(f'{base}{p.pk}/sync/')
                self.assertEqual(resp.status_code, 200)
                self.assertEqual(resp.data['message'], f"商品已同步到{ch['label']}")
                self.assertEqual(resp.data['listing']['external_id'], f"{ch['mock_prefix']}{p.pk}")

                with patch('listings.channels.invoke_plugin',
                           side_effect=ServicePluginError(f"租户未开通插件：{ch['key']}")):
                    resp = self.client.post(f'{base}{p.pk}/on-sale/')
                self.assertEqual(resp.status_code, 400)

                with patch('listings.channels.invoke_plugin', return_value={
                    'success': True, 'external_status': 'on_sale', 'debug': True,
                }):
                    resp = self.client.post(f'{base}{p.pk}/on-sale/')
                self.assertEqual(resp.status_code, 200)
                self.assertEqual(resp.data['status'], 'on_sale')
                self.assertEqual(resp.data['message'], f"商品已在{ch['label']}上架")

                with patch('listings.channels.invoke_plugin', return_value={
                    'success': True, 'external_status': 'off_sale', 'debug': True,
                }):
                    resp = self.client.post(f'{base}{p.pk}/off-sale/')
                self.assertEqual(resp.status_code, 200)
                self.assertEqual(resp.data['status'], 'off_sale')
                self.assertEqual(resp.data['message'], f"商品已在{ch['label']}下架")