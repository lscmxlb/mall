"""
微信支付相关视图
"""
import json
import logging
from django.utils import timezone
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import csrf_exempt
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import Order, Payment
from .wechat_pay import WechatPayService

logger = logging.getLogger(__name__)


@require_POST
@csrf_exempt
def wechat_notify(request):
    """
    微信支付回调通知
    微信服务器 POST 到此 URL 通知支付结果
    """
    try:
        result = WechatPayService.verify_notify(request)
    except RuntimeError as e:
        logger.error(f'[wechat_notify] 验证失败: {e}')
        return JsonResponse({'code': 'FAIL', 'message': str(e)})
    except Exception as e:
        logger.error(f'[wechat_notify] 异常: {e}', exc_info=True)
        return JsonResponse({'code': 'FAIL', 'message': '服务器异常'})

    out_trade_no = result.get('out_trade_no')
    transaction_id = result.get('transaction_id')
    trade_state = result.get('trade_state')

    logger.info(f'[wechat_notify] out_trade_no={out_trade_no}, '
                f'transaction_id={transaction_id}, trade_state={trade_state}')

    if trade_state != 'SUCCESS':
        logger.warning(f'[wechat_notify] 非成功状态: {trade_state}')
        return JsonResponse({'code': 'SUCCESS', 'message': 'OK'})

    # 查找订单
    try:
        order = Order.objects.get(order_number=out_trade_no)
    except Order.DoesNotExist:
        logger.error(f'[wechat_notify] 订单不存在: {out_trade_no}')
        return JsonResponse({'code': 'FAIL', 'message': '订单不存在'})

    # 更新订单状态
    if order.status == 'pending':
        order.status = 'confirmed'
        order.save(update_fields=['status', 'updated_at'])

    # 创建或更新支付记录
    payment, created = Payment.objects.get_or_create(
        order=order,
        payment_method='wechat',
        defaults={
            'amount': order.final_amount,
            'status': 'success',
            'transaction_id': transaction_id,
            'paid_at': timezone.now(),
        },
    )
    if not created:
        payment.status = 'success'
        payment.transaction_id = transaction_id
        payment.paid_at = timezone.now()
        payment.save()

    logger.info(f'[wechat_notify] 订单 {out_trade_no} 支付成功, payment_id={payment.id}')
    return JsonResponse({'code': 'SUCCESS', 'message': 'OK'})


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

    # 更新订单状态
    order.status = 'confirmed'
    order.save(update_fields=['status', 'updated_at'])

    # 创建支付记录
    payment = Payment.objects.create(
        order=order,
        amount=order.final_amount,
        payment_method='wechat',
        status='success',
        transaction_id=f'WX{order.order_number}',
        paid_at=timezone.now(),
    )

    logger.info(f'[pay_confirm] order={order.order_number}, payment_id={payment.id}')
    return Response({
        'message': '支付成功',
        'status': order.status,
        'payment_id': payment.id,
    })
