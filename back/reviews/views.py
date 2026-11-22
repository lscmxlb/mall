from django.utils import timezone
from django.db.models import Avg, Count
from django.core.cache import cache
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated, AllowAny, IsAdminUser
from rest_framework.response import Response
from rest_framework import status

from .models import Review, ReviewLike
from .serializers import (
    ReviewListSerializer, ReviewDetailSerializer, ReviewCreateSerializer,
    ReviewReplySerializer, ReviewLikeSerializer,
)

CACHE_TIMEOUT = 300


def _invalidate_merchant_stats(merchant):
    """评价变动后失效商户评价统计缓存（统计随查随算）。"""
    if merchant is not None:
        cache.delete(f'merchant_review_stats:{merchant.id}')


def _is_staff(user):
    return bool(user and user.is_authenticated and (user.is_staff or user.is_superuser))


# ========== 评价管理 ==========

@api_view(['GET'])
@permission_classes([AllowAny])
def review_list(request):
    """评价列表（支持商户/用户/商品/评分筛选）。

    公开访问只能看到已发布评价；管理员可传 `status` 查看全部状态。
    """
    qs = Review.objects.select_related('user', 'merchant', 'product', 'order').all()

    merchant_id = request.GET.get('merchant')
    if merchant_id:
        qs = qs.filter(merchant_id=merchant_id)
    user_id = request.GET.get('user')
    if user_id:
        qs = qs.filter(user_id=user_id)
    product_id = request.GET.get('product')
    if product_id:
        qs = qs.filter(product_id=product_id)
    rating = request.GET.get('rating')
    if rating:
        qs = qs.filter(rating=rating)

    status_filter = request.GET.get('status')
    if _is_staff(request.user):
        if status_filter:
            qs = qs.filter(status=status_filter)
    else:
        qs = qs.filter(status='published')

    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    start = (page - 1) * page_size
    end = start + page_size

    total = qs.count()
    reviews = qs[start:end]
    return Response({
        'count': total,
        'page': page,
        'page_size': page_size,
        'results': ReviewListSerializer(reviews, many=True, context={'request': request}).data,
    })


@api_view(['GET'])
def review_detail(request, pk):
    """评价详情（未发布评价仅本人或管理员可见）"""
    try:
        review = Review.objects.select_related(
            'user', 'merchant', 'product', 'order'
        ).get(pk=pk)
    except Review.DoesNotExist:
        return Response({'error': '评价不存在'}, status=404)
    if review.status != 'published':
        user = request.user
        if not _is_staff(user) and review.user_id != getattr(user, 'id', None):
            return Response({'error': '评价不存在'}, status=404)
    return Response(ReviewDetailSerializer(review, context={'request': request}).data)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def review_create(request):
    """发布评价（用户）：校验订单归属与完成状态，提交后待审核。"""
    serializer = ReviewCreateSerializer(data=request.data, context={'request': request})
    if serializer.is_valid():
        # Check if user already reviewed this order
        order_id = serializer.validated_data['order'].id
        existing = Review.objects.filter(
            order_id=order_id, user=request.user
        ).exists()
        if existing:
            return Response({'error': '您已评价过该订单'}, status=400)
        review = serializer.save()
        return Response(ReviewDetailSerializer(review, context={'request': request}).data, status=201)
    return Response(serializer.errors, status=400)


@api_view(['PUT', 'PATCH'])
@permission_classes([IsAuthenticated])
def review_update(request, pk):
    """修改评价（仅评价者本人，修改后重新待审核）"""
    try:
        review = Review.objects.get(pk=pk)
    except Review.DoesNotExist:
        return Response({'error': '评价不存在'}, status=404)

    if review.user != request.user:
        return Response({'error': '无权修改'}, status=403)

    serializer = ReviewCreateSerializer(review, data=request.data, partial=True, context={'request': request})
    if serializer.is_valid():
        review = serializer.save()
        _invalidate_merchant_stats(review.merchant)
        return Response(ReviewDetailSerializer(review, context={'request': request}).data)
    return Response(serializer.errors, status=400)


@api_view(['DELETE'])
@permission_classes([IsAuthenticated])
def review_delete(request, pk):
    """删除评价（仅评价者本人或管理员）"""
    try:
        review = Review.objects.get(pk=pk)
    except Review.DoesNotExist:
        return Response({'error': '评价不存在'}, status=404)

    if review.user != request.user and not request.user.is_superuser:
        return Response({'error': '无权删除'}, status=403)

    merchant = review.merchant
    review.delete()
    _invalidate_merchant_stats(merchant)
    return Response({'message': '评价已删除'})


@api_view(['POST'])
@permission_classes([IsAdminUser])
def review_moderate(request, pk):
    """审核评价：published 通过展示 / hidden 隐藏 / pending_review 退回待审。"""
    try:
        review = Review.objects.get(pk=pk)
    except Review.DoesNotExist:
        return Response({'error': '评价不存在'}, status=404)

    target = request.data.get('status')
    allowed = dict(Review.STATUS_CHOICES)
    if target not in allowed:
        return Response({'error': '无效的审核状态'}, status=400)
    if target == review.status:
        return Response({'message': f'评价已是{allowed[target]}状态', 'status': target})

    review.status = target
    review.save(update_fields=['status', 'updated_at'])
    _invalidate_merchant_stats(review.merchant)
    return Response({
        'message': f'评价已{allowed[target]}',
        'id': review.id,
        'status': target,
        'status_display': allowed[target],
    })


