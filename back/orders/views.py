from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from django.db.models import Q

from .models import Order, OrderItem, OrderLog, Payment, Refund
from .serializers import (
    OrderListSerializer, OrderDetailSerializer, OrderCreateSerializer,
    OrderSerializer, OrderItemSerializer, OrderLogSerializer, OrderItemCreateSerializer,
    PaymentSerializer, PaymentCreateSerializer,
    RefundListSerializer, RefundDetailSerializer, RefundCreateSerializer,
)

# 合法状态流转
VALID_TRANSITIONS = {
    'pending': ['confirmed', 'cancelled'],
    'confirmed': ['shipped', 'refunded'],
    'shipped': ['delivered'],
    'delivered': ['refunded'],
}


def _log_transition(order, user, from_status, to_status):
    """记录订单状态变更日志"""
    from .models import OrderLog
    OrderLog.objects.create(
        order=order,
        user=user,
        action=f'{from_status}_to_{to_status}',
        description=f'订单状态从 {from_status} 变更为 {to_status}',
    )


# ========== 订单管理 ==========

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def order_list(request):
    """订单列表（支持按用户、商户、状态筛选）"""
    user = request.user
    qs = Order.objects.select_related('merchant').prefetch_related('items').all()

    # 非管理员只能看自己的订单
    if not user.is_superuser:
        # 如果有商户身份，看本商户的订单
        if hasattr(user, 'owned_merchants') and user.owned_merchants.exists():
            merchant_ids = user.owned_merchants.values_list('id', flat=True)
            qs = qs.filter(merchant_id__in=merchant_ids)
        else:
            qs = qs.filter(user=user)

    status_filter = request.GET.get('status')
    if status_filter:
        qs = qs.filter(status=status_filter)
    merchant_id = request.GET.get('merchant')
    if merchant_id:
        qs = qs.filter(merchant_id=merchant_id)

    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    start = (page - 1) * page_size
    end = start + page_size

    total = qs.count()
    orders = qs[start:end]
    return Response({
        'count': total,
        'page': page,
        'page_size': page_size,
        'results': OrderListSerializer(orders, many=True).data,
    })


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def order_detail(request, pk):
    """订单详情"""
    try:
        order = Order.objects.select_related('merchant').prefetch_related(
            'items', 'payments', 'refunds'
        ).get(pk=pk)
    except Order.DoesNotExist:
        return Response({'error': '订单不存在'}, status=404)
    return Response(OrderDetailSerializer(order).data)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def order_create(request):
    """创建订单（C端用户下单）"""
    serializer = OrderCreateSerializer(data=request.data, context={'request': request})
    if serializer.is_valid():
        order = serializer.save()
        return Response(OrderDetailSerializer(order).data, status=201)
    import logging
    logger = logging.getLogger(__name__)
    logger.error(f'[order_create] serializer.errors: {serializer.errors}')
    return Response(serializer.errors, status=400)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def order_preview(request):
    """订单预览（计算总价、库存校验，不创建订单）"""
    from products.models import Product, Sku
    from warehouse.services import available_stock
    items_data = request.data.get('items', [])
    coupon_user_id = request.data.get('coupon_user_id')

    if not items_data:
        return Response({'error': '请至少选择一件商品'}, status=400)

    total_amount = 0
    items_preview = []
    errors = []

    for idx, item in enumerate(items_data):
        product_id = item.get('product_id')
        sku_id = item.get('sku_id')
        quantity = item.get('quantity', 1)

        if quantity <= 0:
            errors.append(f'第{idx+1}项商品数量必须大于0')
            continue

        try:
            product = Product.objects.get(pk=product_id)
        except Product.DoesNotExist:
            errors.append(f'商品ID {product_id} 不存在')
            continue

        if product.status != 'published':
            errors.append(f'商品「{product.title}」已下架')
            continue

        sku = None
        if sku_id:
            sku = Sku.objects.filter(pk=sku_id, product=product).first()
            if sku is None:
                errors.append(f'第{idx+1}项商品规格不存在')
                continue
        elif not product.has_specs:
            sku = product.skus.filter(is_active=True).order_by('id').first()
        if sku is None:
            errors.append(f'商品「{product.title}」请选择规格')
            continue

        avail = available_stock(sku)
        if avail < quantity:
            errors.append(f'商品「{product.title}」库存不足（可用: {avail}）')
            continue

        unit_price = float(sku.price)
        item_total = round(unit_price * quantity, 2)
        total_amount += item_total
        items_preview.append({
            'product_id': product_id,
            'sku_id': sku.id,
            'sku_code': sku.code,
            'product_name': product.title,
            'quantity': quantity,
            'unit_price': unit_price,
            'subtotal': item_total,
            'stock': avail,
        })

    if errors:
        return Response({'errors': errors}, status=400)

    # 计算优惠券折扣
    discount_amount = 0
    coupon_info = None
    if coupon_user_id:
        try:
            from coupon.models import CouponUser
            cu = CouponUser.objects.get(id=coupon_user_id, user=request.user, status='unused')
            coupon = cu.coupon
            if coupon.min_order_amount > 0 and total_amount < float(coupon.min_order_amount):
                coupon_info = {'error': f'订单金额需满¥{coupon.min_order_amount}'}
            else:
                if coupon.type == 'discount':
                    discount_amount = float(coupon.value)
                elif coupon.type == 'percentage':
                    discount_amount = total_amount * float(coupon.value)
                    if coupon.max_discount and discount_amount > float(coupon.max_discount):
                        discount_amount = float(coupon.max_discount)
                discount_amount = round(discount_amount, 2)
                coupon_info = {
                    'id': cu.id,
                    'name': coupon.name,
                    'type': coupon.type,
                    'discount': discount_amount,
                }
        except CouponUser.DoesNotExist:
            coupon_info = {'error': '优惠券不可用'}

    final_amount = round(total_amount - discount_amount, 2)

    return Response({
        'items': items_preview,
        'total_amount': round(total_amount, 2),
        'discount_amount': discount_amount,
        'final_amount': final_amount,
        'coupon': coupon_info,
    })


