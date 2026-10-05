"""自媒体渠道 API（P4-6/D15）：抖音商品列表 / 同步 / 上架下架。

权限：media:douyin:view|sync|shelf 三段式键（D14，tenant_admin 菜单种子授予）；
插件未启用/商品未发布等业务失败统一 400（DouyinError）。
"""
from rest_framework import status
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.decorators import api_view, authentication_classes
from rest_framework.response import Response

from products.models import Product
from roles.permissions import require_permission

from .douyin import DouyinError, set_douyin_shelf, sync_douyin_listing
from .models import DouyinListing
from .serializers import DouyinListingSerializer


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


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('media:douyin:view')
def douyin_listing_list(request):
    """抖音商品列表（status/synced/search 筛选）。"""
    qs = DouyinListing.objects.select_related('product', 'product__featured_image')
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
    return _page_response(request, qs.order_by('-created_at'), DouyinListingSerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('media:douyin:sync')
def douyin_sync(request, product_id):
    """同步商品到抖音：创建/更新 listing 并回填抖音侧标识。"""
    product = _get_product(product_id)
    if product is None:
        return Response({'error': '商品不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        listing = sync_douyin_listing(product, getattr(request, 'tenant', None))
    except DouyinError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response({
        'message': '商品已同步到抖音',
        'listing': DouyinListingSerializer(listing).data,
    })


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('media:douyin:shelf')
def douyin_on_sale(request, product_id):
    return _shelf(request, product_id, 'on_sale')


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('media:douyin:shelf')
def douyin_off_sale(request, product_id):
    return _shelf(request, product_id, 'off_sale')


def _shelf(request, product_id, target):
    product = _get_product(product_id)
    if product is None:
        return Response({'error': '商品不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        listing = set_douyin_shelf(product, getattr(request, 'tenant', None), target)
    except DouyinError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response({
        'message': '商品已在抖音上架' if target == 'on_sale' else '商品已在抖音下架',
        'status': listing.status,
    })
