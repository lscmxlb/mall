"""
Dashboard API views — platform and merchant analytics.

Platform endpoints (IsAdminUser): overview, order trend, revenue trend,
merchant ranking, category distribution, city distribution.

Merchant endpoints (IsAuthenticated + ownership/staff check):
overview, order trend, revenue trend, rating trend, review response rate.
"""

import hashlib
from datetime import timedelta, datetime

from django.utils import timezone
from django.core.cache import cache
from django.db.models import Sum, Count, Avg, Q, F, FloatField
from django.db.models.functions import TruncDate, TruncWeek, Coalesce
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from rest_framework.response import Response

from orders.models import Order, Refund
from merchants.models import Merchant, MerchantStaff
from settlement.models import Settlement
from reviews.models import Review

CACHE_TIMEOUT = 300
TIME_RANGE_MAP = {
    'last_7_days': 7,
    'last_30_days': 30,
    'last_90_days': 90,
}


# ========== Shared utilities ==========

def _get_date_range(time_range):
    end = timezone.now()
    days = TIME_RANGE_MAP.get(time_range, 7)
    return end - timedelta(days=days), end


def _check_merchant_access(user, merchant_id):
    try:
        m = Merchant.objects.get(pk=merchant_id)
    except Merchant.DoesNotExist:
        return False, None
    if user.is_superuser or m.owner == user:
        return True, m
    if MerchantStaff.objects.filter(merchant=m, user=user).exists():
        return True, m
    return False, None


def _cache_response(cache_key, data, timeout=CACHE_TIMEOUT):
    cache.set(cache_key, data, timeout)
    return Response(data)


def _try_cache(cache_key):
    return cache.get(cache_key)


# ========== Platform Dashboard (IsAdminUser) ==========

@api_view(['GET'])
@permission_classes([IsAdminUser])
def platform_overview(request):
    """平台全局概览：GMV、订单、商户、抽佣、退款、评分"""
    time_range = request.GET.get('time_range', 'last_7_days')
    cache_key = f'platform_dashboard:{time_range}'
    cached = _try_cache(cache_key)
    if cached:
        return Response(cached)

    start, end = _get_date_range(time_range)

    # GMV — delivered orders
    gmv_result = Order.objects.filter(
        status='delivered', created_at__range=(start, end)
    ).aggregate(total=Sum('final_amount'))
    gmv = float(gmv_result['total'] or 0)

    # Orders by status
    order_by_status = Order.objects.filter(
        created_at__range=(start, end)
    ).values('status').annotate(count=Count('id'))
    order_status_dict = {r['status']: r['count'] for r in order_by_status}

    # Total merchants by status
    merchant_by_status = Merchant.objects.values('status').annotate(count=Count('id'))
    merchant_status_dict = {r['status']: r['count'] for r in merchant_by_status}

    # Total commission
    commission_result = Settlement.objects.filter(
        period_end__range=(start.date(), end.date())
    ).aggregate(total=Sum('platform_commission'))
    commission = float(commission_result['total'] or 0)

    # Total refunds
    refund_result = Refund.objects.filter(
        status__in=['approved', 'completed'], created_at__range=(start, end)
    ).aggregate(total=Sum('amount'))
    total_refund = float(refund_result['total'] or 0)

    # Avg rating
    avg_result = Review.objects.filter(
        status='published', created_at__range=(start, end)
    ).aggregate(avg=Avg('rating'))
    avg_rating = round(float(avg_result['avg'] or 0), 2)

    result = {
        'time_range': time_range,
        'gmv': gmv,
        'orders_by_status': order_status_dict,
        'total_orders': sum(order_status_dict.values()),
        'merchants_by_status': merchant_status_dict,
        'total_merchants': sum(merchant_status_dict.values()),
        'platform_commission': commission,
        'total_refunds': total_refund,
        'avg_rating': avg_rating,
    }
    return _cache_response(cache_key, result)


@api_view(['GET'])
@permission_classes([IsAdminUser])
def platform_order_trend(request):
    """平台订单趋势：按日统计订单数和收入"""
    time_range = request.GET.get('time_range', 'last_7_days')
    cache_key = f'platform_order_trend:{time_range}'
    cached = _try_cache(cache_key)
    if cached:
        return Response(cached)

    start, end = _get_date_range(time_range)

    trend = Order.objects.filter(
        created_at__range=(start, end)
    ).annotate(date=TruncDate('created_at')).values('date').annotate(
        order_count=Count('id'),
        revenue=Coalesce(Sum('final_amount'), 0, output_field=FloatField())
    ).order_by('date')

    result = {
        'time_range': time_range,
        'trend': [
            {'date': r['date'].isoformat(), 'order_count': r['order_count'], 'revenue': float(r['revenue'])}
            for r in trend
        ],
    }
    return _cache_response(cache_key, result)


