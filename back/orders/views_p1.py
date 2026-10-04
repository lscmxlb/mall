from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.authentication import TokenAuthentication, SessionAuthentication
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from rest_framework.response import Response
from .models import OrderDetail, OrderAddress, GoodsInventoryLog, PayRequestLog


# === Order Detail Snapshot ===

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def order_detail_list(request, order_id):
    """订单详情快照列表"""
    try:
        order = request.user.orders.get(id=order_id)
    except Exception:
        return Response({'error': '订单不存在'}, status=404)
    qs = OrderDetail.objects.filter(order=order)
    data = []
    for d in qs:
        data.append({
            'id': d.id,
            'product_id': d.product_id,
            'product_name': d.product_name,
            'product_image': d.product_image,
            'sku_info': d.sku_info,
            'unit_price': str(d.unit_price),
            'quantity': d.quantity,
            'subtotal': str(d.subtotal),
        })
    return Response({'results': data})


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def order_address_detail(request, order_id):
    """订单地址快照"""
    try:
        order = request.user.orders.get(id=order_id)
    except Exception:
        return Response({'error': '订单不存在'}, status=404)
    try:
        addr = OrderAddress.objects.get(order=order)
    except OrderAddress.DoesNotExist:
        return Response({'error': '地址快照不存在'}, status=404)
    return Response({
        'name': addr.name,
        'phone': addr.phone,
        'province': addr.province,
        'city': addr.city,
        'district': addr.district,
        'detail': addr.detail,
        'postal_code': addr.postal_code,
    })


# === Inventory Log ===

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def inventory_log_list(request):
    """库存日志列表"""
    qs = GoodsInventoryLog.objects.select_related('product', 'sku', 'warehouse')
    product_id = request.GET.get('product_id')
    change_type = request.GET.get('change_type')
    if product_id:
        qs = qs.filter(product_id=product_id)
    if change_type:
        qs = qs.filter(change_type=change_type)

    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    start = (page - 1) * page_size
    end = start + page_size

    total = qs.count()
    data = []
    for log in qs.order_by('-created_at')[start:end]:
        data.append({
            'id': log.id,
            'product_name': log.product.title,
            'sku_display': str(log.sku) if log.sku else '',
            'warehouse_name': log.warehouse.name if log.warehouse else '',
            'change_type': log.change_type,
            'change_type_display': log.get_change_type_display(),
            'change_quantity': log.change_quantity,
            'before_quantity': log.before_quantity,
            'after_quantity': log.after_quantity,
            'reason': log.reason,
            'created_at': log.created_at.strftime('%Y-%m-%d %H:%M:%S'),
        })
    return Response({'count': total, 'page': page, 'page_size': page_size, 'results': data})


# === Pay Request Log ===

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def pay_request_log_list(request):
    """支付请求日志列表"""
    qs = PayRequestLog.objects.all()
    order_id = request.GET.get('order_id')
    status_filter = request.GET.get('status')
    if order_id:
        qs = qs.filter(order_id=order_id)
    if status_filter:
        qs = qs.filter(status=status_filter)

    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    start = (page - 1) * page_size
    end = start + page_size

    total = qs.count()
    data = []
    for log in qs.order_by('-created_at')[start:end]:
        data.append({
            'id': log.id,
            'order_number': log.order.order_number,
            'request_id': log.request_id,
            'payment_method': log.payment_method,
            'payment_method_display': log.get_payment_method_display(),
            'amount': str(log.amount),
            'status': log.status,
            'status_display': log.get_status_display(),
            'error_msg': log.error_msg,
            'created_at': log.created_at.strftime('%Y-%m-%d %H:%M:%S'),
        })
    return Response({'count': total, 'page': page, 'page_size': page_size, 'results': data})
