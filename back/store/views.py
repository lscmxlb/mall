from django.db.models import Q
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.authentication import TokenAuthentication, SessionAuthentication
from rest_framework.permissions import AllowAny, IsAdminUser
from rest_framework.response import Response

from listings.models import StoreListing
from listings.services import set_store_listing_status
from orders.models import StoreOrder
from products.models import Product, Sku
from products.serializers import SkuSerializer
from warehouse.services import available_stock_map

from .models import Store
from .serializers import StoreBriefSerializer, StoreSerializer


# ========== 公共：门店与门店商品 ==========

@api_view(['GET'])
@permission_classes([AllowAny])
def store_list(request):
    """门店列表（公开：营业中门店，可按城市筛选）"""
    qs = Store.objects.filter(status='open')
    city = request.GET.get('city')
    if city:
        qs = qs.filter(city__icontains=city)
    if request.GET.get('pickup') in ('1', 'true'):
        qs = qs.filter(is_pickup_point=True)
    serializer = StoreBriefSerializer(qs.order_by('id'), many=True)
    return Response({'results': serializer.data, 'count': qs.count()})


def _store_product_rows(store, products):
    """门店商品行：商品 + SKU 价格/库存 + 该门店 listing 状态。"""
    listings = {
        listing.product_id: listing
        for listing in StoreListing.objects.filter(store=store, product__in=products)
    }
    skus = list(
        Sku.objects.filter(product__in=products, is_active=True)
        .prefetch_related('specs').order_by('id')
    )
    stock_map = available_stock_map([sku.id for sku in skus])
    skus_by_product = {}
    for sku in skus:
        skus_by_product.setdefault(sku.product_id, []).append(sku)

    rows = []
    for product in products:
        product_skus = skus_by_product.get(product.id, [])
        prices = [sku.price for sku in product_skus]
        listing = listings.get(product.id)
        image = product.featured_image
        rows.append({
            'product_id': product.id,
            'id': product.id,
            'title': product.title,
            'summary': product.summary or '',
            'has_specs': product.has_specs,
            'price_min': str(min(prices)) if prices else '0.00',
            'price_max': str(max(prices)) if prices else '0.00',
            'stock': sum(int(stock_map.get(sku.id, 0)) for sku in product_skus),
            'featured_image': {'url': image.url} if image else None,
            'listing_status': listing.status if listing else 'unlisted',
            'sort_order': listing.sort_order if listing else 0,
            'skus': SkuSerializer(
                product_skus, many=True, context={'sku_stock_map': stock_map},
            ).data,
        })
    return rows


@api_view(['GET'])
@permission_classes([AllowAny])
def store_detail(request, pk):
    """门店详情 + 在售商品（公开，C 端自提选店）。"""
    store = Store.objects.filter(pk=pk).first()
    if store is None or store.status != 'open':
        return Response({'error': '门店不存在或未营业'}, status=404)
    products = (
        Product.objects.filter(
            status='published', store_listings__store=store,
            store_listings__status='on_sale',
        )
        .select_related('featured_image')
        .order_by('store_listings__sort_order', 'id')
    )
    return Response({
        'store': StoreBriefSerializer(store).data,
        'products': _store_product_rows(store, list(products)),
    })


@api_view(['GET'])
@permission_classes([AllowAny])
def store_product_detail(request, pk, product_id):
    """门店单一商品（C 端自提结算：SKU 选择与库存）。"""
    store = Store.objects.filter(pk=pk).first()
    if store is None or store.status != 'open':
        return Response({'error': '门店不存在或未营业'}, status=404)
    listing = StoreListing.objects.filter(
        store=store, product_id=product_id, status='on_sale',
    ).first()
    if listing is None:
        return Response({'error': '商品未在该门店上架'}, status=404)
    product = Product.objects.select_related('featured_image').filter(
        pk=product_id, status='published',
    ).first()
    if product is None:
        return Response({'error': '商品不存在或已下架'}, status=404)
    rows = _store_product_rows(store, [product])
    return Response({'store': StoreBriefSerializer(store).data, 'product': rows[0]})