@api_view(['GET'])
@permission_classes([IsAdminUser])
def platform_revenue_trend(request):
    """平台抽佣趋势：按日统计结算佣金"""
    time_range = request.GET.get('time_range', 'last_30_days')
    cache_key = f'platform_revenue_trend:{time_range}'
    cached = _try_cache(cache_key)
    if cached:
        return Response(cached)

    start, end = _get_date_range(time_range)

    trend = Settlement.objects.filter(
        period_end__range=(start.date(), end.date())
    ).annotate(date=TruncDate('period_end')).values('date').annotate(
        commission=Coalesce(Sum('platform_commission'), 0, output_field=FloatField()),
        sales=Coalesce(Sum('total_sales'), 0, output_field=FloatField()),
    ).order_by('date')

    result = {
        'time_range': time_range,
        'trend': [
            {'date': r['date'].isoformat(), 'commission': float(r['commission']), 'sales': float(r['sales'])}
            for r in trend
        ],
    }
    return _cache_response(cache_key, result)


@api_view(['GET'])
@permission_classes([IsAdminUser])
def platform_merchant_ranking(request):
    """商户排名：按收入/订单数/评分"""
    metric = request.GET.get('metric', 'revenue')
    time_range = request.GET.get('time_range', 'last_7_days')
    limit = int(request.GET.get('limit', 10))
    cache_key = f'platform_merchant_ranking:{metric}:{time_range}:{limit}'
    cached = _try_cache(cache_key)
    if cached:
        return Response(cached)

    start, end = _get_date_range(time_range)

    if metric == 'revenue':
        merchants = Merchant.objects.filter(status='approved').annotate(
            metric_value=Coalesce(Sum('orders__final_amount', filter=Q(
                orders__status='delivered',
                orders__created_at__range=(start, end),
            )), 0, output_field=FloatField())
        ).order_by('-metric_value')[:limit]
        result = {
            'time_range': time_range,
            'metric': 'revenue',
            'ranking': [
                {'id': m.id, 'name': m.name, 'value': float(m.metric_value)}
                for m in merchants
            ],
        }
    elif metric == 'order_count':
        merchants = Merchant.objects.filter(status='approved').annotate(
            metric_value=Coalesce(Count('orders', filter=Q(
                orders__created_at__range=(start, end),
            )), 0)
        ).order_by('-metric_value')[:limit]
        result = {
            'time_range': time_range,
            'metric': 'order_count',
            'ranking': [
                {'id': m.id, 'name': m.name, 'value': m.metric_value}
                for m in merchants
            ],
        }
    else:  # rating
        merchants = Merchant.objects.filter(status='approved').order_by('-rating')[:limit]
        result = {
            'time_range': time_range,
            'metric': 'rating',
            'ranking': [
                {'id': m.id, 'name': m.name, 'value': float(m.rating)}
                for m in merchants
            ],
        }

    return _cache_response(cache_key, result)


@api_view(['GET'])
@permission_classes([IsAdminUser])
def platform_category_distribution(request):
    """类目分布：按类目统计订单/收入/商户数"""
    metric = request.GET.get('metric', 'orders')
    time_range = request.GET.get('time_range', 'last_7_days')
    cache_key = f'platform_category_dist:{metric}:{time_range}'
    cached = _try_cache(cache_key)
    if cached:
        return Response(cached)

    start, end = _get_date_range(time_range)

    if metric == 'merchants':
        dist = Merchant.objects.filter(status='approved').values(
            'category__name'
        ).annotate(count=Count('id')).order_by('-count')
        result = {
            'time_range': time_range,
            'metric': 'merchants',
            'distribution': [{'category': r['category__name'] or '未分类', 'count': r['count']} for r in dist],
        }
    elif metric == 'revenue':
        dist = Merchant.objects.filter(status='approved').values(
            'category__name'
        ).annotate(
            total=Coalesce(Sum('orders__final_amount', filter=Q(
                orders__status='delivered',
                orders__created_at__range=(start, end),
            )), 0, output_field=FloatField())
        ).order_by('-total')
        result = {
            'time_range': time_range,
            'metric': 'revenue',
            'distribution': [{'category': r['category__name'] or '未分类', 'total': float(r['total'])} for r in dist],
        }
    else:  # orders
        dist = Merchant.objects.filter(status='approved').values(
            'category__name'
        ).annotate(
            count=Count('orders', filter=Q(
                orders__created_at__range=(start, end),
            ))
        ).order_by('-count')
        result = {
            'time_range': time_range,
            'metric': 'orders',
            'distribution': [{'category': r['category__name'] or '未分类', 'count': r['count']} for r in dist],
        }

    return _cache_response(cache_key, result)


