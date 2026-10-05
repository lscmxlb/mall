"""抖音渠道网关（P4-6/D15）：自媒体渠道类插件复用 service_plugins 协议。

- 同步（push_product）与上架/下架（set_status）一律经 invoke_plugin(tenant, 'douyin', ...)；
- 先决条件：同步要求商品已发布；上架/下架要求已同步（存在 external_id）；
- DEBUG/TESTING 下适配器走确定性 mock；生产接入需抖音开放平台资质（一期未开通）。
"""
from django.utils import timezone

from service_plugins.models import TenantPlugin
from service_plugins.protocol import ServicePluginError
from service_plugins.services import invoke_plugin, tenant_plugin_status

from .services import ensure_douyin_listing

PLUGIN_CODE = 'douyin'


class DouyinError(Exception):
    """抖音渠道业务错误（视图层统一转 400）。"""


def plugin_enabled(tenant):
    """租户是否已启用抖音插件（无租户上下文视为未启用）。"""
    return tenant_plugin_status(tenant, PLUGIN_CODE) == TenantPlugin.Status.ENABLED


def build_push_payload(product, listing):
    """构造推送抖音的商品载荷（SPU + 有效 SKU 价格）。"""
    skus = [
        {
            'code': sku.code,
            'price': str(sku.price),
            'original_price': str(sku.original_price) if sku.original_price is not None else '',
        }
        for sku in product.skus.filter(is_active=True).order_by('id')
    ]
    return {
        'product_id': product.pk,
        'title': product.title,
        'description': product.summary or '',
        'image_url': product.featured_image.url if product.featured_image else '',
        'categories': list(product.categories.values_list('name', flat=True)),
        'skus': skus,
        'local_listing_id': listing.pk,
    }


def sync_douyin_listing(product, tenant):
    """同步商品到抖音（push_product）：回填 external_id/状态快照；返回 listing。

    校验/上游失败抛 DouyinError（views 转 400），失败原因留在 sync_message 便于排障。
    """
    if product.status != 'published':
        raise DouyinError('商品未发布，不能同步到抖音')
    listing = ensure_douyin_listing(product)
    try:
        result = invoke_plugin(tenant, PLUGIN_CODE, 'push_product', build_push_payload(product, listing))
    except ServicePluginError as exc:
        listing.sync_message = str(exc)
        listing.save(update_fields=['sync_message', 'updated_at'])
        raise DouyinError(str(exc)) from exc
    listing.external_id = result.get('external_id') or listing.external_id
    listing.external_status = result.get('external_status') or ''
    listing.last_synced_at = timezone.now()
    listing.sync_message = result.get('message') or '同步成功'
    listing.save(update_fields=[
        'external_id', 'external_status', 'last_synced_at', 'sync_message', 'updated_at',
    ])
    return listing


def set_douyin_shelf(product, tenant, status):
    """抖音上架/下架（set_status）：幂等（同状态直返）；未同步拒绝。返回 listing。"""
    if status not in ('on_sale', 'off_sale'):
        raise DouyinError(f'无效的抖音状态：{status}')
    listing = ensure_douyin_listing(product)
    if not listing.external_id:
        raise DouyinError('请先将商品同步到抖音')
    if listing.status == status:
        return listing
    try:
        result = invoke_plugin(tenant, PLUGIN_CODE, 'set_status', {
            'external_id': listing.external_id,
            'status': status,
        })
    except ServicePluginError as exc:
        raise DouyinError(str(exc)) from exc
    if not result.get('success', False):
        raise DouyinError(result.get('message') or '抖音平台操作失败')
    listing.status = status
    listing.external_status = result.get('external_status') or listing.external_status
    listing.last_synced_at = timezone.now()
    listing.sync_message = '上架成功' if status == 'on_sale' else '下架成功'
    listing.save(update_fields=[
        'status', 'external_status', 'last_synced_at', 'sync_message', 'updated_at',
    ])
    return listing
