from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.authentication import TokenAuthentication, SessionAuthentication
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from rest_framework.response import Response
from rest_framework import status
from django.utils import timezone
from orders.models import OrderExpress, OrderTraceSource


# === Order Express ===

@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def order_express_create(request, order_id):
    """录入发货信息"""
    from orders.models import Order
    try:
        order = Order.objects.get(id=order_id)
    except Order.DoesNotExist:
        return Response({'error': '订单不存在'}, status=404)
    try:
        express_info = OrderExpress.objects.get(order=order)
        return Response({'error': '该订单已有发货信息'}, status=400)
    except OrderExpress.DoesNotExist:
        pass
    data = request.data
    if not data.get('tracking_no'):
        return Response({'error': '请提供快递单号'}, status=400)
    express_info = OrderExpress.objects.create(
        order=order,
        express_id=data.get('express_id'),
        tracking_no=data['tracking_no'],
        sender_name=data.get('sender_name', ''),
        sender_phone=data.get('sender_phone', ''),
        shipped_at=timezone.now(),
    )
    return Response({
        'message': '发货信息已录入',
        'tracking_no': express_info.tracking_no,
        'shipped_at': express_info.shipped_at.strftime('%Y-%m-%d %H:%M:%S'),
    }, status=201)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def order_express_detail(request, order_id):
    """查看订单发货信息"""
    from orders.models import Order
    try:
        order = request.user.orders.get(id=order_id)
    except Exception:
        return Response({'error': '订单不存在'}, status=404)
    try:
        express_info = OrderExpress.objects.get(order=order)
    except OrderExpress.DoesNotExist:
        return Response({'error': '暂无发货信息'}, status=404)
    return Response({
        'express_name': express_info.express.name if express_info.express else '',
        'express_code': express_info.express.code if express_info.express else '',
        'tracking_no': express_info.tracking_no,
        'shipped_at': express_info.shipped_at.strftime('%Y-%m-%d %H:%M:%S') if express_info.shipped_at else None,
    })


# === Order Trace Source ===

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def trace_source_list(request):
    """订单溯源列表"""
    qs = OrderTraceSource.objects.select_related('order')
    source_type = request.GET.get('source_type')
    if source_type:
        qs = qs.filter(source_type=source_type)

    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    start = (page - 1) * page_size
    end = start + page_size

    total = qs.count()
    data = []
    for t in qs.order_by('-created_at')[start:end]:
        data.append({
            'id': t.id,
            'order_number': t.order.order_number,
            'source_type': t.source_type,
            'source_type_display': t.get_source_type_display(),
            'source_name': t.source_name,
            'campaign_id': t.campaign_id,
            'utm_source': t.utm_source,
            'utm_medium': t.utm_medium,
            'utm_campaign': t.utm_campaign,
            'created_at': t.created_at.strftime('%Y-%m-%d %H:%M:%S'),
        })
    return Response({'count': total, 'page': page, 'page_size': page_size, 'results': data})