# ========== 管理端：门店 CRUD ==========

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def store_list_admin(request):
    """门店管理列表"""
    qs = Store.objects.all()
    keyword = request.GET.get('keyword')
    if keyword:
        qs = qs.filter(Q(name__icontains=keyword) | Q(code__icontains=keyword))
    serializer = StoreSerializer(qs.order_by('id'), many=True)
    return Response({'results': serializer.data, 'count': qs.count()})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def store_create(request):
    """创建门店"""
    serializer = StoreSerializer(data=request.data)
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data, status=201)
    return Response(serializer.errors, status=400)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def store_update(request, pk):
    """更新门店"""
    try:
        store = Store.objects.get(id=pk)
    except Store.DoesNotExist:
        return Response({'error': '门店不存在'}, status=404)
    serializer = StoreSerializer(store, data=request.data, partial=True)
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data)
    return Response(serializer.errors, status=400)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def store_delete(request, pk):
    """删除门店"""
    try:
        store = Store.objects.get(id=pk)
    except Store.DoesNotExist:
        return Response({'error': '门店不存在'}, status=404)
    store.delete()
    return Response({'message': '门店已删除'})


# ========== 管理端：门店商品（StoreListing） ==========

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def store_listings_admin(request, pk):
    """门店商品清单：已发布商品 + 该门店上架状态（支持 keyword / listing_status）。"""
    store = Store.objects.filter(pk=pk).first()
    if store is None:
        return Response({'error': '门店不存在'}, status=404)

    products = Product.objects.filter(status='published').select_related('featured_image')
    keyword = request.GET.get('keyword')
    if keyword:
        products = products.filter(
            Q(title__icontains=keyword) | Q(skus__code__icontains=keyword),
        ).distinct()
    listing_status = request.GET.get('listing_status')
    if listing_status == 'on_sale':
        products = products.filter(store_listings__store=store, store_listings__status='on_sale')
    elif listing_status == 'off_sale':
        products = products.filter(
            Q(store_listings__store=store, store_listings__status='off_sale')
            | Q(store_listings__isnull=True),
        ).distinct()

    products = list(products.order_by('-id')[:500])
    return Response({
        'store': StoreBriefSerializer(store).data,
        'results': _store_product_rows(store, products),
        'count': len(products),
    })


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def store_listing_toggle(request, pk):
    """门店商品上架/下架：{product_id, status: on_sale|off_sale}（幂等）。"""
    store = Store.objects.filter(pk=pk).first()
    if store is None:
        return Response({'error': '门店不存在'}, status=404)
    product = Product.objects.filter(pk=request.data.get('product_id')).first()
    if product is None:
        return Response({'error': '商品不存在'}, status=404)
    status = request.data.get('status')
    try:
        listing = set_store_listing_status(store, product, status)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=400)
    return Response({
        'message': '已上架' if listing.status == 'on_sale' else '已下架',
        'product_id': product.id,
        'status': listing.status,
        'status_display': listing.get_status_display(),
    })


# ========== 管理端：门店订单（含自提核销） ==========

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def store_orders_admin(request):
    """门店订单列表：按门店/订单状态/自提状态/关键字筛选（只列主单）。"""
    qs = StoreOrder.objects.select_related('order', 'store').filter(
        order__parent_order__isnull=True,
    )
    store_id = request.GET.get('store')
    if store_id:
        qs = qs.filter(store_id=store_id)
    order_status = request.GET.get('status')
    if order_status:
        qs = qs.filter(order__status=order_status)
    pickup_status = request.GET.get('pickup_status')
    if pickup_status:
        qs = qs.filter(pickup_status=pickup_status)
    keyword = request.GET.get('keyword')
    if keyword:
        qs = qs.filter(
            Q(order__order_number__icontains=keyword)
            | Q(pickup_code__icontains=keyword)
            | Q(contact_phone__icontains=keyword)
            | Q(contact_name__icontains=keyword)
        )

    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    start = (page - 1) * page_size
    total = qs.count()
    rows = [
        {
            'id': ext.order_id,
            'order_number': ext.order.order_number,
            'status': ext.order.status,
            'status_display': ext.order.get_status_display(),
            'total_amount': str(ext.order.total_amount),
            'final_amount': str(ext.order.final_amount),
            'created_at': ext.order.created_at,
            'store_id': ext.store_id,
            'store_name': ext.store.name,
            'pickup_code': ext.pickup_code,
            'pickup_status': ext.pickup_status,
            'pickup_status_display': ext.get_pickup_status_display(),
            'contact_name': ext.contact_name,
            'contact_phone': ext.contact_phone,
            'remark': ext.remark,
            'ready_at': ext.ready_at,
            'picked_up_at': ext.picked_up_at,
        }
        for ext in qs.order_by('-id')[start:start + page_size]
    ]
    return Response({
        'count': total, 'page': page, 'page_size': page_size, 'results': rows,
    })
