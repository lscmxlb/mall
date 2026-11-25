"""自媒体渠道 API（P4-6/P4-7/D15）：抖音/视频号/小红书商品列表 / 同步 / 上下架。

权限：media:<channel>:view|sync|shelf 三段式键（D14，tenant_admin 菜单种子授予）；
插件未启用/商品未发布等业务失败统一 400（各渠道 Error 子类均为 ChannelError）。
"""
from rest_framework import status
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.decorators import api_view, authentication_classes
from rest_framework.response import Response

from products.models import Product
from roles.permissions import require_permission

from .douyin import DouyinError, set_douyin_shelf, sync_douyin_listing
from .models import DouyinListing, WechatChannelsListing, XiaohongshuListing
from .serializers import (
    DouyinListingSerializer,
    WechatChannelsListingSerializer,
    XiaohongshuListingSerializer,
)
from .wechat_channels import (
    WechatChannelsError,
    set_wechat_channels_shelf,
    sync_wechat_channels_listing,
)
from .xiaohongshu import XiaohongshuError, set_xiaohongshu_shelf, sync_xiaohongshu_listing


def _pagination(request, default_page_size=20):
    page = max(int(request.GET.get('page', 1)), 1)
    page_size = max(int(request.GET.get('page_size', default_page_size)), 1)
    return page, page_size


def _page_response(request, qs, serializer_cls, default_page_size=20):
    page, page_size = _pagination(request, default_page_size)
    start = (page - 1) * page_size
    return Response({
        'count': qs.count(),
        'page': page,
        'page_size': page_size,
        'results': serializer_cls(qs[start:start + page_size], many=True).data,
    })


def _get_product(product_id):
    return (
        Product.objects.select_related('featured_image')
        .prefetch_related('skus', 'categories')
        .filter(pk=product_id)
        .first()
    )


def _channel_list(request, model, serializer_cls):
    """渠道商品列表（status/synced/search 筛选，三渠道同口径）。"""
    qs = model.objects.select_related('product', 'product__featured_image')
    status_filter = request.GET.get('status')
    if status_filter:
        qs = qs.filter(status=status_filter)
    synced = request.GET.get('synced')
    if synced == '1':
        qs = qs.exclude(external_id='')
    elif synced == '0':
        qs = qs.filter(external_id='')
    search = request.GET.get('search')
    if search:
        qs = qs.filter(product__title__icontains=search)
    return _page_response(request, qs.order_by('-created_at'), serializer_cls)


def _channel_sync(request, product_id, sync_fn, label, serializer_cls):
    product = _get_product(product_id)
    if product is None:
        return Response({'error': '商品不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        listing = sync_fn(product, getattr(request, 'tenant', None))
    except (DouyinError, WechatChannelsError, XiaohongshuError) as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response({
        'message': f'商品已同步到{label}',
        'listing': serializer_cls(listing).data,
    })


def _channel_shelf(request, product_id, shelf_fn, label, target):
    product = _get_product(product_id)
    if product is None:
        return Response({'error': '商品不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        listing = shelf_fn(product, getattr(request, 'tenant', None), target)
    except (DouyinError, WechatChannelsError, XiaohongshuError) as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response({
        'message': f'商品已在{label}上架' if target == 'on_sale' else f'商品已在{label}下架',
        'status': listing.status,
    })


# ---- 抖音（P4-6） ----

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('media:douyin:view')
def douyin_listing_list(request):
    """抖音商品列表（status/synced/search 筛选）。"""
    return _channel_list(request, DouyinListing, DouyinListingSerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('media:douyin:sync')
def douyin_sync(request, product_id):
    """同步商品到抖音：创建/更新 listing 并回填抖音侧标识。"""
    return _channel_sync(request, product_id, sync_douyin_listing, '抖音', DouyinListingSerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('media:douyin:shelf')
def douyin_on_sale(request, product_id):
    return _channel_shelf(request, product_id, set_douyin_shelf, '抖音', 'on_sale')


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('media:douyin:shelf')
def douyin_off_sale(request, product_id):
    return _channel_shelf(request, product_id, set_douyin_shelf, '抖音', 'off_sale')


# ---- 视频号（P4-7） ----

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('media:wechat_channels:view')
def wechat_channels_listing_list(request):
    """视频号商品列表（status/synced/search 筛选）。"""
    return _channel_list(request, WechatChannelsListing, WechatChannelsListingSerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('media:wechat_channels:sync')
def wechat_channels_sync(request, product_id):
    """同步商品到视频号。"""
    return _channel_sync(
        request, product_id, sync_wechat_channels_listing, '视频号',
        WechatChannelsListingSerializer,
    )


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('media:wechat_channels:shelf')
def wechat_channels_on_sale(request, product_id):
    return _channel_shelf(request, product_id, set_wechat_channels_shelf, '视频号', 'on_sale')


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('media:wechat_channels:shelf')
def wechat_channels_off_sale(request, product_id):
    return _channel_shelf(request, product_id, set_wechat_channels_shelf, '视频号', 'off_sale')


# ---- 小红书（P4-7） ----

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('media:xiaohongshu:view')
def xiaohongshu_listing_list(request):
    """小红书商品列表（status/synced/search 筛选）。"""
    return _channel_list(request, XiaohongshuListing, XiaohongshuListingSerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('media:xiaohongshu:sync')
def xiaohongshu_sync(request, product_id):
    """同步商品到小红书。"""
    return _channel_sync(
        request, product_id, sync_xiaohongshu_listing, '小红书', XiaohongshuListingSerializer,
    )


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('media:xiaohongshu:shelf')
def xiaohongshu_on_sale(request, product_id):
    return _channel_shelf(request, product_id, set_xiaohongshu_shelf, '小红书', 'on_sale')


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('media:xiaohongshu:shelf')
def xiaohongshu_off_sale(request, product_id):
    return _channel_shelf(request, product_id, set_xiaohongshu_shelf, '小红书', 'off_sale')
