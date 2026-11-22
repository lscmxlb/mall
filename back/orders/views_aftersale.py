from django.utils import timezone
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.authentication import TokenAuthentication, SessionAuthentication
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from rest_framework.response import Response
from rest_framework import status
from django.db.models import Q
from decimal import Decimal, InvalidOperation
import json

from orders.models import Order, OrderAftersale, OrderAftersaleStatusHistory

MAX_AFTERSALE_IMAGES = 9


def _parse_images(raw):
    """凭证图片统一为 URL 列表；非法格式抛 ValueError。"""
    if raw in (None, ''):
        return []
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except (TypeError, ValueError):
            raw = [item.strip() for item in raw.split(',') if item.strip()]
    if not isinstance(raw, list):
        raise ValueError('凭证图片格式不正确')
    images = [str(item).strip() for item in raw if str(item).strip()]
    if len(images) > MAX_AFTERSALE_IMAGES:
        raise ValueError(f'凭证图片最多 {MAX_AFTERSALE_IMAGES} 张')
    return images


def _order_items(order):
    """订单商品摘要（拆单主单聚合子单商品）。"""
    subs = sorted(order.sub_orders.all(), key=lambda s: s.id)
    items = [item for sub in subs for item in sub.items.all()] if subs else list(order.items.all())
    return [
        {
            'product_name': item.product_name,
            'quantity': item.quantity,
            'unit_price': str(item.unit_price),
        }
        for item in items
    ]


def _record_aftersale_status(aftersale, from_status, to_status, user, reason=''):
    """记录售后状态变更"""
    OrderAftersaleStatusHistory.objects.create(
        aftersale=aftersale,
        from_status=from_status,
        to_status=to_status,
        operator=user,
        reason=reason,
    )


# ========== 售后申请（用户端） ==========

