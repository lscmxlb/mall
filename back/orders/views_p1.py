from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.authentication import TokenAuthentication, SessionAuthentication
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from rest_framework.response import Response
from .models import MallOrder, PayRequestLog


# === Order Detail Snapshot（P1-4 起数据源为 OrderItem 快照） ===

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def order_detail_list(request, order_id):
    """订单详情快照列表（OrderItem：SKU 快照口径）"""
    try:
        order = request.user.orders.get(id=order_id)
    except Exception:
        return Response({'error': '订单不存在'}, status=404)
    qs = order.items.select_related('product', 'sku').all()
    data = []
    for d in qs:
        data.append({
            'id': d.id,
            'product_id': d.product_id,
            'product_name': d.product_name,
            'product_image': d.product_image,
            'sku_id': d.sku_id,
            'sku_code': d.sku_code,
            'specs_snapshot': d.specs_snapshot,
            'unit_price': str(d.unit_price),
            'quantity': d.quantity,
            'subtotal': str(d.total_price),
        })
    return Response({'results': data})


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def order_address_detail(request, order_id):
    """订单收货信息快照（商城渠道扩展表 MallOrder）"""
    try:
        order = request.user.orders.get(id=order_id)
    except Exception:
        return Response({'error': '订单不存在'}, status=404)
    try:
        addr = MallOrder.objects.get(order=order)
    except MallOrder.DoesNotExist:
        return Response({'error': '地址快照不存在'}, status=404)
    return Response({
        'name': addr.receiver_name,
        'phone': addr.receiver_phone,
        'province': addr.province,
        'city': addr.city,
        'district': addr.district,
        'detail': addr.detail,
        'postal_code': addr.postal_code,
    })


# === Inventory Log（P1-3 起数据源切换为 warehouse.StockMovement 流水账） ===

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def inventory_log_list(request):
    """库存流水列表（兼容旧路由，数据源 StockMovement）"""
    from warehouse.models import StockMovement
    qs = StockMovement.objects.select_related('sku', 'sku__product', 'warehouse')
    product_id = request.GET.get('product_id')
    biz_type = request.GET.get('biz_type') or request.GET.get('change_type')
    if product_id:
        qs = qs.filter(sku__product_id=product_id)
    if biz_type:
        qs = qs.filter(biz_type=biz_type)

    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    start = (page - 1) * page_size
    end = start + page_size

    total = qs.count()
    data = []
    for mv in qs[start:end]:
        data.append({
            'id': mv.id,
            'product_name': mv.sku.product.title,
            'sku_display': str(mv.sku),
            'sku_code': mv.sku.code,
            'warehouse_name': mv.warehouse.name,
            'biz_type': mv.biz_type,
            'biz_type_display': mv.get_biz_type_display(),
            'quantity': mv.quantity,
            'locked_quantity': mv.locked_quantity,
            'before_quantity': mv.before_quantity,
            'after_quantity': mv.after_quantity,
            'before_locked': mv.before_locked,
            'after_locked': mv.after_locked,
            'biz_ref': mv.biz_ref,
            'remark': mv.remark,
            'created_at': mv.created_at.strftime('%Y-%m-%d %H:%M:%S'),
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
