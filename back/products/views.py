from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from django.contrib.auth.models import User
from django.db.models import Q
from content.models import MediaFile
from listings.services import ensure_mall_listing, set_shelf_status
from .models import Product, ProductImage
from .serializers import ProductSerializer, ProductListSerializer, ProductCreateSerializer, ProductImageSerializer
from users.models import user_customer_group_id


def _filter_visible_group(qs, user):
    group_id = user_customer_group_id(user)
    if group_id:
        return qs.filter(visible_group_id=group_id)
    return qs.filter(visible_group__isnull=True)


@api_view(['GET'])
@permission_classes([AllowAny])
def product_list(request):
    """
    获取产品列表（支持分页、搜索、筛选）
    """
    qs = Product.objects.select_related(
        'featured_image', 'created_by', 'mall_listing', 'water_config',
    ).prefetch_related('categories', 'tags', 'skus', 'skus__specs')

    # 状态可见性：staff 可按 status 筛选（不传则全部）；公开端仅已发布且在商城在售（D11）
    is_staff = request.user.is_authenticated and request.user.is_staff
    status_param = request.GET.get('status')
    if is_staff:
        if status_param:
            qs = qs.filter(status=status_param)
    else:
        qs = qs.filter(status='published', mall_listing__status='on_sale')
        qs = _filter_visible_group(qs, request.user)

    # 搜索
    title = request.GET.get('title') or request.GET.get('q')
    if title:
        qs = qs.filter(Q(title__icontains=title) | Q(summary__icontains=title))

    # 分类筛选
    category_id = request.GET.get('category_id')
    if category_id:
        qs = qs.filter(categories__id=category_id)

    # 水业务类型筛选（0 普通 / 1 水票 / 2 促销套餐 / 3 配送费）
    water_type = request.GET.get('water_type')
    if water_type not in (None, ''):
        qs = qs.filter(water_config__water_type=water_type, water_config__status=True)

    # 入驻商归属筛选（D8：归属单一来源=listing.merchant；merchant_id=self 查自营）
    merchant_id = request.GET.get('merchant_id')
    if merchant_id:
        if merchant_id == 'self':
            qs = qs.filter(Q(mall_listing__isnull=True) | Q(mall_listing__merchant__isnull=True))
        else:
            qs = qs.filter(mall_listing__merchant_id=merchant_id)

    # 价格筛选（SKU 口径，§7.1 价格挂 SKU）
    min_price = request.GET.get('min_price')
    max_price = request.GET.get('max_price')
    if min_price:
        qs = qs.filter(skus__price__gte=min_price, skus__is_active=True)
    if max_price:
        qs = qs.filter(skus__price__lte=max_price, skus__is_active=True)
    if min_price or max_price:
        qs = qs.distinct()

    # 排序（price/-price 按最低 SKU 价；sales/-sales 按有效订单销量）
    ordering = request.GET.get('ordering', '-created_at')
    ordering_key = ordering.lstrip('-')
    descending = ordering.startswith('-')
    if ordering_key == 'price':
        from django.db.models import Min
        qs = qs.annotate(sort_price=Min('skus__price', filter=Q(skus__is_active=True)))
        qs = qs.order_by('-sort_price' if descending else 'sort_price')
    elif ordering_key == 'sales':
        from django.db.models import Sum
        qs = qs.annotate(sales=Sum(
            'orderitem__quantity',
            filter=Q(orderitem__order__status__in=['pending', 'confirmed', 'shipped', 'delivered']),
        ))
        qs = qs.order_by('-sales' if descending else 'sales')
    else:
        qs = qs.order_by(ordering)

    # 分页
    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    total = qs.count()
    start = (page - 1) * page_size
    end = start + page_size

    products = qs[start:end]
    serializer = ProductListSerializer(products, many=True, context={'request': request})
    return Response({
        'count': total,
        'page': page,
        'page_size': page_size,
        'results': serializer.data,
    })