@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def aftersale_apply(request):
    """提交售后申请"""
    user = request.user
    order_id = request.data.get('order_id')
    aftersale_type = request.data.get('type')
    amount = request.data.get('amount')
    reason = request.data.get('reason')

    if not order_id or not aftersale_type or not amount:
        return Response({'error': '请完整填写售后信息'}, status=400)

    valid_types = dict(OrderAftersale.TYPE_CHOICES)
    if aftersale_type not in valid_types:
        return Response({'error': '无效的售后类型'}, status=400)

    try:
        order = Order.objects.get(id=order_id, user=user)
    except Order.DoesNotExist:
        return Response({'error': '订单不存在'}, status=404)

    if order.status not in ('confirmed', 'shipped', 'delivered'):
        return Response({'error': '当前订单状态不允许申请售后'}, status=400)

    try:
        refund_amount = Decimal(str(amount))
    except (InvalidOperation, TypeError, ValueError):
        return Response({'error': '退款金额格式不正确'}, status=400)
    if refund_amount <= 0:
        return Response({'error': '退款金额需大于 0'}, status=400)
    if refund_amount > Decimal(str(order.final_amount)):
        return Response({'error': '退款金额不能超过订单实付金额'}, status=400)

    reason = (reason or '').strip()
    if not reason:
        return Response({'error': '请填写申请原因'}, status=400)

    # 检查是否已有进行中的售后
    existing = OrderAftersale.objects.filter(order=order, status__in=['pending', 'waiting_return', 'reviewing']).exists()
    if existing:
        return Response({'error': '该订单已有进行中的售后申请'}, status=400)

    try:
        images = _parse_images(request.data.get('images', []))
    except ValueError as exc:
        return Response({'error': str(exc)}, status=400)

    aftersale = OrderAftersale.objects.create(
        order=order,
        user=user,
        type=aftersale_type,
        amount=refund_amount,
        reason=reason,
        images=json.dumps(images, ensure_ascii=False),
        status='pending',
    )
    _record_aftersale_status(aftersale, '', 'pending', user, '用户提交售后申请')

    return Response({
        'message': '售后申请已提交',
        'id': aftersale.id,
        'status': aftersale.status,
    }, status=201)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def aftersale_list(request):
    """售后列表"""
    user = request.user
    qs = OrderAftersale.objects.select_related('order', 'user').all()

    if not user.is_superuser and not user.is_staff:
        qs = qs.filter(user=user)

    status_filter = request.GET.get('status')
    if status_filter:
        qs = qs.filter(status=status_filter)

    type_filter = request.GET.get('type')
    if type_filter:
        qs = qs.filter(type=type_filter)

    search = request.GET.get('search')
    if search:
        qs = qs.filter(Q(order__order_number__icontains=search) | Q(reason__icontains=search))

    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    start = (page - 1) * page_size
    end = start + page_size

    total = qs.count()
    items = qs[start:end]

    data = []
    for item in items:
        data.append({
            'id': item.id,
            'order_id': item.order.id,
            'order_number': item.order.order_number,
            'order_status': item.order.status,
            'final_amount': str(item.order.final_amount),
            'user': item.user.username,
            'user_name': getattr(item.user, 'name', item.user.username),
            'type': item.type,
            'type_display': item.get_type_display(),
            'amount': str(item.amount),
            'reason': item.reason,
            'status': item.status,
            'status_display': item.get_status_display(),
            'can_cancel': item.status == 'pending',
            'created_at': item.created_at.strftime('%Y-%m-%d %H:%M:%S'),
        })

    return Response({
        'count': total,
        'page': page,
        'page_size': page_size,
        'results': data,
    })


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def aftersale_detail(request, pk):
    """售后详情"""
    user = request.user
    try:
        aftersale = OrderAftersale.objects.select_related('order', 'user').get(id=pk)
    except OrderAftersale.DoesNotExist:
        return Response({'error': '售后申请不存在'}, status=404)

    if not user.is_superuser and not user.is_staff and aftersale.user != user:
        return Response({'error': '无权查看'}, status=403)

    status_histories = OrderAftersaleStatusHistory.objects.filter(aftersale=aftersale).select_related('operator')
    try:
        images = _parse_images(aftersale.images)
    except ValueError:
        images = []

    return Response({
        'id': aftersale.id,
        'order': {
            'id': aftersale.order.id,
            'order_number': aftersale.order.order_number,
            'status': aftersale.order.status,
            'status_display': aftersale.order.get_status_display(),
            'final_amount': str(aftersale.order.final_amount),
            'created_at': aftersale.order.created_at.strftime('%Y-%m-%d %H:%M:%S'),
            'items': _order_items(aftersale.order),
        },
        'user': aftersale.user.username,
        'user_name': getattr(aftersale.user, 'name', aftersale.user.username),
        'type': aftersale.type,
        'type_display': aftersale.get_type_display(),
        'amount': str(aftersale.amount),
        'reason': aftersale.reason,
        'images': images,
        'status': aftersale.status,
        'status_display': aftersale.get_status_display(),
        'refund_method': aftersale.refund_method,
        'refund_method_text': aftersale.refund_method_text,
        'can_cancel': aftersale.status == 'pending',
        'handled_by': aftersale.handled_by.username if aftersale.handled_by else None,
        'handled_at': aftersale.handled_at.strftime('%Y-%m-%d %H:%M:%S') if aftersale.handled_at else None,
        'created_at': aftersale.created_at.strftime('%Y-%m-%d %H:%M:%S'),
        'updated_at': aftersale.updated_at.strftime('%Y-%m-%d %H:%M:%S'),
        'status_history': [
            {
                'from_status': h.from_status,
                'to_status': h.to_status,
                'operator': h.operator.username if h.operator else '系统',
                'reason': h.reason,
                'created_at': h.created_at.strftime('%Y-%m-%d %H:%M:%S'),
            }
            for h in status_histories
        ],
    })


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def aftersale_cancel(request):
    """用户取消售后申请"""
    user = request.user
    aftersale_id = request.data.get('aftersale_id')

    try:
        aftersale = OrderAftersale.objects.get(id=aftersale_id, user=user)
    except OrderAftersale.DoesNotExist:
        return Response({'error': '售后申请不存在'}, status=404)

    if aftersale.status != 'pending':
        return Response({'error': '只能取消待审核的售后申请'}, status=400)

    from_status = aftersale.status
    aftersale.status = 'cancelled'
    aftersale.save(update_fields=['status', 'updated_at'])
    _record_aftersale_status(aftersale, from_status, 'cancelled', user, '用户主动取消')

    return Response({'message': '售后申请已取消'})


# ========== 售后审核（管理端） ==========