@api_view(['PUT'])
@permission_classes([IsAuthenticated])
def order_transition(request, pk):
    """订单状态流转"""
    try:
        order = Order.objects.get(pk=pk)
    except Order.DoesNotExist:
        return Response({'error': '订单不存在'}, status=404)

    target_status = request.data.get('status')
    if not target_status:
        return Response({'error': '请指定目标状态'}, status=400)

    # 验证状态流转合法性
    valid_next = VALID_TRANSITIONS.get(order.status, [])
    if target_status not in valid_next:
        return Response({
            'error': f'不允许从 {order.status} 流转到 {target_status}',
            'valid_next': valid_next,
        }, status=400)

    from_status = order.status
    order.status = target_status
    order.save(update_fields=['status', 'updated_at'])
    _log_transition(order, request.user, from_status, target_status)

    return Response({
        'message': f'订单已变更为 {order.get_status_display()}',
        'status': order.status,
    })


@api_view(['PUT'])
@permission_classes([IsAuthenticated])
def order_confirm(request, pk):
    """商户确认订单"""
    try:
        order = Order.objects.get(pk=pk)
    except Order.DoesNotExist:
        return Response({'error': '订单不存在'}, status=404)

    if order.status != 'pending':
        return Response({'error': '订单状态不是待处理'}, status=400)

    from_status = order.status
    order.status = 'confirmed'
    order.save(update_fields=['status', 'updated_at'])
    _log_transition(order, request.user, from_status, 'confirmed')

    return Response({'message': '订单已确认', 'status': 'confirmed'})


@api_view(['PUT'])
@permission_classes([IsAuthenticated])
def order_complete(request, pk):
    """商户完成订单（发货/完成服务）"""
    try:
        order = Order.objects.get(pk=pk)
    except Order.DoesNotExist:
        return Response({'error': '订单不存在'}, status=404)

    if order.status not in ('confirmed', 'shipped'):
        return Response({'error': '订单状态不是已确认/已发货'}, status=400)

    from_status = order.status
    order.status = 'delivered'
    order.save(update_fields=['status', 'updated_at'])
    _log_transition(order, request.user, from_status, 'delivered')

    return Response({'message': '订单已完成', 'status': 'delivered'})


