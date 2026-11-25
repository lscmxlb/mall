"""自媒体渠道通用网关（P4-7/D15）：视频号/小红书复用抖音同一套契约。

抖音（P4-6）先落地了「同步 push_product + 上下架 set_status」两个动作与
DouyinListing 一张表；本模块把同一套服务逻辑参数化（plugin_code + 渠道展示名 +
listing 模型/ensure 函数），视频号与小红书只写薄封装，避免三份平行实现漂移。

- 同步先决条件：商品已发布；
- 上下架先决条件：已同步（存在 external_id）；
- 插件未启用/上游失败抛 ChannelError（视图层统一转 400），失败原因留 sync_message。
"""
from django.utils import timezone

from service_plugins.models import TenantPlugin
from service_plugins.protocol import ServicePluginError
from service_plugins.services import invoke_plugin, tenant_plugin_status


class ChannelError(Exception):
    """自媒体渠道业务错误（视图层统一转 400）。"""


def plugin_enabled(tenant, plugin_code):
    """租户是否已启用指定渠道插件（无租户上下文视为未启用）。"""
    return tenant_plugin_status(tenant, plugin_code) == TenantPlugin.Status.ENABLED


def build_push_payload(product, listing):
    """构造推送渠道的商品载荷（SPU + 有效 SKU 价格），三渠道同口径。"""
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


def sync_channel_listing(*, plugin_code, label, product, tenant, ensure_listing):
    """同步商品到渠道（push_product）：回填 external_id/状态快照；返回 listing。"""
    if product.status != 'published':
        raise ChannelError(f'商品未发布，不能同步到{label}')
    listing = ensure_listing(product)
    try:
        result = invoke_plugin(tenant, plugin_code, 'push_product', build_push_payload(product, listing))
    except ServicePluginError as exc:
        listing.sync_message = str(exc)
        listing.save(update_fields=['sync_message', 'updated_at'])
        raise ChannelError(str(exc)) from exc
    listing.external_id = result.get('external_id') or listing.external_id
    listing.external_status = result.get('external_status') or ''
    listing.last_synced_at = timezone.now()
    listing.sync_message = result.get('message') or '同步成功'
    listing.save(update_fields=[
        'external_id', 'external_status', 'last_synced_at', 'sync_message', 'updated_at',
    ])
    return listing


def set_channel_shelf(*, plugin_code, label, product, tenant, status, ensure_listing):
    """渠道上架/下架（set_status）：幂等（同状态直返）；未同步拒绝。返回 listing。"""
    if status not in ('on_sale', 'off_sale'):
        raise ChannelError(f'无效的{label}状态：{status}')
    listing = ensure_listing(product)
    if not listing.external_id:
        raise ChannelError(f'请先将商品同步到{label}')
    if listing.status == status:
        return listing
    try:
        result = invoke_plugin(tenant, plugin_code, 'set_status', {
            'external_id': listing.external_id,
            'status': status,
        })
    except ServicePluginError as exc:
        raise ChannelError(str(exc)) from exc
    if not result.get('success', False):
        raise ChannelError(result.get('message') or f'{label}平台操作失败')
    listing.status = status
    listing.external_status = result.get('external_status') or listing.external_status
    listing.last_synced_at = timezone.now()
    listing.sync_message = '上架成功' if status == 'on_sale' else '下架成功'
    listing.save(update_fields=[
        'status', 'external_status', 'last_synced_at', 'sync_message', 'updated_at',
    ])
    return listing