@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def admin_aftersale_audit(request):
    """管理员审核售后"""
    user = request.user
    aftersale_id = request.data.get('aftersale_id')
    action = request.data.get('action')  # approve / reject
    reason = request.data.get('reason', '')

    try:
        aftersale = OrderAftersale.objects.get(id=aftersale_id)
    except OrderAftersale.DoesNotExist:
        return Response({'error': '售后申请不存在'}, status=404)

    if aftersale.status != 'pending':
        return Response({'error': '只能审核待审核的售后申请'}, status=400)

    from_status = aftersale.status

    if action == 'approve':
        if aftersale.type == 'only_refund':
            to_status = 'completed'
        else:
            to_status = 'waiting_return'
    elif action == 'reject':
        to_status = 'rejected'
    else:
        return Response({'error': '无效操作'}, status=400)

    # 支付插件退款（仅退款批准）：微信/银盛按订单实际支付通道择一；失败则不推进审核状态
    wechat_refund = None
    yspay_refund = None
    if action == 'approve' and to_status == 'completed':
        from service_plugins.protocol import ServicePluginError
        from .payment_gateway import refund_wechat_payment, refund_yspay_payment
        try:
            wechat_refund = refund_wechat_payment(
                aftersale.order, request, reason=f'售后#{aftersale.id}仅退款',
            )
        except ServicePluginError as exc:
            return Response({'error': f'微信退款失败：{exc}'}, status=400)
        if wechat_refund is None:
            try:
                yspay_refund = refund_yspay_payment(
                    aftersale.order, request, reason=f'售后#{aftersale.id}仅退款',
                )
            except ServicePluginError as exc:
                return Response({'error': f'银盛退款失败：{exc}'}, status=400)

    aftersale.status = to_status
    aftersale.handled_at = timezone.now()
    aftersale.handled_by = user
    aftersale.save(update_fields=['status', 'handled_at', 'handled_by'])
    _record_aftersale_status(aftersale, from_status, to_status, user, reason)

    # 仅退款批准即完成：同步订单退款状态（退货退款在确认收货后处理）
    if action == 'approve' and to_status == 'completed':
        from .services import refund_order
        try:
            refund_order(aftersale.order, operator=user, reason=f'售后#{aftersale.id}仅退款完成')
        except ValueError:
            pass

    return Response({
        'message': f'售后申请已{"批准" if action == "approve" else "拒绝"}',
        'status': to_status,
        'wechat_refund': wechat_refund or None,
        'yspay_refund': yspay_refund or None,
    })


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def admin_aftersale_confirm_return(request):
    """管理员确认收到退货"""
    user = request.user
    aftersale_id = request.data.get('aftersale_id')
    reason = request.data.get('reason', '')

    try:
        aftersale = OrderAftersale.objects.get(id=aftersale_id)
    except OrderAftersale.DoesNotExist:
        return Response({'error': '售后申请不存在'}, status=404)

    if aftersale.status != 'waiting_return':
        return Response({'error': '只能确认待退货的售后申请'}, status=400)

    # 支付插件退款（退货退款）：微信/银盛按订单实际支付通道择一；失败则不推进售后状态
    from service_plugins.protocol import ServicePluginError
    from .payment_gateway import refund_wechat_payment, refund_yspay_payment
    try:
        wechat_refund = refund_wechat_payment(
            aftersale.order, request, reason=f'售后#{aftersale.id}退货退款',
        )
    except ServicePluginError as exc:
        return Response({'error': f'微信退款失败：{exc}'}, status=400)
    yspay_refund = None
    if wechat_refund is None:
        try:
            yspay_refund = refund_yspay_payment(
                aftersale.order, request, reason=f'售后#{aftersale.id}退货退款',
            )
        except ServicePluginError as exc:
            return Response({'error': f'银盛退款失败：{exc}'}, status=400)

    from_status = aftersale.status
    aftersale.status = 'completed'
    aftersale.handled_at = timezone.now()
    aftersale.handled_by = user
    aftersale.save(update_fields=['status', 'handled_at', 'handled_by'])
    _record_aftersale_status(aftersale, from_status, 'completed', user, reason)

    # 退货回库（refund_in 流水）+ 订单退款状态
    from .services import refund_order, return_order_stock
    return_order_stock(aftersale.order, operator=user, reason=f'售后#{aftersale.id}退货回库')
    try:
        refund_order(aftersale.order, operator=user, reason=f'售后#{aftersale.id}完成')
    except ValueError:
        aftersale.order.status = 'refunded'
        aftersale.order.save(update_fields=['status', 'updated_at'])

    return Response({
        'message': '退货已确认，售后完成',
        'status': 'completed',
        'wechat_refund': wechat_refund or None,
        'yspay_refund': yspay_refund or None,
    })