@api_view(['PUT'])
@permission_classes([IsAuthenticated])
def order_cancel(request, pk):
    """取消订单"""
    try:
        order = Order.objects.get(pk=pk)
    except Order.DoesNotExist:
        return Response({'error': '订单不存在'}, status=404)

    if order.status != 'pending':
        return Response({'error': '只有待处理订单可以取消'}, status=400)

    from_status = order.status
    order.status = 'cancelled'
    order.save(update_fields=['status', 'updated_at'])
    _log_transition(order, request.user, from_status, 'cancelled')

    if order.merchant_id:
        from merchants.models import Merchant
        from django.db.models import F
        Merchant.objects.filter(id=order.merchant_id).update(order_count=F('order_count') - 1)
        Merchant.objects.filter(id=order.merchant_id, order_count__lt=0).update(order_count=0)

    return Response({'message': '订单已取消', 'status': 'cancelled'})


# ========== 支付 ==========

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def payment_list(request):
    """支付列表"""
    qs = Payment.objects.select_related('order').all()
    order_id = request.GET.get('order')
    if order_id:
        qs = qs.filter(order_id=order_id)
    status_filter = request.GET.get('status')
    if status_filter:
        qs = qs.filter(status=status_filter)
    return Response(PaymentSerializer(qs, many=True).data)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def payment_create(request):
    """创建支付记录（确认支付）"""
    serializer = PaymentCreateSerializer(data=request.data)
    if serializer.is_valid():
        payment = serializer.save()
        return Response(PaymentSerializer(payment).data, status=201)
    return Response(serializer.errors, status=400)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def order_payments(request, order_id):
    """订单的支付记录"""
    payments = Payment.objects.filter(order_id=order_id)
    return Response(PaymentSerializer(payments, many=True).data)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def order_pay(request, order_id):
    """订单支付接口"""
    try:
        order = Order.objects.get(id=order_id, user=request.user)
    except Order.DoesNotExist:
        return Response({'message': '订单不存在'}, status=404)

    if order.status != 'pending':
        return Response({'message': '订单状态不允许支付'}, status=400)

    payment_method = request.data.get('payment_method', 'alipay')

    # 微信支付：调用微信支付服务
    if payment_method == 'wechat':
        from .wechat_pay import WechatPayService
        try:
            pay_result = WechatPayService.jsapi_prepay(order)
            return Response({
                'message': '请完成支付',
                'pay_method': pay_result.get('pay_method', 'jsapi'),
                'pay_params': pay_result.get('pay_params'),
                'mweb_url': pay_result.get('mweb_url'),
                'order_id': order.id,
                'debug': pay_result.get('debug', False),
            })
        except RuntimeError as e:
            return Response({'message': str(e)}, status=500)

    # 其他支付方式：模拟支付成功
    order.status = 'confirmed'
    order.save(update_fields=['status', 'updated_at'])

    Payment.objects.create(
        order=order,
        amount=order.total_amount,
        payment_method=payment_method,
        status='success',
        transaction_id=f'TXN{order.order_number}',
    )

    return Response({'message': '支付成功', 'status': order.status})


# ========== 退款 ==========

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def refund_list(request):
    """退款列表（商户看自己的，用户看自己的）"""
    user = request.user
    qs = Refund.objects.select_related('order', 'merchant').all()

    if not user.is_superuser:
        if hasattr(user, 'owned_merchants') and user.owned_merchants.exists():
            merchant_ids = user.owned_merchants.values_list('id', flat=True)
            qs = qs.filter(merchant_id__in=merchant_ids)
        else:
            qs = qs.filter(order__user=user)

    status_filter = request.GET.get('status')
    if status_filter:
        qs = qs.filter(status=status_filter)

    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    start = (page - 1) * page_size
    end = start + page_size

    total = qs.count()
    refunds = qs[start:end]
    return Response({
        'count': total,
        'page': page,
        'page_size': page_size,
        'results': RefundListSerializer(refunds, many=True).data,
    })


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def refund_detail(request, pk):
    """退款详情"""
    try:
        refund = Refund.objects.select_related('order', 'merchant', 'handled_by').get(pk=pk)
    except Refund.DoesNotExist:
        return Response({'error': '退款不存在'}, status=404)
    return Response(RefundDetailSerializer(refund).data)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def refund_create(request):
    """申请退款（C端用户）"""
    serializer = RefundCreateSerializer(data=request.data)
    if serializer.is_valid():
        order = serializer.validated_data['order']
        # 只有已确认/已发货/已送达的订单可以退款
        if order.status not in ('confirmed', 'shipped', 'delivered'):
            return Response({'error': '当前订单状态不允许退款'}, status=400)
        refund = serializer.save()
        return Response(RefundDetailSerializer(refund).data, status=201)
    return Response(serializer.errors, status=400)


