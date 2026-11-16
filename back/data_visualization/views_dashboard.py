"""Dashboard API views — platform analytics (入驻商看板 P4-5 重建)。

Platform endpoints (IsAdminUser): overview, order trend, revenue trend,
merchant ranking, category distribution (按商品分类), city distribution (按收货城市).
"""

import hashlib
from datetime import timedelta, datetime

from django.utils import timezone
from django.contrib.auth import get_user_model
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

User = get_user_model()

CACHE_TIMEOUT = 300
TIME_RANGE_MAP = {
    'last_7_days': 7,
    'last_30_days': 30,
    'last_90_days': 90,
}


# ========== Shared utilities ==========

def _get_date_range(time_range):
    """时间窗解析。'all' 表示全量（返回 (None, None)，配合 _range_filter 不加日期条件）。

    历史缺陷：未知/全量取值一律回落 7 天，导致 time_range=all 与看板首屏恒为近 7 天。
    """
    if time_range == 'all':
        return None, None
    end = timezone.now()
    days = TIME_RANGE_MAP.get(time_range, 7)
    return end - timedelta(days=days), end


def _range_filter(field, start, end):
    """datetime 字段的区间 kwargs；start/end 为 None 时返回空 dict（不过滤）。"""
    return {f'{field}__range': (start, end)} if start and end else {}


def _date_field_filter(field, start, end):
    """date 字段（如 Settlement.period_end）的区间 kwargs。"""
    return {f'{field}__range': (start.date(), end.date())} if start and end else {}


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
    rng = _range_filter('created_at', start, end)

    # GMV — delivered orders
    gmv_result = Order.objects.filter(
        status='delivered', **rng
    ).aggregate(total=Sum('final_amount'))
    gmv = float(gmv_result['total'] or 0)

    # Orders by status
    order_by_status = Order.objects.filter(
        **rng
    ).values('status').annotate(count=Count('id'))
    order_status_dict = {r['status']: r['count'] for r in order_by_status}

    # Total merchants by status
    merchant_by_status = Merchant.objects.values('status').annotate(count=Count('id'))
    merchant_status_dict = {r['status']: r['count'] for r in merchant_by_status}

    # Total commission
    commission_result = Settlement.objects.filter(
        **_date_field_filter('period_end', start, end)
    ).aggregate(total=Sum('platform_commission'))
    commission = float(commission_result['total'] or 0)

    # Total refunds
    refund_result = Refund.objects.filter(
        status__in=['approved', 'completed'], **rng
    ).aggregate(total=Sum('amount'))
    total_refund = float(refund_result['total'] or 0)

    # Avg rating
    avg_result = Review.objects.filter(
        status='published', **rng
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
        # 看板 KPI 卡契约：用户数/评价数（P4-5 重建时前端卡片已存在，后端漏发字段）
        'total_users': User.objects.count(),
        'total_reviews': Review.objects.filter(status='published').count(),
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
        **_range_filter('created_at', start, end)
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
        **_date_field_filter('period_end', start, end)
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
    """商户排名：按收入/订单数/评分。

    行内同时返回 GMV / 订单数 / 评分 / 状态，供看板「商户排名 TOP N」表格直接渲染
    （P4-5 重建时只回 value，前端四列恒为空）。
    """
    metric = request.GET.get('metric', 'revenue')
    time_range = request.GET.get('time_range', 'last_7_days')
    limit = int(request.GET.get('limit', 10))
    cache_key = f'platform_merchant_ranking:{metric}:{time_range}:{limit}'
    cached = _try_cache(cache_key)
    if cached:
        return Response(cached)

    start, end = _get_date_range(time_range)
    rng_q = Q(**_range_filter('orders__created_at', start, end))

    ranked = Merchant.objects.filter(status='approved').annotate(
        order_count=Count('orders', filter=rng_q),
        gmv=Coalesce(
            Sum('orders__final_amount', filter=rng_q & Q(orders__status='delivered')),
            0, output_field=FloatField(),
        ),
    )
    # 评分不落库（P4-2），单独聚合，避免与 orders 的 join 相互放大行数
    rating_map = {
        r['merchant']: round(float(r['avg_rating'] or 0), 2)
        for r in Review.objects.filter(status='published', merchant__isnull=False)
        .values('merchant').annotate(avg_rating=Avg('rating'))
    }
    rows = [
        {
            'id': m.id,
            'name': m.name,
            'order_count': m.order_count,
            'gmv': float(m.gmv),
            'avg_rating': rating_map.get(m.id, 0.0),
            'status': m.status,
        }
        for m in ranked
    ]
    if metric == 'order_count':
        rows.sort(key=lambda r: (-r['order_count'], -r['gmv']))
    elif metric == 'rating':
        rows.sort(key=lambda r: (-r['avg_rating'], -r['gmv']))
    else:  # revenue
        rows.sort(key=lambda r: (-r['gmv'], -r['order_count']))
    rows = rows[:limit]
    value_key = {'order_count': 'order_count', 'rating': 'avg_rating'}.get(metric, 'gmv')
    for r in rows:
        r['value'] = r[value_key]

    result = {
        'time_range': time_range,
        'metric': metric,
        'ranking': rows,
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
    items = OrderItem.objects.filter(**_range_filter('order__created_at', start, end))

    if metric == 'revenue':
        dist = items.values('product__categories__name').annotate(
            total=Coalesce(Sum('total_price'), 0, output_field=FloatField())
        ).order_by('-total')
        result = {
            'time_range': time_range,
            'metric': 'revenue',
            'distribution': [{'category': r['product__categories__name'] or '未分类', 'total': float(r['total'])} for r in dist],
        }
    else:  # orders
        dist = items.values('product__categories__name').annotate(
            count=Count('order', distinct=True)
        ).order_by('-count')
        result = {
            'time_range': time_range,
            'metric': 'orders',
            'distribution': [{'category': r['product__categories__name'] or '未分类', 'count': r['count']} for r in dist],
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
    orders = Order.objects.filter(mall__isnull=False, **_range_filter('created_at', start, end))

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