@api_view(['GET'])
@permission_classes([IsAdminUser])
def platform_city_distribution(request):
    """城市分布：按城市统计商户/订单/收入"""
    metric = request.GET.get('metric', 'merchants')
    time_range = request.GET.get('time_range', 'last_7_days')
    cache_key = f'platform_city_dist:{metric}:{time_range}'
    cached = _try_cache(cache_key)
    if cached:
        return Response(cached)

    start, end = _get_date_range(time_range)

    if metric == 'merchants':
        dist = Merchant.objects.filter(status='approved').values('city').annotate(
            count=Count('id')
        ).order_by('-count')
        result = {
            'time_range': time_range,
            'metric': 'merchants',
            'distribution': [{'city': r['city'] or '未填写', 'count': r['count']} for r in dist],
        }
    elif metric == 'revenue':
        dist = Merchant.objects.filter(status='approved').values('city').annotate(
            total=Coalesce(Sum('orders__final_amount', filter=Q(
                orders__status='delivered',
                orders__created_at__range=(start, end),
            )), 0, output_field=FloatField())
        ).order_by('-total')
        result = {
            'time_range': time_range,
            'metric': 'revenue',
            'distribution': [{'city': r['city'] or '未填写', 'total': float(r['total'])} for r in dist],
        }
    else:  # orders
        dist = Merchant.objects.filter(status='approved').values('city').annotate(
            count=Count('orders', filter=Q(
                orders__created_at__range=(start, end),
            ))
        ).order_by('-count')
        result = {
            'time_range': time_range,
            'metric': 'orders',
            'distribution': [{'city': r['city'] or '未填写', 'count': r['count']} for r in dist],
        }

    return _cache_response(cache_key, result)


