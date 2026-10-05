"""Dashboard API views — platform analytics (入驻商看板 P4-5 重建)。

Platform endpoints (IsAdminUser): overview, order trend, revenue trend,
merchant ranking, category distribution (按商品分类), city distribution (按收货城市).
"""

import hashlib
from datetime import timedelta, datetime

from django.utils import timezone
from django.core.cache import cache
from django.db.models import Sum, Count, Avg, Q, F, FloatField
from django.db.models.functions import TruncDate, TruncWeek, Coalesce
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response

from orders.models import Order, OrderItem, Refund
from merchants.models import Merchant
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
    else:  # rating — 从已发布评价聚合（P4-2：商户评分不再落库）
        dist = Review.objects.filter(
            status='published', merchant__isnull=False,
        ).values('merchant', 'merchant__name').annotate(
            metric_value=Coalesce(Avg('rating'), 0, output_field=FloatField())
        ).order_by('-metric_value')[:limit]
        result = {
            'time_range': time_range,
            'metric': 'rating',
            'ranking': [
                {'id': r['merchant'], 'name': r['merchant__name'], 'value': round(float(r['metric_value']), 2)}
                for r in dist
            ],
        }

    return _cache_response(cache_key, result)


@api_view(['GET'])
@permission_classes([IsAdminUser])
def platform_category_distribution(request):
    """类目分布：按商品分类统计订单/收入（P4-2：原商户类目分布随入驻模式重建）"""
    metric = request.GET.get('metric', 'orders')
    time_range = request.GET.get('time_range', 'last_7_days')
    cache_key = f'platform_category_dist:{metric}:{time_range}'
    cached = _try_cache(cache_key)
    if cached:
        return Response(cached)

    start, end = _get_date_range(time_range)
    items = OrderItem.objects.filter(order__created_at__range=(start, end))

    if metric == 'revenue':
        dist = items.values('product__category__name').annotate(
            total=Coalesce(Sum('total_price'), 0, output_field=FloatField())
        ).order_by('-total')
        result = {
            'time_range': time_range,
            'metric': 'revenue',
            'distribution': [{'category': r['product__category__name'] or '未分类', 'total': float(r['total'])} for r in dist],
        }
    else:  # orders
        dist = items.values('product__category__name').annotate(
            count=Count('order', distinct=True)
        ).order_by('-count')
        result = {
            'time_range': time_range,
            'metric': 'orders',
            'distribution': [{'category': r['product__category__name'] or '未分类', 'count': r['count']} for r in dist],
        }

    return _cache_response(cache_key, result)


@api_view(['GET'])
@permission_classes([IsAdminUser])
def platform_city_distribution(request):
    """城市分布：按订单收货城市统计订单/收入（P4-2：原商户城市分布随入驻模式重建）"""
    metric = request.GET.get('metric', 'orders')
    time_range = request.GET.get('time_range', 'last_7_days')
    cache_key = f'platform_city_dist:{metric}:{time_range}'
    cached = _try_cache(cache_key)
    if cached:
        return Response(cached)

    start, end = _get_date_range(time_range)
    orders = Order.objects.filter(created_at__range=(start, end), mall__isnull=False)

    if metric == 'revenue':
        dist = orders.values('mall__city').annotate(
            total=Coalesce(Sum('final_amount'), 0, output_field=FloatField())
        ).order_by('-total')
        result = {
            'time_range': time_range,
            'metric': 'revenue',
            'distribution': [{'city': r['mall__city'] or '未填写', 'total': float(r['total'])} for r in dist],
        }
    else:  # orders
        dist = orders.values('mall__city').annotate(
            count=Count('id')
        ).order_by('-count')
        result = {
            'time_range': time_range,
            'metric': 'orders',
            'distribution': [{'city': r['mall__city'] or '未填写', 'count': r['count']} for r in dist],
        }

    return _cache_response(cache_key, result)