@api_view(['POST'])
def product_create(request):
    """
    创建产品
    """
    serializer = ProductCreateSerializer(data=request.data)
    if serializer.is_valid():
        product = serializer.save()
        product = Product.objects.select_related('water_config', 'mall_listing').get(pk=product.pk)
        response_serializer = ProductSerializer(product, context={'request': request})
        return Response(response_serializer.data, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
@permission_classes([AllowAny])
def product_detail(request, pk):
    """
    获取产品详情（公开端仅可见已发布且在商城在售的商品；staff 全可见）
    """
    try:
        product = Product.objects.select_related('mall_listing', 'water_config').get(pk=pk)
    except Product.DoesNotExist:
        return Response({'error': '产品不存在'}, status=status.HTTP_404_NOT_FOUND)

    is_staff = request.user.is_authenticated and request.user.is_staff
    if not is_staff:
        listing = getattr(product, 'mall_listing', None)
        group_id = user_customer_group_id(request.user)
        visible_group_id = product.visible_group_id
        group_ok = visible_group_id == group_id if group_id else visible_group_id is None
        if product.status != 'published' or listing is None or listing.status != 'on_sale' or not group_ok:
            return Response({'error': '产品不存在'}, status=status.HTTP_404_NOT_FOUND)

    serializer = ProductSerializer(product, context={'request': request})
    return Response(serializer.data)

@api_view(['PUT', 'PATCH'])
def product_update(request, pk):
    """
    更新产品
    """
    try:
        product = Product.objects.get(pk=pk)
    except Product.DoesNotExist:
        return Response({'error': '产品不存在'}, status=status.HTTP_404_NOT_FOUND)
    
    serializer = ProductCreateSerializer(product, data=request.data, partial=True)
    if serializer.is_valid():
        product = serializer.save()
        product = Product.objects.select_related('water_config', 'mall_listing').get(pk=product.pk)
        response_serializer = ProductSerializer(product, context={'request': request})
        return Response(response_serializer.data)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

@api_view(['DELETE'])
def product_delete(request, pk):
    """
    删除产品（被订单/SKU 引用时禁删，返回 400，可改为归档）
    """
    from django.db.models.deletion import ProtectedError
    try:
        product = Product.objects.get(pk=pk)
    except Product.DoesNotExist:
        return Response({'error': '产品不存在'}, status=status.HTTP_404_NOT_FOUND)
    
    try:
        product.delete()
    except ProtectedError:
        return Response(
            {'error': '该商品已被订单或 SKU 引用，不能删除；如需下架请将状态改为「已归档」'},
            status=status.HTTP_400_BAD_REQUEST,
        )
    return Response({'message': '产品已删除'}, status=status.HTTP_204_NO_CONTENT)

@api_view(['POST'])
def product_listing_on_sale(request, pk):
    """
    商城上架（幂等；先决条件：商品已发布）
    """
    try:
        product = Product.objects.get(pk=pk)
    except Product.DoesNotExist:
        return Response({'error': '产品不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        listing = set_shelf_status(product, 'on_sale')
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response({'message': '商品已在商城上架', 'listing_status': listing.status})

@api_view(['POST'])
def product_listing_off_sale(request, pk):
    """
    商城下架（幂等）
    """
    try:
        product = Product.objects.get(pk=pk)
    except Product.DoesNotExist:
        return Response({'error': '产品不存在'}, status=status.HTTP_404_NOT_FOUND)
    listing = set_shelf_status(product, 'off_sale')
    return Response({'message': '商品已从商城下架', 'listing_status': listing.status})

@api_view(['PUT', 'PATCH'])
def product_listing_update(request, pk):
    """
    更新商城 listing（is_featured / sort_order）
    """
    try:
        product = Product.objects.get(pk=pk)
    except Product.DoesNotExist:
        return Response({'error': '产品不存在'}, status=status.HTTP_404_NOT_FOUND)
    listing = ensure_mall_listing(product)
    if 'is_featured' in request.data:
        listing.is_featured = bool(request.data['is_featured'])
    if 'sort_order' in request.data:
        try:
            listing.sort_order = int(request.data['sort_order'])
        except (TypeError, ValueError):
            return Response({'error': '排序值需为整数'}, status=status.HTTP_400_BAD_REQUEST)
    listing.save()
    return Response({
        'is_featured': listing.is_featured,
        'sort_order': listing.sort_order,
        'listing_status': listing.status,
    })

@api_view(['GET'])
@permission_classes([AllowAny])
def product_images(request, product_id):
    """
    获取产品图片
    """
    try:
        product = Product.objects.get(id=product_id)
    except Product.DoesNotExist:
        return Response({'error': '产品不存在'}, status=status.HTTP_404_NOT_FOUND)
    
    images = product.productimage_set.all()
    serializer = ProductImageSerializer(images, many=True)
    return Response(serializer.data)

@api_view(['POST'])
def product_image_create(request, product_id):
    """
    创建产品图片（关联已上传素材：media_id）
    """
    try:
        product = Product.objects.get(id=product_id)
    except Product.DoesNotExist:
        return Response({'error': '产品不存在'}, status=status.HTTP_404_NOT_FOUND)

    media_id = request.data.get('media_id')
    if not media_id:
        return Response({'error': '请先上传图片获取素材 ID（media_id）'}, status=status.HTTP_400_BAD_REQUEST)
    try:
        media = MediaFile.objects.get(id=media_id)
    except MediaFile.DoesNotExist:
        return Response({'error': '素材不存在（media_id 无效）'}, status=status.HTTP_400_BAD_REQUEST)

    is_primary = bool(request.data.get('is_primary', False))
    try:
        sort_order = int(request.data.get('sort_order', 0))
    except (TypeError, ValueError):
        return Response({'error': '排序值需为整数'}, status=status.HTTP_400_BAD_REQUEST)

    image = ProductImage.objects.create(
        product=product, image=media, is_primary=is_primary, sort_order=sort_order,
    )
    if is_primary:
        _apply_primary(product, image)
    serializer = ProductImageSerializer(image)
    return Response(serializer.data, status=status.HTTP_201_CREATED)


@api_view(['PUT'])
def product_image_update(request, product_id, image_id):
    """
    更新产品图片（is_primary / sort_order）
    """
    try:
        product = Product.objects.get(id=product_id)
    except Product.DoesNotExist:
        return Response({'error': '产品不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        image = ProductImage.objects.get(id=image_id, product=product)
    except ProductImage.DoesNotExist:
        return Response({'error': '产品图片不存在'}, status=status.HTTP_404_NOT_FOUND)

    if 'is_primary' in request.data:
        image.is_primary = bool(request.data['is_primary'])
    if 'sort_order' in request.data:
        try:
            image.sort_order = int(request.data['sort_order'])
        except (TypeError, ValueError):
            return Response({'error': '排序值需为整数'}, status=status.HTTP_400_BAD_REQUEST)
    image.save()
    if image.is_primary:
        _apply_primary(product, image)
    return Response(ProductImageSerializer(image).data)


@api_view(['DELETE'])
def product_image_delete(request, product_id, image_id):
    """
    删除产品图片关联（素材本身保留，可复用）
    """
    try:
        product = Product.objects.get(id=product_id)
    except Product.DoesNotExist:
        return Response({'error': '产品不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        image = ProductImage.objects.get(id=image_id, product=product)
    except ProductImage.DoesNotExist:
        return Response({'error': '产品图片不存在'}, status=status.HTTP_404_NOT_FOUND)

    if product.featured_image_id == image.image_id:
        Product.objects.filter(pk=product.pk).update(featured_image=None)
    image.delete()
    return Response({'message': '产品图片已删除'})


def _apply_primary(product, image):
    """将 image 置为该产品主图：唯一 is_primary + 同步 featured_image。"""
    ProductImage.objects.filter(product=product).exclude(pk=image.pk).update(is_primary=False)
    if not image.is_primary:
        image.is_primary = True
        image.save(update_fields=['is_primary'])
    Product.objects.filter(pk=product.pk).update(featured_image=image.image)


@api_view(['GET'])
@permission_classes([AllowAny])
def product_categories(request):
    """
    商品分类列表（树形结构），用于侧边栏筛选和分类页
    """
    from content.models import Category
    qs = Category.objects.all()
    # Build tree: top-level categories with children
    top_level = qs.filter(parent__isnull=True).order_by('name', 'id')
    data = []
    for cat in top_level:
        node = {
            'id': cat.id,
            'name': cat.name,
            'slug': cat.slug,
            'description': cat.description,
            'children': [],
        }
        children = qs.filter(parent=cat).order_by('name', 'id')
        for child in children:
            node['children'].append({
                'id': child.id,
                'name': child.name,
                'slug': child.slug,
                'description': child.description,
            })
        data.append(node)
    return Response({'results': data})