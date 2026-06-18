from django.utils import timezone
from django.db.models import Avg, Count
from django.core.cache import cache
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response
from rest_framework import status

from .models import Review, ReviewLike
from .serializers import (
    ReviewListSerializer, ReviewDetailSerializer, ReviewCreateSerializer,
    ReviewReplySerializer, ReviewLikeSerializer,
)

CACHE_TIMEOUT = 300


def _update_merchant_counters(merchant):
    """Recompute merchant rating and review count from published reviews."""
    from merchants.models import Merchant
    result = Review.objects.filter(
        merchant=merchant, status='published'
    ).aggregate(avg_rating=Avg('rating'), review_count=Count('id'))
    merchant.rating = round(result['avg_rating'], 2) if result['avg_rating'] else 0
    merchant.review_count = result['review_count'] or 0
    merchant.save(update_fields=['rating', 'review_count'])
    cache.delete(f'merchant_review_stats:{merchant.id}')


# ========== 评价管理 ==========

@api_view(['GET'])
@permission_classes([AllowAny])
def review_list(request):
    """评价列表（支持商户/用户/评分筛选）"""
    qs = Review.objects.select_related('user', 'merchant', 'product').all()

    merchant_id = request.GET.get('merchant')
    if merchant_id:
        qs = qs.filter(merchant_id=merchant_id)
    user_id = request.GET.get('user')
    if user_id:
        qs = qs.filter(user_id=user_id)
    rating = request.GET.get('rating')
    if rating:
        qs = qs.filter(rating=rating)
    status_filter = request.GET.get('status')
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
    """评价详情"""
    try:
        review = Review.objects.select_related(
            'user', 'merchant', 'product', 'order'
        ).get(pk=pk)
    except Review.DoesNotExist:
        return Response({'error': '评价不存在'}, status=404)
    return Response(ReviewDetailSerializer(review, context={'request': request}).data)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def review_create(request):
    """发布评价（用户）"""
    serializer = ReviewCreateSerializer(data=request.data, context={'request': request})
    if serializer.is_valid():
        # Check if user already reviewed this order
        order_id = request.data.get('order')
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
    """修改评价（仅评价者本人）"""
    try:
        review = Review.objects.get(pk=pk)
    except Review.DoesNotExist:
        return Response({'error': '评价不存在'}, status=404)

    if review.user != request.user:
        return Response({'error': '无权修改'}, status=403)

    serializer = ReviewCreateSerializer(review, data=request.data, partial=True, context={'request': request})
    if serializer.is_valid():
        review = serializer.save()
        _update_merchant_counters(review.merchant)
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
    _update_merchant_counters(merchant)
    return Response({'message': '评价已删除'})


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
        # Check if user is merchant staff
        is_staff = merchant.staff.filter(user=request.user).exists()
        if not is_staff:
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
    """用户的评价列表"""
    qs = Review.objects.filter(user_id=user_id, status='published').select_related('merchant')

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
