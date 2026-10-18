"""P5 API views"""
from rest_framework.decorators import api_view, permission_classes, authentication_classes
from rest_framework.permissions import IsAdminUser, IsAuthenticated
from rest_framework.authentication import TokenAuthentication, SessionAuthentication
from rest_framework.response import Response
from rest_framework import status
from django.db.models import Count, Sum, F
from django.utils import timezone
from django.db.models.functions import TruncDay, TruncMonth
from django.contrib.auth import get_user_model


# --- Manual Payment Marking ---
@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def manual_mark_payment(request, order_id):
    """手动标记支付（线下转账确认，触发库存销售出库）"""
    from orders.models import Order
    from orders.services import pay_order
    try:
        order = Order.objects.get(id=order_id)
    except Order.DoesNotExist:
        return Response({'error': '订单不存在'}, status=404)

    payment_method = request.data.get('payment_method', 'bank_transfer')
    transaction_id = request.data.get('transaction_id', '')

    try:
        pay_order(order, payment_method=payment_method, transaction_id=transaction_id,
                  operator=request.user, remark='手动标记支付')
    except ValueError as e:
        return Response({'error': str(e)}, status=400)

    return Response({'message': '标记成功', 'order_status': order.status})


# --- Order Repurchase ---
@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def order_repurchase(request, order_id):
    """订单再次购买（将原订单商品加入购物车）"""
    from orders.models import Order
    from cart.models import CartItem
    from .services import fulfillment_orders

    try:
        order = Order.objects.get(id=order_id, user=request.user)
    except Order.DoesNotExist:
        return Response({'error': '订单不存在'}, status=404)

    items = [
        item
        for target in fulfillment_orders(order)
        for item in target.items.select_related('sku').all()
    ]
    added = 0
    for item in items:
        CartItem.objects.get_or_create(
            user=request.user,
            product_id=item.product_id,
            sku=item.sku,
            defaults={'quantity': item.quantity},
        )
        added += 1

    return Response({'message': f'已将{added}个商品加入购物车', 'added_count': added})


# --- Admin Adjust Integral ---
@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def admin_adjust_integral(request, user_id):
    """管理员手动调整积分"""
    from django.contrib.auth import get_user_model

    from users.models_p1 import UserIntegralLog

    User = get_user_model()
    try:
        user = User.objects.get(id=user_id)
    except User.DoesNotExist:
        return Response({'error': '用户不存在'}, status=404)

    amount = int(request.data.get('amount', 0))
    reason = request.data.get('reason', '管理员调整')

    if amount == 0:
        return Response({'error': '调整数量不能为0'}, status=400)

    current_balance = user.integral_logs.aggregate(total=Sum('amount'))['total'] or 0
    new_balance = current_balance + amount
    if new_balance < 0:
        return Response({'error': '积分余额不足，无法扣减'}, status=400)

    UserIntegralLog.objects.create(
        user=user,
        type='admin_adjust',
        amount=amount,
        balance=new_balance,
        reason=reason,
        source='admin',
    )
    return Response({'message': '调整成功', 'amount': amount, 'new_balance': new_balance})


# --- Stats Dashboard APIs ---
@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def stats_top_products(request):
    """热销商品 Top N"""
    from orders.models import OrderItem
    from django.db.models import Sum

    limit = int(request.GET.get('limit', 10))
    days = int(request.GET.get('days', 30))
    since = timezone.now() - timezone.timedelta(days=days)

    qs = OrderItem.objects.filter(
        order__created_at__gte=since
    ).values('product_id', 'product_name').annotate(
        total_quantity=Sum('quantity'),
        total_orders=Count('order_id', distinct=True),
        total_revenue=Sum('total_price'),
    ).order_by('-total_quantity')[:limit]

    results = []
    for row in qs:
        row = dict(row)
        row['total_revenue'] = float(row['total_revenue']) if row['total_revenue'] is not None else 0
        results.append(row)
    return Response({'results': results})


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def stats_payment_distribution(request):
    """支付方式分布"""
    from orders.models import Payment
    from django.db.models import Sum

    days = int(request.GET.get('days', 30))
    since = timezone.now() - timezone.timedelta(days=days)

    qs = Payment.objects.filter(
        created_at__gte=since, status='success'
    ).values('payment_method').annotate(
        count=Count('id'),
        total_amount=Sum('amount'),
    )

    results = []
    for item in qs:
        method_map = dict(Payment.METHOD_CHOICES)
        results.append({
            'method': item['payment_method'],
            'method_name': method_map.get(item['payment_method'], item['payment_method']),
            'count': item['count'],
            'total_amount': float(item['total_amount']),
        })

    return Response({'results': results})


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def stats_user_trend(request):
    """新增用户趋势"""
    days = int(request.GET.get('days', 30))
    since = timezone.now() - timezone.timedelta(days=days)

    qs = (get_user_model()
          .objects
          .filter(date_joined__gte=since)
          .annotate(date=TruncDay('date_joined'))
          .values('date')
          .annotate(count=Count('id'))
          .order_by('date'))

    return Response({'results': [{'date': str(d['date']), 'count': d['count']} for d in qs]})
