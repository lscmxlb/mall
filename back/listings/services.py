"""商城 listing 服务（D11）：listing 生命周期唯一入口。"""
from django.utils import timezone

from .models import (
    DouyinListing,
    MallListing,
    StoreListing,
    WechatChannelsListing,
    XiaohongshuListing,
)


def ensure_mall_listing(product):
    """返回商品的商城 listing；不存在则按商品状态派生创建（幂等）。"""
    try:
        return product.mall_listing
    except MallListing.DoesNotExist:
        pass
    listing, _ = MallListing.objects.get_or_create(
        product=product,
        defaults={
            'status': 'on_sale' if product.status == 'published' else 'off_sale',
            'on_sale_at': (
                product.published_at or timezone.now()
            ) if product.status == 'published' else None,
        },
    )
    return listing


def set_shelf_status(product, status):
    """上架/下架（幂等）；上架先决条件：商品已发布。返回 listing。

    校验失败抛 ValueError，由视图层转 400。
    """
    if status not in ('on_sale', 'off_sale'):
        raise ValueError(f'无效的商城状态：{status}')
    listing = ensure_mall_listing(product)
    if status == 'on_sale':
        if product.status != 'published':
            raise ValueError('商品未发布，不能上架到商城')
        if listing.status != 'on_sale':
            listing.status = 'on_sale'
            listing.on_sale_at = timezone.now()
            listing.save(update_fields=['status', 'on_sale_at', 'updated_at'])
    else:
        if listing.status != 'off_sale':
            listing.status = 'off_sale'
            listing.off_sale_at = timezone.now()
            listing.save(update_fields=['status', 'off_sale_at', 'updated_at'])
    return listing


def ensure_douyin_listing(product):
    """返回商品的抖音 listing；不存在则创建（幂等，默认已下架、待同步）。"""
    try:
        return product.douyin_listing
    except DouyinListing.DoesNotExist:
        pass
    listing, _ = DouyinListing.objects.get_or_create(product=product)
    return listing


def ensure_wechat_channels_listing(product):
    """返回商品的视频号 listing；不存在则创建（幂等，默认已下架、待同步）。"""
    try:
        return product.wechat_channels_listing
    except WechatChannelsListing.DoesNotExist:
        pass
    listing, _ = WechatChannelsListing.objects.get_or_create(product=product)
    return listing


def ensure_xiaohongshu_listing(product):
    """返回商品的小红书 listing；不存在则创建（幂等，默认已下架、待同步）。"""
    try:
        return product.xiaohongshu_listing
    except XiaohongshuListing.DoesNotExist:
        pass
    listing, _ = XiaohongshuListing.objects.get_or_create(product=product)
    return listing


def ensure_store_listing(store, product):
    """返回门店渠道 listing；不存在则创建（幂等，默认未上架）。"""
    listing, _ = StoreListing.objects.get_or_create(
        store=store, product=product, defaults={'status': 'off_sale'},
    )
    return listing


def set_store_listing_status(store, product, status):
    """门店商品上架/下架（幂等）；上架先决条件：商品已发布。返回 listing。"""
    if status not in ('on_sale', 'off_sale'):
        raise ValueError(f'无效的门店状态：{status}')
    listing = ensure_store_listing(store, product)
    if status == 'on_sale':
        if product.status != 'published':
            raise ValueError('商品未发布，不能上架到门店')
        if listing.status != 'on_sale':
            listing.status = 'on_sale'
            listing.on_sale_at = timezone.now()
            listing.save(update_fields=['status', 'on_sale_at', 'updated_at'])
    else:
        if listing.status != 'off_sale':
            listing.status = 'off_sale'
            listing.off_sale_at = timezone.now()
            listing.save(update_fields=['status', 'off_sale_at', 'updated_at'])
    return listing
