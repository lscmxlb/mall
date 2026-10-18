"""订单支付确认视图（旧确认式通道调试用）"""
import logging

from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import Order

logger = logging.getLogger(__name__)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def order_pay_confirm(request, order_id):
    """
    前端确认支付完成
    POST /api/orders/<order_id>/pay/confirm/
    """
    try:
        order = Order.objects.get(id=order_id, user=request.user)
    except Order.DoesNotExist:
        return Response({'message': '订单不存在'}, status=404)

    if order.status != 'pending':
        return Response({
            'message': '订单状态不允许支付',
            'status': order.status,
        }, status=400)

    # 确认支付（状态机 + 库存销售出库）
    from .services import pay_order
    try:
        payment = pay_order(
            order, payment_method='wechat',
            transaction_id=f'WX{order.order_number}',
            operator=request.user,
        )
    except ValueError as e:
        return Response({'message': str(e)}, status=400)

    logger.info(f'[pay_confirm] order={order.order_number}, payment_id={payment.id}')
    return Response({
        'message': '支付成功',
        'status': order.status,
        'payment_id': payment.id,
    })
