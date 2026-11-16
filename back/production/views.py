from decimal import Decimal

from django.db.models import Q
from rest_framework import status
from rest_framework.authentication import TokenAuthentication, SessionAuthentication
from rest_framework.decorators import api_view, authentication_classes
from rest_framework.response import Response

from products.models import Sku
from roles.permissions import require_permission
from warehouse.models import Warehouse

from . import costing, planning, services
from .models import Bom, Demand, Forecast, ProductionOrder, Resource, ResourceAssignment
from .serializers import (
    BomListSerializer,
    BomSerializer,
    BomWriteSerializer,
    DemandListSerializer,
    DemandSerializer,
    DemandWriteSerializer,
    ForecastListSerializer,
    ForecastSerializer,
    ForecastWriteSerializer,
    IssueSerializer,
    ProduceSerializer,
    ProductionCostSerializer,
    ProductionCostWriteSerializer,
    ProductionOrderListSerializer,
    ProductionOrderLogSerializer,
    ProductionOrderSerializer,
    ProductionOrderWriteSerializer,
    ResourceAssignWriteSerializer,
    ResourceAssignmentSerializer,
    ResourceSerializer,
    ResourceWriteSerializer,
)


def _get_bom(pk):
    return Bom.objects.filter(pk=pk).first()


def _resolve_items(validated_items):
    """把 [{'sku_id','quantity','loss_rate'}] 解析为服务层入参 [{sku, quantity, loss_rate}]。"""
    sku_ids = [entry['sku_id'] for entry in validated_items]
    skus = {sku.id: sku for sku in Sku.objects.filter(id__in=sku_ids)}
    items = []
    for entry in validated_items:
        sku = skus.get(entry['sku_id'])
        if sku is None:
            return None, Response({'error': f'SKU 不存在：{entry["sku_id"]}'}, status=status.HTTP_400_BAD_REQUEST)
        items.append({
            'sku': sku,
            'quantity': entry['quantity'],
            'loss_rate': entry.get('loss_rate') or 0,
        })
    return items, None


