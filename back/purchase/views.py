from django.db.models import Q
from rest_framework import status
from rest_framework.authentication import TokenAuthentication, SessionAuthentication
from rest_framework.decorators import api_view, authentication_classes
from rest_framework.response import Response

from common_doc.models import UOM
from partners.models import BusinessPartner
from products.models import Sku
from roles.permissions import require_permission
from warehouse.models import Warehouse

from . import services
from .models import PurchaseOrder
from .serializers import (
    PurchaseOrderListSerializer,
    PurchaseOrderLogSerializer,
    PurchaseOrderSerializer,
    PurchaseOrderWriteSerializer,
    ReceiveSerializer,
)


def _get_order(pk, user):
    """详情入口统一走数据范围：越权等同不存在（404）。"""
    return PurchaseOrder.objects.for_user(user).filter(pk=pk).first()


def _resolve_items(validated_items):
    """把 [{'sku_id','quantity','unit_price','uom_id','qty_entered'}] 解析为服务层入参。"""
    sku_ids = [entry['sku_id'] for entry in validated_items]
    uom_ids = [entry['uom_id'] for entry in validated_items if entry.get('uom_id')]
    skus = {sku.id: sku for sku in Sku.objects.filter(id__in=sku_ids).select_related('product')}
    uoms = {uom.id: uom for uom in UOM.objects.filter(id__in=uom_ids)}
    items = []
    for entry in validated_items:
        sku = skus.get(entry['sku_id'])
        if sku is None:
            return None, Response({'error': f'SKU 不存在：{entry["sku_id"]}'}, status=status.HTTP_400_BAD_REQUEST)
        uom = None
        if entry.get('uom_id'):
            uom = uoms.get(entry['uom_id'])
            if uom is None:
                return None, Response(
                    {'error': f'计量单位不存在：{entry["uom_id"]}'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        items.append({
            'sku': sku, 'quantity': entry.get('quantity'),
            'unit_price': entry['unit_price'],
            'uom': uom, 'qty_entered': entry.get('qty_entered'),
        })
    return items, None


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('purchase:order:view')
def order_list(request):
    """采购单列表：status / partner_id / q（单号、供应商名）筛选。"""
    qs = (
        PurchaseOrder.objects.for_user(request.user)
        .select_related('partner', 'warehouse', 'created_by', 'org', 'department')
        .prefetch_related('items')
    )
    order_status = request.GET.get('status')
    if order_status:
        qs = qs.filter(status=order_status)
    partner_id = request.GET.get('partner_id')
    if partner_id:
        qs = qs.filter(partner_id=partner_id)
    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(Q(code__icontains=q) | Q(partner__name__icontains=q))

    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    start = (page - 1) * page_size
    total = qs.count()
    serializer = PurchaseOrderListSerializer(qs.order_by('-created_at')[start:start + page_size], many=True)
    return Response({'count': total, 'page': page, 'page_size': page_size, 'results': serializer.data})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('purchase:order:create')
def order_create(request):
    """创建采购单（草稿，D20 取号）。"""
    serializer = PurchaseOrderWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data

    if 'partner_id' not in data:
        return Response({'error': '必须指定供应商'}, status=status.HTTP_400_BAD_REQUEST)
    partner = BusinessPartner.objects.filter(pk=data['partner_id']).first()
    if partner is None:
        return Response({'error': '供应商不存在'}, status=status.HTTP_400_BAD_REQUEST)

    items, error = _resolve_items(data.get('items', []))
    if error:
        return error

    warehouse = None
    if data.get('warehouse_id'):
        warehouse = Warehouse.objects.filter(pk=data['warehouse_id']).first()
        if warehouse is None:
            return Response({'error': '仓库不存在'}, status=status.HTTP_400_BAD_REQUEST)

    try:
        order = services.create_order(
            partner=partner, items=items, operator=request.user,
            warehouse=warehouse, order_date=data.get('order_date'),
            expected_date=data.get('expected_date'), note=data.get('note', ''),
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(PurchaseOrderSerializer(order).data, status=status.HTTP_201_CREATED)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('purchase:order:view')
def order_detail(request, pk):
    order = _get_order(pk, request.user)
    if order is None:
        return Response({'error': '采购单不存在'}, status=status.HTTP_404_NOT_FOUND)
    return Response(PurchaseOrderSerializer(order, context={'include_approval': True}).data)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('purchase:order:update')
def order_update(request, pk):
    """编辑采购单（仅草稿）。items 提供时整体替换明细。"""
    order = _get_order(pk, request.user)
    if order is None:
        return Response({'error': '采购单不存在'}, status=status.HTTP_404_NOT_FOUND)

    serializer = PurchaseOrderWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data

    kwargs = {}
    if 'partner_id' in data:
        partner = BusinessPartner.objects.filter(pk=data['partner_id']).first()
        if partner is None:
            return Response({'error': '供应商不存在'}, status=status.HTTP_400_BAD_REQUEST)
        kwargs['partner'] = partner
    if 'warehouse_id' in data:
        warehouse = Warehouse.objects.filter(pk=data['warehouse_id']).first()
        if warehouse is None:
            return Response({'error': '仓库不存在'}, status=status.HTTP_400_BAD_REQUEST)
        kwargs['warehouse'] = warehouse
    for field in ('order_date', 'expected_date', 'note'):
        if field in data:
            kwargs[field] = data[field]
    if 'items' in data:
        items, error = _resolve_items(data['items'])
        if error:
            return error
        kwargs['items'] = items

    try:
        order = services.update_order(order, operator=request.user, **kwargs)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(PurchaseOrderSerializer(order).data)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('purchase:order:delete')
def order_delete(request, pk):
    order = _get_order(pk, request.user)
    if order is None:
        return Response({'error': '采购单不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        services.delete_order(order)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('purchase:order:confirm')
def order_confirm(request, pk):
    """确认采购单：命中审批策略返回 202（待审批，订单保持草稿）；否则直接确认返回 200。"""
    order = _get_order(pk, request.user)
    if order is None:
        return Response({'error': '采购单不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        order = services.confirm_order(order, operator=request.user)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

    from workflow.serializers_approval import ApprovalRecordSerializer
    from workflow.services import pending_approval_for
    record = pending_approval_for(order)
    if record is not None:
        return Response({
            'approval_required': True,
            'order': PurchaseOrderSerializer(order, context={'include_approval': True}).data,
            'approval': ApprovalRecordSerializer(record).data,
        }, status=status.HTTP_202_ACCEPTED)
    return Response(PurchaseOrderSerializer(order).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('purchase:order:receive')
def order_receive(request, pk):
    """收货入库：body {'items': [{'item_id', 'quantity'}]}，写 purchase_in 流水。"""
    order = _get_order(pk, request.user)
    if order is None:
        return Response({'error': '采购单不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = ReceiveSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    try:
        order = services.receive_order(
            order, serializer.validated_data['items'], operator=request.user,
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(PurchaseOrderSerializer(order).data)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('purchase:order:cancel')
def order_cancel(request, pk):
    order = _get_order(pk, request.user)
    if order is None:
        return Response({'error': '采购单不存在'}, status=status.HTTP_404_NOT_FOUND)
    reason = (request.data or {}).get('reason', '') if isinstance(request.data, dict) else ''
    try:
        order = services.cancel_order(order, operator=request.user, reason=reason)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(PurchaseOrderSerializer(order).data)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('purchase:order:view')
def order_logs(request, pk):
    order = _get_order(pk, request.user)
    if order is None:
        return Response({'error': '采购单不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = PurchaseOrderLogSerializer(order.logs.select_related('user'), many=True)
    return Response({'results': serializer.data, 'count': len(serializer.data)})