# ========== 商户回复 ==========

@api_view(['PUT'])
@permission_classes([IsAuthenticated])
def review_reply(request, pk):
    """商户回复评价"""
    try:
        review = Review.objects.get(pk=pk)
    except Review.DoesNotExist:
        return Response({'error': '评价不存在'}, status=404)

    # Verify user is merchant owner
    merchant = review.merchant
    if merchant.owner != request.user and not request.user.is_superuser:
        return Response({'error': '无权回复'}, status=403)

    serializer = ReviewReplySerializer(review, data=request.data, partial=True)
    if serializer.is_valid():
        review = serializer.save()
        return Response({
            'merchant_reply': review.merchant_reply,
            'merchant_reply_at': review.merchant_reply_at,
        })
    return Response(serializer.errors, status=400)


# ========== 点赞 ==========

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def review_like_toggle(request, pk):
    """点赞/取消点赞评价"""
    try:
        review = Review.objects.get(pk=pk)
    except Review.DoesNotExist:
        return Response({'error': '评价不存在'}, status=404)

    serializer = ReviewLikeSerializer(
        data={'review': review.id},
        context={'request': request}
    )
    if serializer.is_valid():
        review_like = serializer.save()
        return Response({
            'liked': review_like.pk is not None,
            'like_count': review.likes.count(),
        })
    return Response(serializer.errors, status=400)


# ========== 商户评价统计 ==========

@api_view(['GET'])
def merchant_review_stats(request, merchant_id):
    """商户评价统计（评分分布、最新评论）"""
    from merchants.models import Merchant

    cache_key = f'merchant_review_stats:{merchant_id}'
    cached = cache.get(cache_key)
    if cached:
        return Response(cached)

    try:
        merchant = Merchant.objects.get(pk=merchant_id)
    except Merchant.DoesNotExist:
        return Response({'error': '商户不存在'}, status=404)

    qs = Review.objects.filter(merchant=merchant, status='published')

    # Rating distribution
    rating_dist = qs.values('rating').annotate(count=Count('id')).order_by('-rating')
    rating_dict = {str(r['rating']): r['count'] for r in rating_dist}

    # Average rating
    avg_result = qs.aggregate(avg_rating=Avg('rating'))
    avg_rating = round(avg_result['avg_rating'], 2) if avg_result['avg_rating'] else 0

    result = {
        'merchant_id': merchant.id,
        'merchant_name': merchant.name,
        'avg_rating': avg_rating,
        'total_reviews': qs.count(),
        'rating_distribution': rating_dict,
    }
    cache.set(cache_key, result, CACHE_TIMEOUT)
    return Response(result)


@api_view(['GET'])
def user_reviews(request, user_id):
    """用户的评价列表（仅展示已发布）"""
    qs = Review.objects.filter(user_id=user_id, status='published').select_related('merchant', 'product', 'order')

    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    start = (page - 1) * page_size
    end = start + page_size

    total = qs.count()
    reviews = qs[start:end]
    return Response({
        'count': total,
        'page': page,
        'page_size': page_size,
        'results': ReviewListSerializer(reviews, many=True, context={'request': request}).data,
    })


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def my_reviews(request):
    """我的评价（含待审核/已隐藏状态），供 C 端“我的评价”页使用。"""
    qs = Review.objects.filter(user=request.user).select_related('merchant', 'product', 'order')

    status_filter = request.GET.get('status')
    if status_filter:
        qs = qs.filter(status=status_filter)

    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    start = (page - 1) * page_size
    end = start + page_size

    total = qs.count()
    reviews = qs[start:end]
    return Response({
        'count': total,
        'page': page,
        'page_size': page_size,
        'results': ReviewListSerializer(reviews, many=True, context={'request': request}).data,
    })


@api_view(['GET'])
@permission_classes([AllowAny])
def product_review_summary(request, product_id):
    """商品评价摘要：均分/总数/星级分布/带图数 + 最新 3 条（仅已发布）。"""
    qs = Review.objects.filter(product_id=product_id, status='published')

    rating_dist = qs.values('rating').annotate(count=Count('id')).order_by('-rating')
    rating_dict = {str(r['rating']): r['count'] for r in rating_dist}
    avg_result = qs.aggregate(avg_rating=Avg('rating'))
    avg_rating = round(avg_result['avg_rating'], 2) if avg_result['avg_rating'] else 0

    recent = (
        qs.select_related('user', 'merchant', 'product', 'order')
        .prefetch_related('images')
        .order_by('-created_at')[:3]
    )
    return Response({
        'product_id': product_id,
        'avg_rating': avg_rating,
        'total_reviews': qs.count(),
        'rating_distribution': rating_dict,
        'with_image_count': qs.filter(images__isnull=False).distinct().count(),
        'recent': ReviewListSerializer(recent, many=True, context={'request': request}).data,
    })