@api_view(['PUT'])
@permission_classes([IsAuthenticated])
def refund_approve(request, pk):
    """批准退款（商户/平台）"""
    try:
        refund = Refund.objects.get(pk=pk)
    except Refund.DoesNotExist:
        return Response({'error': '退款不存在'}, status=404)

    if refund.status != 'pending':
        return Response({'error': '退款已处理'}, status=400)

    refund.status = 'approved'
    refund.handled_at = timezone.now()
    refund.handled_by = request.user
    refund.save(update_fields=['status', 'handled_at', 'handled_by'])

    # 更新订单状态
    refund.order.status = 'refunded'
    refund.order.save(update_fields=['status'])

    return Response({'message': '退款已批准', 'status': 'approved'})


@api_view(['PUT'])
@permission_classes([IsAuthenticated])
def refund_reject(request, pk):
    """拒绝退款（商户/平台）"""
    try:
        refund = Refund.objects.get(pk=pk)
    except Refund.DoesNotExist:
        return Response({'error': '退款不存在'}, status=404)

    if refund.status != 'pending':
        return Response({'error': '退款已处理'}, status=400)

    refund.status = 'rejected'
    refund.handled_at = timezone.now()
    refund.handled_by = request.user
    refund.save(update_fields=['status', 'handled_at', 'handled_by'])

    return Response({'message': '退款已拒绝', 'status': 'rejected'})


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def order_refunds(request, order_id):
    """订单的退款记录"""
    refunds = Refund.objects.filter(order_id=order_id)
    return Response(RefundListSerializer(refunds, many=True).data)


# ========== 兼容旧接口 ==========

@api_view(['PUT', 'PATCH'])
@permission_classes([IsAuthenticated])
def order_update(request, pk):
    try:
        order = Order.objects.get(pk=pk)
    except Order.DoesNotExist:
        return Response({'error': '订单不存在'}, status=404)
    serializer = OrderSerializer(order, data=request.data, partial=True)
    if serializer.is_valid():
        order = serializer.save()
        return Response(serializer.data)
    return Response(serializer.errors, status=400)


@api_view(['DELETE'])
@permission_classes([IsAuthenticated])
def order_delete(request, pk):
    try:
        order = Order.objects.get(pk=pk)
    except Order.DoesNotExist:
        return Response({'error': '订单不存在'}, status=404)
    if order.merchant_id:
        from merchants.models import Merchant
        from django.db.models import F
        Merchant.objects.filter(id=order.merchant_id).update(order_count=F('order_count') - 1)
        Merchant.objects.filter(id=order.merchant_id, order_count__lt=0).update(order_count=0)
    order.delete()
    return Response({'message': '订单已删除'}, status=204)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def order_items(request, order_id):
    try:
        order = Order.objects.get(id=order_id)
    except Order.DoesNotExist:
        return Response({'error': '订单不存在'}, status=404)
    items = order.items.all()
    serializer = OrderItemSerializer(items, many=True)
    return Response(serializer.data)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def order_item_create(request, order_id):
    try:
        order = Order.objects.get(id=order_id)
    except Order.DoesNotExist:
        return Response({'error': '订单不存在'}, status=404)
    serializer = OrderItemSerializer(data=request.data)
    if serializer.is_valid():
        item = serializer.save(order=order)
        return Response(serializer.data, status=201)
    return Response(serializer.errors, status=400)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def order_logs(request, order_id):
    try:
        order = Order.objects.get(id=order_id)
    except Order.DoesNotExist:
        return Response({'error': '订单不存在'}, status=404)
    logs = order.orderlog_set.all()
    serializer = OrderLogSerializer(logs, many=True)
    return Response(serializer.data)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def order_log_create(request, order_id):
    try:
        order = Order.objects.get(id=order_id)
    except Order.DoesNotExist:
        return Response({'error': '订单不存在'}, status=404)
    serializer = OrderLogSerializer(data=request.data)
    if serializer.is_valid():
        log = serializer.save(order=order)
        return Response(serializer.data, status=201)
    return Response(serializer.errors, status=400)
