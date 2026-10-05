"""入驻商工作台 API（P4-5/D8）：我的商品/订单/结算单。

权限：merchant:* 三段式键（merchant_owner 角色种子授予）；
数据隔离：行级 —— 全部查询约束在 user.owned_merchants 之内（D14 数据范围 self 的落地）。
"""
from rest_framework import status
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.decorators import api_view, authentication_classes
from rest_framework.response import Response

from listings.services import set_shelf_status
from orders.models import Order
from orders.serializers import OrderListSerializer
from orders.services import ship_order, transition_order
from products.models import Product
from products.serializers import ProductSerializer
from roles.permissions import require_permission
from settlement.models import Settlement
from settlement.serializers import SettlementDetailSerializer, SettlementListSerializer

from .models import Merchant


def _owned_merchant_ids(user):
    """当前用户主理的入驻商 id 集合（行级隔离基线）。"""
    return set(user.owned_merchants.values_list('id', flat=True))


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


def _ensure_merchant_active(merchant):
    """停用/待审核入驻商只读不可写；返回错误响应或 None。"""
    if merchant.status != 'approved':
        return Response(
            {'error': f'入驻商当前为{merchant.get_status_display()}，不可操作'},
            status=status.HTTP_403_FORBIDDEN,
        )
    return None


# ========== 我的商品 ==========

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('merchant:product:view')
def my_product_list(request):
    """我的商品：归属本入驻商的商城 listing 对应商品（status/listing_status/search 筛选）。"""
    qs = (
        Product.objects.select_related('featured_image', 'mall_listing')
        .prefetch_related('skus')
        .filter(mall_listing__merchant_id__in=_owned_merchant_ids(request.user))
    )
    status_filter = request.GET.get('status')
    if status_filter:
        qs = qs.filter(status=status_filter)
    listing_status = request.GET.get('listing_status')
    if listing_status:
        qs = qs.filter(mall_listing__status=listing_status)
    search = request.GET.get('search') or request.GET.get('title')
    if search:
        qs = qs.filter(title__icontains=search)
    return _page_response(request, qs.order_by('-created_at'), ProductSerializer)


@api_view(['PUT', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('merchant:product:shelf')
def my_product_shelf(request, pk):
    """上架/下架（body: {status: on_sale|off_sale}）；仅限归属本入驻商的商品。"""
    product = (
        Product.objects.select_related('mall_listing__merchant')
        .filter(pk=pk, mall_listing__merchant_id__in=_owned_merchant_ids(request.user))
        .first()
    )
    if product is None:
        return Response({'error': '商品不存在或不属于当前入驻商'}, status=status.HTTP_404_NOT_FOUND)
    blocked = _ensure_merchant_active(product.mall_listing.merchant)
    if blocked is not None:
        return blocked
    target = request.data.get('status')
    if target not in ('on_sale', 'off_sale'):
        return Response({'error': 'status 须为 on_sale 或 off_sale'}, status=status.HTTP_400_BAD_REQUEST)
    try:
        listing = set_shelf_status(product, target)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response({
        'message': '商品已上架' if target == 'on_sale' else '商品已下架',
        'id': product.pk,
        'listing_status': listing.status,
    })


# ========== 我的订单（履约单元） ==========

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('merchant:order:view')
def my_order_list(request):
    """我的订单：履约单元（挂本入驻商的单商家单/拆单子单）。"""
    qs = (
        Order.objects.select_related('merchant', 'channel')
        .prefetch_related('items')
        .filter(merchant_id__in=_owned_merchant_ids(request.user))
    )
    status_filter = request.GET.get('status')
    if status_filter:
        qs = qs.filter(status=status_filter)
    search = request.GET.get('search')
    if search:
        qs = qs.filter(order_number__icontains=search)
    return _page_response(request, qs.order_by('-created_at'), OrderListSerializer)


def _owned_order(request, pk):
    return (
        Order.objects.select_related('merchant')
        .filter(pk=pk, merchant_id__in=_owned_merchant_ids(request.user))
        .first()
    )


@api_view(['PUT', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('merchant:order:confirm')
def my_order_confirm(request, pk):
    """确认订单：pending → confirmed。"""
    order = _owned_order(request, pk)
    if order is None:
        return Response({'error': '订单不存在或不属于当前入驻商'}, status=status.HTTP_404_NOT_FOUND)
    blocked = _ensure_merchant_active(order.merchant)
    if blocked is not None:
        return blocked
    try:
        transition_order(order, 'confirmed', operator=request.user, reason='入驻商确认')
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response({'message': '订单已确认', 'status': 'confirmed'})


@api_view(['PUT', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('merchant:order:ship')
def my_order_ship(request, pk):
    """发货：confirmed → shipped。"""
    order = _owned_order(request, pk)
    if order is None:
        return Response({'error': '订单不存在或不属于当前入驻商'}, status=status.HTTP_404_NOT_FOUND)
    blocked = _ensure_merchant_active(order.merchant)
    if blocked is not None:
        return blocked
    try:
        ship_order(order, operator=request.user, remark=request.data.get('remark', '入驻商发货'))
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response({'message': '订单已发货', 'status': 'shipped'})


# ========== 我的结算单 ==========

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('merchant:settlement:view')
def my_settlement_list(request):
    """我的结算单：仅本入驻商的结算单（status 筛选）。"""
    qs = (
        Settlement.objects.select_related('merchant')
        .filter(merchant_id__in=_owned_merchant_ids(request.user))
    )
    status_filter = request.GET.get('status')
    if status_filter:
        qs = qs.filter(status=status_filter)
    return _page_response(request, qs.order_by('-period_start', '-id'), SettlementListSerializer)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('merchant:settlement:view')
def my_settlement_detail(request, pk):
    settlement = (
        Settlement.objects.select_related('merchant')
        .prefetch_related('entries')
        .filter(pk=pk, merchant_id__in=_owned_merchant_ids(request.user))
        .first()
    )
    if settlement is None:
        return Response({'error': '结算单不存在'}, status=status.HTTP_404_NOT_FOUND)
    return Response(SettlementDetailSerializer(settlement).data)