# ========== Merchant Dashboard (IsAuthenticated + access check) ==========

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def merchant_overview(request, merchant_id):
    """商户数据概览：销售额、订单数、客单价、退款率、评分"""
    time_range = request.GET.get('time_range', 'last_7_days')
    has_access, merchant = _check_merchant_access(request.user, merchant_id)
    if not has_access:
        return Response({'error': '无权访问该商户'}, status=403)

    cache_key = f'merchant_dashboard:{merchant_id}:overview:{time_range}'
    cached = _try_cache(cache_key)
    if cached:
        return Response(cached)

    start, end = _get_date_range(time_range)

    # Sales
    sales_result = Order.objects.filter(
        merchant=merchant, status='delivered', created_at__range=(start, end)
    ).aggregate(total=Sum('final_amount'))
    total_sales = float(sales_result['total'] or 0)

    # Order count
    order_count_result = Order.objects.filter(
        merchant=merchant, created_at__range=(start, end)
    ).aggregate(count=Count('id'))
    order_count = order_count_result['count']

    # Average order value
    aov_result = Order.objects.filter(
        merchant=merchant, status='delivered', created_at__range=(start, end)
    ).aggregate(avg=Avg('final_amount'))
    avg_order_value = round(float(aov_result['avg'] or 0), 2)

    # Refund rate
    total_delivered = Order.objects.filter(
        merchant=merchant, status='delivered', created_at__range=(start, end)
    ).count()
    total_refunded = Order.objects.filter(
        merchant=merchant, status='refunded', created_at__range=(start, end)
    ).count()
    refund_rate = round(total_refunded / total_delivered * 100, 2) if total_delivered > 0 else 0

    result = {
        'merchant_id': merchant.id,
        'merchant_name': merchant.name,
        'time_range': time_range,
        'total_sales': total_sales,
        'order_count': order_count,
        'avg_order_value': avg_order_value,
        'refund_rate': refund_rate,
        'rating': float(merchant.rating),
        'review_count': merchant.review_count,
    }
    return _cache_response(cache_key, result)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def merchant_order_trend(request, merchant_id):
    """商户订单趋势：按日统计各状态订单数"""
    time_range = request.GET.get('time_range', 'last_7_days')
    has_access, merchant = _check_merchant_access(request.user, merchant_id)
    if not has_access:
        return Response({'error': '无权访问该商户'}, status=403)

    cache_key = f'merchant_dashboard:{merchant_id}:order_trend:{time_range}'
    cached = _try_cache(cache_key)
    if cached:
        return Response(cached)

    start, end = _get_date_range(time_range)

    trend = Order.objects.filter(
        merchant=merchant, created_at__range=(start, end)
    ).annotate(date=TruncDate('created_at')).values('date').annotate(
        total=Count('id'),
        delivered=Count('id', filter=Q(status='delivered')),
        cancelled=Count('id', filter=Q(status='cancelled')),
        pending=Count('id', filter=Q(status='pending')),
        confirmed=Count('id', filter=Q(status='confirmed')),
    ).order_by('date')

    result = {
        'merchant_id': merchant_id,
        'time_range': time_range,
        'trend': [
            {
                'date': r['date'].isoformat(),
                'total': r['total'],
                'delivered': r['delivered'],
                'cancelled': r['cancelled'],
                'pending': r['pending'],
                'confirmed': r['confirmed'],
            }
            for r in trend
        ],
    }
    return _cache_response(cache_key, result)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def merchant_revenue_trend(request, merchant_id):
    """商户收入趋势：按日统计已完成订单收入"""
    time_range = request.GET.get('time_range', 'last_7_days')
    has_access, merchant = _check_merchant_access(request.user, merchant_id)
    if not has_access:
        return Response({'error': '无权访问该商户'}, status=403)

    cache_key = f'merchant_dashboard:{merchant_id}:revenue_trend:{time_range}'
    cached = _try_cache(cache_key)
    if cached:
        return Response(cached)

    start, end = _get_date_range(time_range)

    trend = Order.objects.filter(
        merchant=merchant, status='delivered', created_at__range=(start, end)
    ).annotate(date=TruncDate('created_at')).values('date').annotate(
        revenue=Coalesce(Sum('final_amount'), 0, output_field=FloatField()),
        order_count=Count('id'),
    ).order_by('date')

    result = {
        'merchant_id': merchant_id,
        'time_range': time_range,
        'trend': [
            {'date': r['date'].isoformat(), 'revenue': float(r['revenue']), 'order_count': r['order_count']}
            for r in trend
        ],
    }
    return _cache_response(cache_key, result)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def merchant_rating_trend(request, merchant_id):
    """商户评分趋势：按周统计平均评分"""
    time_range = request.GET.get('time_range', 'last_30_days')
    has_access, merchant = _check_merchant_access(request.user, merchant_id)
    if not has_access:
        return Response({'error': '无权访问该商户'}, status=403)

    cache_key = f'merchant_dashboard:{merchant_id}:rating_trend:{time_range}'
    cached = _try_cache(cache_key)
    if cached:
        return Response(cached)

    start, end = _get_date_range(time_range)

    trend = Review.objects.filter(
        merchant=merchant, status='published', created_at__range=(start, end)
    ).annotate(week=TruncWeek('created_at')).values('week').annotate(
        avg_rating=Coalesce(Avg('rating'), 0, output_field=FloatField()),
        review_count=Count('id'),
    ).order_by('week')

    result = {
        'merchant_id': merchant_id,
        'time_range': time_range,
        'trend': [
            {
                'week': r['week'].isoformat(),
                'avg_rating': round(float(r['avg_rating']), 2),
                'review_count': r['review_count'],
            }
            for r in trend
        ],
    }
    return _cache_response(cache_key, result)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def merchant_review_response_rate(request, merchant_id):
    """商户评价回复率"""
    has_access, merchant = _check_merchant_access(request.user, merchant_id)
    if not has_access:
        return Response({'error': '无权访问该商户'}, status=403)

    cache_key = f'merchant_dashboard:{merchant_id}:review_response_rate'
    cached = _try_cache(cache_key)
    if cached:
        return Response(cached)

    total_reviews = Review.objects.filter(merchant=merchant, status='published').count()
    replied_reviews = Review.objects.filter(
        merchant=merchant, status='published',
        merchant_reply__isnull=False
    ).exclude(merchant_reply='').count()

    response_rate = round(replied_reviews / total_reviews * 100, 2) if total_reviews > 0 else 0

    result = {
        'merchant_id': merchant_id,
        'total_reviews': total_reviews,
        'replied_reviews': replied_reviews,
        'response_rate': response_rate,
    }
    return _cache_response(cache_key, result)
