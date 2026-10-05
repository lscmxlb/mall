from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.authentication import TokenAuthentication, SessionAuthentication
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from django.db.models import Sum, F
from .models import CartItem
from products.models import Product, Sku


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def cart_list(request):
    """购物车列表"""
    user = request.user
    items = CartItem.objects.filter(user=user).select_related('product', 'sku').prefetch_related('sku__specs')

    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 50))
    start = (page - 1) * page_size
    end = start + page_size

    total = items.count()
    items_page = items[start:end]

    data = []
    for item in items_page:
        spec_names = []
        if item.sku:
            spec_names = [v.name for v in item.sku.specs.all()]
        price = item.sku.price if item.sku else None
        data.append({
            'id': item.id,
            'product_id': item.product.id,
            'product_name': item.product.title,
            'product_image': (item.product.featured_image.url or None) if item.product.featured_image else None,
            'sku_id': item.sku.id if item.sku else None,
            'sku_code': item.sku.code if item.sku else None,
            'sku_specs': spec_names,
            'price': str(price) if price is not None else None,
            'sku_price': str(price) if price is not None else None,
            'quantity': item.quantity,
            'subtotal': str(price * item.quantity) if price is not None else None,
        })

    return Response({
        'count': total,
        'page': page,
        'page_size': page_size,
        'results': data,
    })


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def cart_add(request):
    """加入购物车"""
    user = request.user
    product_id = request.data.get('product_id')
    sku_id = request.data.get('sku_id')
    quantity = int(request.data.get('quantity', 1))

    if not product_id:
        return Response({'error': '请指定商品'}, status=400)

    try:
        product = Product.objects.get(id=product_id)
    except Product.DoesNotExist:
        return Response({'error': '商品不存在'}, status=404)

    sku = None
    if sku_id:
        try:
            sku = Sku.objects.get(id=sku_id, product=product)
        except Sku.DoesNotExist:
            return Response({'error': 'SKU规格不存在'}, status=404)
    elif not product.has_specs:
        # 无规格商品回退默认 SKU
        sku = product.skus.filter(is_active=True).order_by('id').first()
    if not sku:
        return Response({'error': '请选择商品规格'}, status=400)

    # 如果已存在，增加数量
    try:
        item, created = CartItem.objects.get_or_create(
            user=user, product=product, sku=sku,
            defaults={'quantity': quantity}
        )
        if not created:
            item.quantity += quantity
            item.save(update_fields=['quantity', 'updated_at'])
    except Exception as e:
        return Response({'error': f'加入购物车失败: {str(e)}'}, status=500)

    return Response({'message': '已加入购物车', 'item_id': item.id})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def cart_update(request):
    """更新购物车数量"""
    user = request.user
    item_id = request.data.get('item_id')
    quantity = int(request.data.get('quantity', 1))

    if quantity <= 0:
        return Response({'error': '数量必须大于0'}, status=400)

    try:
        item = CartItem.objects.get(id=item_id, user=user)
    except CartItem.DoesNotExist:
        return Response({'error': '购物车项不存在'}, status=404)

    item.quantity = quantity
    item.save(update_fields=['quantity', 'updated_at'])

    return Response({'message': '已更新', 'quantity': item.quantity})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def cart_remove(request):
    """移除购物车项"""
    user = request.user
    item_id = request.data.get('item_id')

    try:
        item = CartItem.objects.get(id=item_id, user=user)
        item.delete()
        return Response({'message': '已移除'})
    except CartItem.DoesNotExist:
        return Response({'error': '购物车项不存在'}, status=404)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def cart_remove_batch(request):
    """批量移除购物车项"""
    user = request.user
    item_ids = request.data.get('item_ids', [])

    if not item_ids:
        return Response({'error': '请指定要移除的商品'}, status=400)

    count, _ = CartItem.objects.filter(id__in=item_ids, user=user).delete()
    return Response({'message': f'已移除{count}件商品'})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def cart_clear(request):
    """清空购物车"""
    user = request.user
    CartItem.objects.filter(user=user).delete()
    return Response({'message': '购物车已清空'})


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def cart_count(request):
    """购物车数量"""
    user = request.user
    count = CartItem.objects.filter(user=user).aggregate(total=Sum('quantity'))['total'] or 0
    return Response({'count': count})