def _jsonable(value):
    """Decimal → 字符串（JSON 输出保精度）。"""
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, dict):
        return {k: _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    return value


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('production:bom:view')
def bom_list(request):
    """BOM 列表：sku_id / status / q（编号、SKU 编码、商品标题）筛选。"""
    qs = Bom.objects.select_related('sku__product', 'created_by').prefetch_related('items')
    sku_id = request.GET.get('sku_id')
    if sku_id:
        qs = qs.filter(sku_id=sku_id)
    bom_status = request.GET.get('status')
    if bom_status:
        qs = qs.filter(status=bom_status)
    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(
            Q(code__icontains=q) | Q(sku__code__icontains=q) | Q(sku__product__title__icontains=q)
        )

    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    start = (page - 1) * page_size
    total = qs.count()
    serializer = BomListSerializer(qs.order_by('-created_at')[start:start + page_size], many=True)
    return Response({'count': total, 'page': page, 'page_size': page_size, 'results': serializer.data})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('production:bom:create')
def bom_create(request):
    """创建 BOM（草稿，D20 取号，版本按 SKU 自增）。"""
    serializer = BomWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data

    if 'sku_id' not in data:
        return Response({'error': '必须指定目标 SKU'}, status=status.HTTP_400_BAD_REQUEST)
    sku = Sku.objects.filter(pk=data['sku_id']).first()
    if sku is None:
        return Response({'error': 'SKU 不存在'}, status=status.HTTP_400_BAD_REQUEST)

    items, error = _resolve_items(data.get('items', []))
    if error:
        return error

    try:
        bom = services.create_bom(
            sku=sku, items=items, operator=request.user, remark=data.get('remark', ''),
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(BomSerializer(bom).data, status=status.HTTP_201_CREATED)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('production:bom:view')
def bom_detail(request, pk):
    bom = _get_bom(pk)
    if bom is None:
        return Response({'error': 'BOM 不存在'}, status=status.HTTP_404_NOT_FOUND)
    return Response(BomSerializer(bom).data)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('production:bom:update')
def bom_update(request, pk):
    """编辑 BOM（仅草稿）。items 提供时整体替换。"""
    bom = _get_bom(pk)
    if bom is None:
        return Response({'error': 'BOM 不存在'}, status=status.HTTP_404_NOT_FOUND)

    serializer = BomWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data

    items = None
    if 'items' in data:
        items, error = _resolve_items(data['items'])
        if error:
            return error

    try:
        bom = services.update_bom(bom, items=items, remark=data.get('remark'))
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(BomSerializer(bom).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('production:bom:activate')
def bom_activate(request, pk):
    """启用 BOM 版本（同 SKU 旧启用版本自动归档）。"""
    bom = _get_bom(pk)
    if bom is None:
        return Response({'error': 'BOM 不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        bom = services.activate_bom(bom, operator=request.user)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(BomSerializer(bom).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('production:bom:delete')
def bom_delete(request, pk):
    """删除 BOM（仅草稿）。"""
    bom = _get_bom(pk)
    if bom is None:
        return Response({'error': 'BOM 不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        services.delete_bom(bom)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response({'success': True})


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('production:bom:view')
def bom_requirements(request):
    """需求展开预览：sku_id + quantity → 分层需求树 + 外购件汇总。"""
    sku_id = request.GET.get('sku_id')
    quantity = request.GET.get('quantity')
    if not sku_id or quantity in (None, ''):
        return Response({'error': '必须提供 sku_id 与 quantity'}, status=status.HTTP_400_BAD_REQUEST)
    sku = Sku.objects.filter(pk=sku_id).first()
    if sku is None:
        return Response({'error': 'SKU 不存在'}, status=status.HTTP_400_BAD_REQUEST)
    try:
        plan = services.requirement_plan(sku, quantity)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(_jsonable(plan))


# ---------------------------------------------------------------- 生产单

def _get_order(pk, user):
    """详情入口统一走数据范围：越权等同不存在（404）。"""
    return ProductionOrder.objects.for_user(user).filter(pk=pk).first()


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('production:order:view')
def order_list(request):
    """生产单列表：status / sku_id / warehouse_id 筛选，parent_only=1 只看主单，q（单号、SKU 编码、商品标题）。"""
    qs = ProductionOrder.objects.for_user(request.user).select_related(
        'sku__product', 'bom', 'warehouse', 'created_by', 'parent_order', 'org', 'department',
    ).prefetch_related('lines__sku__product')
    order_status = request.GET.get('status')
    if order_status:
        qs = qs.filter(status=order_status)
    sku_id = request.GET.get('sku_id')
    if sku_id:
        qs = qs.filter(sku_id=sku_id)
    warehouse_id = request.GET.get('warehouse_id')
    if warehouse_id:
        qs = qs.filter(warehouse_id=warehouse_id)
    if request.GET.get('parent_only') == '1':
        qs = qs.filter(parent_order__isnull=True)
    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(
            Q(code__icontains=q) | Q(sku__code__icontains=q) | Q(sku__product__title__icontains=q)
        )

    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    start = (page - 1) * page_size
    total = qs.count()
    serializer = ProductionOrderListSerializer(
        qs.order_by('-created_at')[start:start + page_size], many=True,
    )
    return Response({'count': total, 'page': page, 'page_size': page_size, 'results': serializer.data})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('production:order:create')
def order_create(request):
    """创建生产单（草稿，D20 取号；BOM 缺省取 SKU 启用版本）。"""
    serializer = ProductionOrderWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data

    if 'sku_id' not in data:
        return Response({'error': '必须指定产出 SKU'}, status=status.HTTP_400_BAD_REQUEST)
    sku = Sku.objects.filter(pk=data['sku_id']).first()
    if sku is None:
        return Response({'error': 'SKU 不存在'}, status=status.HTTP_400_BAD_REQUEST)
    if 'quantity' not in data:
        return Response({'error': '必须指定计划产量'}, status=status.HTTP_400_BAD_REQUEST)

    bom = None
    if data.get('bom_id'):
        bom = Bom.objects.filter(pk=data['bom_id']).first()
        if bom is None:
            return Response({'error': 'BOM 不存在'}, status=status.HTTP_400_BAD_REQUEST)

    warehouse = None
    if data.get('warehouse_id'):
        warehouse = Warehouse.objects.filter(pk=data['warehouse_id']).first()
        if warehouse is None:
            return Response({'error': '仓库不存在'}, status=status.HTTP_400_BAD_REQUEST)

    try:
        order = services.create_order(
            sku=sku, quantity=data['quantity'], operator=request.user,
            bom=bom, warehouse=warehouse, order_date=data.get('order_date'),
            expected_date=data.get('expected_date'), note=data.get('note', ''),
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(ProductionOrderSerializer(order).data, status=status.HTTP_201_CREATED)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('production:order:view')
def order_detail(request, pk):
    order = _get_order(pk, request.user)
    if order is None:
        return Response({'error': '生产单不存在'}, status=status.HTTP_404_NOT_FOUND)
    return Response(ProductionOrderSerializer(order, context={'include_approval': True}).data)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('production:order:update')
def order_update(request, pk):
    """编辑生产单（仅草稿）。"""
    order = _get_order(pk, request.user)
    if order is None:
        return Response({'error': '生产单不存在'}, status=status.HTTP_404_NOT_FOUND)

    serializer = ProductionOrderWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data

    warehouse = None
    if data.get('warehouse_id'):
        warehouse = Warehouse.objects.filter(pk=data['warehouse_id']).first()
        if warehouse is None:
            return Response({'error': '仓库不存在'}, status=status.HTTP_400_BAD_REQUEST)

    try:
        order = services.update_order(
            order, operator=request.user, quantity=data.get('quantity'),
            warehouse=warehouse, order_date=data.get('order_date'),
            expected_date=data.get('expected_date'), note=data.get('note'),
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(ProductionOrderSerializer(order).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('production:order:confirm')
def order_confirm(request, pk):
    """确认生产单：命中审批策略返回 202（待审批，订单保持草稿）；否则落态返回 200。"""
    order = _get_order(pk, request.user)
    if order is None:
        return Response({'error': '生产单不存在'}, status=status.HTTP_404_NOT_FOUND)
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
            'order': ProductionOrderSerializer(order, context={'include_approval': True}).data,
            'approval': ApprovalRecordSerializer(record).data,
        }, status=status.HTTP_202_ACCEPTED)
    return Response(ProductionOrderSerializer(order).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('production:order:issue')
def order_issue(request, pk):
    """分批领料：实物出库（produce_issue 流水）。"""
    order = _get_order(pk, request.user)
    if order is None:
        return Response({'error': '生产单不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = IssueSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    try:
        order = services.issue_materials(
            order, serializer.validated_data['items'], operator=request.user,
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(ProductionOrderSerializer(order).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('production:order:produce')
def order_produce(request, pk):
    """分批产出：合格品入库（produce_in 流水）+ 废品登记，达标自动结单。"""
    order = _get_order(pk, request.user)
    if order is None:
        return Response({'error': '生产单不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = ProduceSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        order = services.produce_output(
            order, quantity=data['quantity'], waste_quantity=data['waste_quantity'],
            operator=request.user, remark=data.get('remark', ''),
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(ProductionOrderSerializer(order).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('production:order:cancel')
def order_cancel(request, pk):
    """取消生产单（仅 draft/confirmed，连带取消未开始子单）。"""
    order = _get_order(pk, request.user)
    if order is None:
        return Response({'error': '生产单不存在'}, status=status.HTTP_404_NOT_FOUND)
    reason = request.data.get('reason', '') if isinstance(request.data, dict) else ''
    try:
        order = services.cancel_order(order, operator=request.user, reason=reason)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(ProductionOrderSerializer(order).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('production:order:delete')
def order_delete(request, pk):
    """删除生产单（仅草稿）。"""
    order = _get_order(pk, request.user)
    if order is None:
        return Response({'error': '生产单不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        services.delete_order(order)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response({'success': True})


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('production:order:view')
def order_logs(request, pk):
    order = _get_order(pk, request.user)
    if order is None:
        return Response({'error': '生产单不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = ProductionOrderLogSerializer(order.logs.select_related('user'), many=True)
    return Response({'results': serializer.data})


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('production:cost:view')
def order_costs(request, pk):
    """成本汇总：材料明细 + 工费合计 + 总成本 + 单位成本 + 产出/废品。"""
    order = _get_order(pk, request.user)
    if order is None:
        return Response({'error': '生产单不存在'}, status=status.HTTP_404_NOT_FOUND)
    return Response(_jsonable(costing.cost_summary(order)))


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('production:cost:create')
def order_cost_add(request, pk):
    """录入工费费用行（人工/制造费用；完工后成本封账）。"""
    order = _get_order(pk, request.user)
    if order is None:
        return Response({'error': '生产单不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = ProductionCostWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        cost = costing.add_cost_line(
            order, cost_type=data['cost_type'], amount=data['amount'],
            remark=data.get('remark', ''), operator=request.user,
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(ProductionCostSerializer(cost).data, status=status.HTTP_201_CREATED)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('production:cost:delete')
def order_cost_delete(request, pk, cost_id):
    """删除工费费用行（完工后成本封账）。"""
    order = _get_order(pk, request.user)
    if order is None:
        return Response({'error': '生产单不存在'}, status=status.HTTP_404_NOT_FOUND)
    cost = order.cost_lines.filter(pk=cost_id).first()
    if cost is None:
        return Response({'error': '费用行不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        costing.delete_cost_line(order, cost)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response({'success': True})



# ---------------------------------------------------------------- M4-1 生产计划

def _planning_lines(validated_lines, *, with_date=False):
    """把明细入参解析为服务层对象；返回 (lines, error_response)。"""
    sku_ids = [entry['sku_id'] for entry in validated_lines]
    skus = {sku.id: sku for sku in Sku.objects.filter(id__in=sku_ids)}
    lines = []
    for entry in validated_lines:
        sku = skus.get(entry['sku_id'])
        if sku is None:
            return None, Response(
                {'error': f'SKU 不存在：{entry["sku_id"]}'}, status=status.HTTP_400_BAD_REQUEST,
            )
        line = {'sku': sku, 'quantity': entry['quantity'], 'note': entry.get('note') or ''}
        if with_date:
            line['required_date'] = entry.get('required_date')
        lines.append(line)
    return lines, None


def _paginate(request, qs, serializer_class):
    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    start = (page - 1) * page_size
    total = qs.count()
    serializer = serializer_class(qs[start:start + page_size], many=True)
    return Response({
        'count': total, 'page': page, 'page_size': page_size, 'results': serializer.data,
    })


def _resolve_warehouse(warehouse_id):
    if warehouse_id in (None, ''):
        return None, None
    warehouse = Warehouse.objects.filter(pk=warehouse_id).first()
    if warehouse is None:
        return None, Response({'error': '仓库不存在'}, status=status.HTTP_400_BAD_REQUEST)
    return warehouse, None


# ---- 独立需求

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('production:demand:view')
def demand_list(request):
    """独立需求列表：status / q 筛选。"""
    qs = Demand.objects.select_related('warehouse', 'created_by').prefetch_related(
        'lines__sku__product',
    )
    demand_status = request.GET.get('status')
    if demand_status:
        qs = qs.filter(status=demand_status)
    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(
            Q(code__icontains=q) | Q(note__icontains=q)
            | Q(lines__sku__code__icontains=q)
            | Q(lines__sku__product__title__icontains=q)
        ).distinct()
    return _paginate(request, qs.order_by('-created_at'), DemandListSerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('production:demand:create')
def demand_create(request):
    """创建独立需求（草稿，DM 取号）。"""
    serializer = DemandWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    lines, error = _planning_lines(data.get('lines', []), with_date=True)
    if error:
        return error
    warehouse, error = _resolve_warehouse(data.get('warehouse_id'))
    if error:
        return error
    try:
        demand = planning.create_demand(
            lines=lines, demand_date=data.get('demand_date'), warehouse=warehouse,
            operator=request.user, note=data.get('note', ''),
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(DemandSerializer(demand).data, status=status.HTTP_201_CREATED)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('production:demand:view')
def demand_detail(request, pk):
    demand = Demand.objects.filter(pk=pk).first()
    if demand is None:
        return Response({'error': '需求单不存在'}, status=status.HTTP_404_NOT_FOUND)
    return Response(DemandSerializer(demand).data)


@api_view(['PUT', 'PATCH'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('production:demand:update')
def demand_update(request, pk):
    demand = Demand.objects.filter(pk=pk).first()
    if demand is None:
        return Response({'error': '需求单不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = DemandWriteSerializer(data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    lines = None
    if 'lines' in data:
        lines, error = _planning_lines(data.get('lines') or [], with_date=True)
        if error:
            return error
    warehouse = None
    if 'warehouse_id' in data:
        warehouse, error = _resolve_warehouse(data.get('warehouse_id'))
        if error:
            return error
    try:
        demand = planning.update_demand(
            demand, lines=lines, demand_date=data.get('demand_date'),
            warehouse=warehouse, note=data.get('note'),
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(DemandSerializer(demand).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('production:demand:status')
def demand_transition(request, pk, action):
    """需求状态流转：activate / close / cancel。"""
    demand = Demand.objects.filter(pk=pk).first()
    if demand is None:
        return Response({'error': '需求单不存在'}, status=status.HTTP_404_NOT_FOUND)
    handlers = {
        'activate': planning.activate_demand,
        'close': planning.close_demand,
        'cancel': planning.cancel_demand,
    }
    handler = handlers.get(action)
    if handler is None:
        return Response({'error': '未知操作'}, status=status.HTTP_400_BAD_REQUEST)
    try:
        demand = handler(demand)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(DemandSerializer(demand).data)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('production:demand:delete')
def demand_delete(request, pk):
    demand = Demand.objects.filter(pk=pk).first()
    if demand is None:
        return Response({'error': '需求单不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        planning.delete_demand(demand)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response({'success': True})


# ---- 销售预测

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('production:forecast:view')
def forecast_list(request):
    qs = Forecast.objects.select_related('created_by').prefetch_related('lines__sku__product')
    forecast_status = request.GET.get('status')
    if forecast_status:
        qs = qs.filter(status=forecast_status)
    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(
            Q(code__icontains=q) | Q(note__icontains=q)
            | Q(lines__sku__code__icontains=q)
            | Q(lines__sku__product__title__icontains=q)
        ).distinct()
    return _paginate(request, qs.order_by('-created_at'), ForecastListSerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('production:forecast:create')
def forecast_create(request):
    serializer = ForecastWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    lines, error = _planning_lines(data.get('lines', []))
    if error:
        return error
    try:
        forecast = planning.create_forecast(
            lines=lines, period_start=data['period_start'], period_end=data['period_end'],
            operator=request.user, note=data.get('note', ''),
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(ForecastSerializer(forecast).data, status=status.HTTP_201_CREATED)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('production:forecast:view')
def forecast_detail(request, pk):
    forecast = Forecast.objects.filter(pk=pk).first()
    if forecast is None:
        return Response({'error': '预测单不存在'}, status=status.HTTP_404_NOT_FOUND)
    return Response(ForecastSerializer(forecast).data)


@api_view(['PUT', 'PATCH'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('production:forecast:update')
def forecast_update(request, pk):
    forecast = Forecast.objects.filter(pk=pk).first()
    if forecast is None:
        return Response({'error': '预测单不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = ForecastWriteSerializer(data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    lines = None
    if 'lines' in data:
        lines, error = _planning_lines(data.get('lines') or [])
        if error:
            return error
    try:
        forecast = planning.update_forecast(
            forecast, lines=lines, period_start=data.get('period_start'),
            period_end=data.get('period_end'), note=data.get('note'),
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(ForecastSerializer(forecast).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('production:forecast:status')
def forecast_transition(request, pk, action):
    forecast = Forecast.objects.filter(pk=pk).first()
    if forecast is None:
        return Response({'error': '预测单不存在'}, status=status.HTTP_404_NOT_FOUND)
    handlers = {'activate': planning.activate_forecast, 'close': planning.close_forecast}
    handler = handlers.get(action)
    if handler is None:
        return Response({'error': '未知操作'}, status=status.HTTP_400_BAD_REQUEST)
    try:
        forecast = handler(forecast)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(ForecastSerializer(forecast).data)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('production:forecast:delete')
def forecast_delete(request, pk):
    forecast = Forecast.objects.filter(pk=pk).first()
    if forecast is None:
        return Response({'error': '预测单不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        planning.delete_forecast(forecast)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response({'success': True})


# ---- 资源排程

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('production:resource:view')
def resource_list(request):
    qs = Resource.objects.select_related('warehouse')
    resource_type = request.GET.get('resource_type')
    if resource_type:
        qs = qs.filter(resource_type=resource_type)
    active = request.GET.get('is_active')
    if active in ('0', '1'):
        qs = qs.filter(is_active=active == '1')
    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(Q(code__icontains=q) | Q(name__icontains=q))
    return _paginate(request, qs.order_by('code'), ResourceSerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('production:resource:create')
def resource_create(request):
    serializer = ResourceWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    warehouse, error = _resolve_warehouse(data.get('warehouse_id'))
    if error:
        return error
    try:
        resource = planning.create_resource(
            name=data['name'], daily_capacity=data['daily_capacity'],
            resource_type=data.get('resource_type') or 'machine',
            warehouse=warehouse, note=data.get('note', ''),
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(ResourceSerializer(resource).data, status=status.HTTP_201_CREATED)


@api_view(['PUT', 'PATCH'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('production:resource:update')
def resource_update(request, pk):
    resource = Resource.objects.filter(pk=pk).first()
    if resource is None:
        return Response({'error': '资源不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = ResourceWriteSerializer(data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    warehouse = None
    if 'warehouse_id' in data:
        warehouse, error = _resolve_warehouse(data.get('warehouse_id'))
        if error:
            return error
    try:
        resource = planning.update_resource(
            resource, name=data.get('name'), daily_capacity=data.get('daily_capacity'),
            resource_type=data.get('resource_type') or None, warehouse=warehouse,
            is_active=data.get('is_active'), note=data.get('note'),
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(ResourceSerializer(resource).data)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('production:resource:delete')
def resource_delete(request, pk):
    resource = Resource.objects.filter(pk=pk).first()
    if resource is None:
        return Response({'error': '资源不存在'}, status=status.HTTP_404_NOT_FOUND)
    if resource.assignments.exists():
        return Response({'error': '资源仍有排程占用，请先取消排程'}, status=status.HTTP_400_BAD_REQUEST)
    resource.delete()
    return Response({'success': True})


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('production:resource:view')
def resource_schedule(request, pk):
    resource = Resource.objects.filter(pk=pk).first()
    if resource is None:
        return Response({'error': '资源不存在'}, status=status.HTTP_404_NOT_FOUND)
    start_date = request.GET.get('start_date') or None
    end_date = request.GET.get('end_date') or None
    try:
        payload = planning.resource_schedule(resource, start_date=start_date, end_date=end_date)
    except (TypeError, ValueError) as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    data = _jsonable({
        'resource_id': payload['resource_id'],
        'code': payload['code'],
        'name': payload['name'],
        'daily_capacity': payload['daily_capacity'],
        'assignments': ResourceAssignmentSerializer(payload['assignments'], many=True).data,
        'daily_loads': payload['daily_loads'],
    })
    return Response(data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('production:resource:assign')
def resource_assign(request, pk):
    resource = Resource.objects.filter(pk=pk).first()
    if resource is None:
        return Response({'error': '资源不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = ResourceAssignWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    order = ProductionOrder.objects.filter(pk=data['order_id']).first()
    if order is None:
        return Response({'error': '生产单不存在'}, status=status.HTTP_400_BAD_REQUEST)
    try:
        assignment = planning.assign_resource(
            resource=resource, order=order, start_date=data['start_date'],
            end_date=data['end_date'], hours_per_day=data['hours_per_day'],
            operator=request.user, note=data.get('note', ''),
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(
        ResourceAssignmentSerializer(assignment).data, status=status.HTTP_201_CREATED,
    )


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('production:resource:unassign')
def assignment_delete(request, pk):
    assignment = ResourceAssignment.objects.filter(pk=pk).first()
    if assignment is None:
        return Response({'error': '排程不存在'}, status=status.HTTP_404_NOT_FOUND)
    planning.delete_assignment(assignment)
    return Response({'success': True})


# ---- MRP 净需求

def _mrp_payload(request, warehouse_id, horizon):
    warehouse, error = _resolve_warehouse(warehouse_id)
    if error:
        return error
    try:
        payload = planning.run_mrp(warehouse=warehouse, horizon_days=horizon)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(_jsonable(payload))


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('production:mrp:view')
def mrp_view(request):
    """MRP 净需求查看（只读计算，不落库）。"""
    return _mrp_payload(
        request, request.GET.get('warehouse_id'), request.GET.get('horizon_days', 30),
    )


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('production:mrp:run')
def mrp_execute(request):
    """运行 MRP 净需求（计算并返回采购/生产建议）。"""
    return _mrp_payload(
        request, request.data.get('warehouse_id'),
        request.data.get('horizon_days') or 30,
    )


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('production:order:post')
def order_post(request, pk):
    """生产单手动过账（完工后重试/首次过账）。"""
    from accounting.services import AccountingError

    from .posting import post_production

    order = ProductionOrder.objects.filter(pk=pk).first()
    if order is None:
        return Response({'error': '生产单不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        order = post_production(order, operator=request.user)
    except (ValueError, AccountingError) as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(ProductionOrderSerializer(order).data)
