from decimal import Decimal

from django.db import transaction
from django.utils.dateparse import parse_date
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.authentication import TokenAuthentication, SessionAuthentication
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response
from roles.services import user_org_id

from common_doc.engine import apply_action
from common_doc.exceptions import DocActionError, InvalidActionError
from partners.models import BusinessPartner
from products.models import Sku

from . import services_docs
from .models import (
    AttributeSet, AttributeSetInstance, Cost, CostDetail, CostElement, CostQueue, CostType,
    InOut, InOutConfirm, Inventory, Lot, Locator, Movement, MovementConfirm, Replenish,
    ReplenishSuggestion, StockMovement, Warehouse, WarehouseAcct, WarehouseGoods,
)
from .serializers import (
    AttributeSetInstanceSerializer, AttributeSetSerializer, CostDetailSerializer,
    CostElementSerializer, CostQueueSerializer, CostSerializer, CostTypeSerializer,
    InOutConfirmSerializer, InOutSerializer, InventorySerializer, LocatorSerializer,
    LotSerializer, MovementConfirmSerializer, MovementSerializer, ReplenishSerializer,
    ReplenishSuggestionSerializer, StockMovementSerializer, WarehouseAcctSerializer,
    WarehouseGoodsSerializer, WarehouseSerializer,
)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def warehouse_list(request):
    """仓库列表"""
    qs = Warehouse.objects.for_user(request.user)
    is_active = request.GET.get('is_active')
    if is_active is not None:
        qs = qs.filter(is_active=is_active.lower() == 'true')
    serializer = WarehouseSerializer(qs.order_by('-is_default', 'id'), many=True)
    return Response({'results': serializer.data, 'count': qs.count()})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def warehouse_create(request):
    """创建仓库"""
    serializer = WarehouseSerializer(data=request.data)
    if serializer.is_valid():
        serializer.save(org_id=user_org_id(request.user))
        return Response(serializer.data, status=201)
    return Response(serializer.errors, status=400)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def warehouse_update(request, pk):
    """更新仓库"""
    try:
        warehouse = Warehouse.objects.for_user(request.user).get(id=pk)
    except Warehouse.DoesNotExist:
        return Response({'error': '仓库不存在'}, status=404)
    serializer = WarehouseSerializer(warehouse, data=request.data, partial=True)
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data)
    return Response(serializer.errors, status=400)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def warehouse_goods_list(request):
    """仓库商品列表"""
    qs = WarehouseGoods.objects.for_user(request.user).select_related('warehouse', 'product', 'sku')
    warehouse_id = request.GET.get('warehouse_id')
    product_id = request.GET.get('product_id')
    if warehouse_id:
        qs = qs.filter(warehouse_id=warehouse_id)
    if product_id:
        qs = qs.filter(product_id=product_id)

    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    start = (page - 1) * page_size
    end = start + page_size

    total = qs.count()
    serializer = WarehouseGoodsSerializer(qs.order_by('id')[start:end], many=True)
    return Response({'count': total, 'page': page, 'page_size': page_size, 'results': serializer.data})


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def warehouse_goods_update(request, pk):
    """更新仓库商品（仅 min_quantity/location；数量与锁定为流水缓存，禁直改）"""
    try:
        wg = WarehouseGoods.objects.for_user(request.user).get(id=pk)
    except WarehouseGoods.DoesNotExist:
        return Response({'error': '记录不存在'}, status=404)
    if 'quantity' in request.data or 'locked_quantity' in request.data:
        return Response({'error': '数量/锁定字段禁直改，请使用调整接口 goods/<id>/adjust/'}, status=400)
    serializer = WarehouseGoodsSerializer(wg, data=request.data, partial=True)
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data)
    return Response(serializer.errors, status=400)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def warehouse_goods_adjust(request):
    """库存手动调整：sku_id + warehouse_id + change_quantity（增量，可为负），经流水写入口落账。"""
    from products.models import Sku
    from .services import record_movement, stock_summary

    sku = Sku.objects.filter(id=request.data.get('sku_id')).first()
    if sku is None:
        return Response({'error': 'SKU 不存在'}, status=404)
    warehouse = Warehouse.objects.for_user(request.user).filter(id=request.data.get('warehouse_id')).first()
    if warehouse is None:
        return Response({'error': '仓库不存在'}, status=404)

    try:
        change_quantity = int(request.data.get('change_quantity'))
    except (TypeError, ValueError):
        return Response({'error': 'change_quantity 必须为整数'}, status=400)
    if change_quantity == 0:
        return Response({'error': 'change_quantity 不能为 0'}, status=400)

    locator = None
    locator_id = request.data.get('locator_id')
    if locator_id:
        locator = Locator.objects.filter(id=locator_id, warehouse=warehouse).first()
        if locator is None:
            return Response({'error': '库位不存在或不属于该仓库'}, status=404)
    lot = None
    lot_id = request.data.get('lot_id')
    if lot_id:
        lot = Lot.objects.filter(id=lot_id, sku=sku).first()
        if lot is None:
            return Response({'error': '批次不存在或不属于该 SKU'}, status=404)

    try:
        movement = record_movement(
            sku=sku, warehouse=warehouse, biz_type='adjust',
            quantity=change_quantity, operator=request.user,
            remark=request.data.get('remark', ''),
            locator=locator, lot=lot,
        )
    except ValueError as e:
        return Response({'error': str(e)}, status=400)

    quantity, locked = stock_summary(sku, warehouse)
    return Response({
        'movement_id': movement.id,
        'quantity': quantity,
        'locked_quantity': locked,
        'change_quantity': change_quantity,
    })


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def stock_movement_list(request):
    """库存流水列表（按 SKU/商品/仓库/业务类型/来源单据筛选）"""
    qs = StockMovement.objects.for_user(request.user).select_related('sku', 'sku__product', 'warehouse')
    sku_id = request.GET.get('sku_id')
    product_id = request.GET.get('product_id')
    warehouse_id = request.GET.get('warehouse_id')
    biz_type = request.GET.get('biz_type')
    biz_ref = request.GET.get('biz_ref')
    if sku_id:
        qs = qs.filter(sku_id=sku_id)
    if product_id:
        qs = qs.filter(sku__product_id=product_id)
    if warehouse_id:
        qs = qs.filter(warehouse_id=warehouse_id)
    if biz_type:
        qs = qs.filter(biz_type=biz_type)
    if biz_ref:
        qs = qs.filter(biz_ref=biz_ref)

    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    start = (page - 1) * page_size
    end = start + page_size

    total = qs.count()
    serializer = StockMovementSerializer(qs[start:end], many=True)
    return Response({'count': total, 'page': page, 'page_size': page_size, 'results': serializer.data})


# ---------------------------------------------------------------------------
# M2-2 库存单据：出入库 / 盘点 / 调拨
# ---------------------------------------------------------------------------

def _paged(qs, request, serializer_cls):
    page = max(int(request.GET.get('page', 1)), 1)
    page_size = min(max(int(request.GET.get('page_size', 20)), 1), 200)
    start = (page - 1) * page_size
    total = qs.count()
    data = serializer_cls(qs[start:start + page_size], many=True).data
    return Response({'count': total, 'page': page, 'page_size': page_size, 'results': data})


def _date(value):
    from django.utils import timezone

    if not value:
        return timezone.localdate()
    parsed = parse_date(str(value)[:10])
    if parsed is None:
        raise ValueError(f'日期格式错误：{value}')
    return parsed


def _warehouse_or_error(user, warehouse_id):
    warehouse = Warehouse.objects.for_user(user).filter(pk=warehouse_id).first()
    if warehouse is None:
        raise ValueError(f'仓库不存在：{warehouse_id}')
    return warehouse


def _sku_or_error(sku_id):
    sku = Sku.objects.select_related('product').filter(pk=sku_id).first()
    if sku is None:
        raise ValueError(f'SKU 不存在：{sku_id}')
    return sku


def _decimal(value):
    if value in (None, ''):
        return None
    return Decimal(str(value))


def _resolve_lines(rows, *, with_cost=True):
    if not isinstance(rows, list) or not rows:
        raise ValueError('至少需要一行明细')
    resolved = []
    for row in rows:
        sku = _sku_or_error(row.get('sku_id'))
        quantity = row.get('quantity')
        try:
            quantity = int(quantity)
        except (TypeError, ValueError):
            raise ValueError('明细数量必须为整数')
        entry = {
            'sku': sku, 'quantity': quantity,
            'locator_id': row.get('locator_id') or None,
            'lot_id': row.get('lot_id') or None,
            'attribute_instance': None,
            'serial_no': row.get('serial_no', '') or '',
        }
        if row.get('attribute_instance_id'):
            instance = AttributeSetInstance.objects.filter(
                pk=row['attribute_instance_id']).first()
            if instance is None:
                raise ValueError(f'属性集实例不存在：{row["attribute_instance_id"]}')
            entry['attribute_instance'] = instance
        if with_cost:
            entry['unit_cost'] = _decimal(row.get('unit_cost'))
            entry['description'] = row.get('description', '') or ''
        resolved.append(entry)
    return resolved


def _partner_or_none(partner_id):
    if not partner_id:
        return None
    return BusinessPartner.objects.filter(pk=partner_id).first()


def _do_action(request, doc, action):
    try:
        apply_action(doc, action, operator=request.user)
    except (DocActionError, InvalidActionError, ValueError) as exc:
        return Response({'error': str(exc)}, status=400)
    doc.refresh_from_db()
    return None


def _inout_qs(user):
    return InOut.objects.for_user(user).select_related('warehouse', 'partner')


def _inventory_qs(user):
    return Inventory.objects.for_user(user).select_related('warehouse')


def _movement_qs(user):
    return Movement.objects.for_user(user).select_related('from_warehouse', 'to_warehouse')


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def inout_list(request):
    qs = _inout_qs(request.user).prefetch_related('lines')
    for key in ('io_type', 'doc_status', 'warehouse_id'):
        value = request.GET.get(key)
        if value:
            qs = qs.filter(**{key: value})
    doc_no = request.GET.get('doc_no')
    if doc_no:
        qs = qs.filter(doc_no__icontains=doc_no)
    return _paged(qs.order_by('-doc_date', '-id'), request, InOutSerializer)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def inout_detail(request, pk):
    doc = _inout_qs(request.user).prefetch_related('lines').filter(pk=pk).first()
    if doc is None:
        return Response({'error': '单据不存在'}, status=404)
    return Response(InOutSerializer(doc).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def inout_create(request):
    try:
        warehouse = _warehouse_or_error(request.user, request.data.get('warehouse_id'))
        doc = services_docs.create_inout(
            io_type=request.data.get('io_type'),
            doc_date=_date(request.data.get('doc_date')),
            warehouse=warehouse,
            lines=_resolve_lines(request.data.get('lines')),
            operator=request.user,
            partner=_partner_or_none(request.data.get('partner_id')),
            source_doc=request.data.get('source_doc', '') or '',
            description=request.data.get('description', '') or '',
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=400)
    doc.refresh_from_db()
    return Response(InOutSerializer(doc).data, status=201)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def inout_update(request, pk):
    doc = _inout_qs(request.user).filter(pk=pk).first()
    if doc is None:
        return Response({'error': '单据不存在'}, status=404)
    try:
        lines = None
        if 'lines' in request.data:
            lines = _resolve_lines(request.data.get('lines'))
        doc = services_docs.update_inout(
            doc, lines=lines,
            doc_date=_date(request.data['doc_date']) if request.data.get('doc_date') else None,
            partner=_partner_or_none(request.data['partner_id']) if 'partner_id' in request.data else None,
            description=request.data.get('description'),
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=400)
    return Response(InOutSerializer(doc).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def inout_complete(request, pk):
    doc = _inout_qs(request.user).filter(pk=pk).first()
    if doc is None:
        return Response({'error': '单据不存在'}, status=404)
    error = _do_action(request, doc, 'complete')
    if error:
        return error
    return Response(InOutSerializer(doc).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def inout_action(request, pk, action):
    if action not in ('void', 'reverse', 'close', 'reactivate', 'prepare'):
        return Response({'error': f'不支持的动作：{action}'}, status=400)
    doc = _inout_qs(request.user).filter(pk=pk).first()
    if doc is None:
        return Response({'error': '单据不存在'}, status=404)
    error = _do_action(request, doc, action)
    if error:
        return error
    return Response(InOutSerializer(doc).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def inout_confirm_create(request, pk):
    doc = _inout_qs(request.user).filter(pk=pk).first()
    if doc is None:
        return Response({'error': '单据不存在'}, status=404)
    try:
        confirm = services_docs.create_inout_confirm(
            inout=doc, doc_date=_date(request.data.get('doc_date')),
            lines=request.data.get('lines') or [], operator=request.user,
            description=request.data.get('description', '') or '',
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=400)
    return Response(InOutConfirmSerializer(confirm).data, status=201)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def inout_confirm_list(request):
    qs = InOutConfirm.objects.for_user(request.user).select_related('inout').prefetch_related('lines')
    inout_id = request.GET.get('inout_id')
    if inout_id:
        qs = qs.filter(inout_id=inout_id)
    return _paged(qs.order_by('-doc_date', '-id'), request, InOutConfirmSerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def inout_confirm_complete(request, pk):
    doc = InOutConfirm.objects.for_user(request.user).filter(pk=pk).first()
    if doc is None:
        return Response({'error': '确认单不存在'}, status=404)
    error = _do_action(request, doc, 'complete')
    if error:
        return error
    return Response(InOutConfirmSerializer(doc).data)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def inventory_list(request):
    qs = _inventory_qs(request.user).prefetch_related('lines')
    for key in ('doc_status', 'warehouse_id'):
        value = request.GET.get(key)
        if value:
            qs = qs.filter(**{key: value})
    return _paged(qs.order_by('-doc_date', '-id'), request, InventorySerializer)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def inventory_detail(request, pk):
    doc = _inventory_qs(request.user).prefetch_related('lines').filter(pk=pk).first()
    if doc is None:
        return Response({'error': '盘点单不存在'}, status=404)
    return Response(InventorySerializer(doc).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def inventory_create(request):
    try:
        warehouse = _warehouse_or_error(request.user, request.data.get('warehouse_id'))
        rows = request.data.get('lines') or []
        lines = _resolve_lines(rows, with_cost=False)
        count_map = {row.get('sku_id'): row.get('counted_quantity', 0) for row in rows}
        for line in lines:
            line['counted_quantity'] = count_map.get(line['sku'].id, 0)
            line['book_quantity'] = None
            line['unit_cost'] = None
        doc = services_docs.create_inventory(
            doc_date=_date(request.data.get('doc_date')), warehouse=warehouse,
            lines=lines, operator=request.user,
            description=request.data.get('description', '') or '',
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=400)
    return Response(InventorySerializer(doc).data, status=201)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def inventory_update_lines(request, pk):
    """草稿盘点单录入实盘数量：[{line_id, counted_quantity}]。"""
    doc = _inventory_qs(request.user).prefetch_related('lines').filter(pk=pk).first()
    if doc is None:
        return Response({'error': '盘点单不存在'}, status=404)
    if doc.doc_status != 'DR':
        return Response({'error': '仅草稿盘点单可以修改实盘数'}, status=400)
    updates = {row.get('line_id'): row.get('counted_quantity') for row in request.data.get('lines', [])}
    with transaction.atomic():
        for line in doc.lines.all():
            if line.id in updates:
                line.counted_quantity = int(updates[line.id] or 0)
                line.save(update_fields=['counted_quantity'])
    return Response(InventorySerializer(doc).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def inventory_complete(request, pk):
    doc = _inventory_qs(request.user).filter(pk=pk).first()
    if doc is None:
        return Response({'error': '盘点单不存在'}, status=404)
    error = _do_action(request, doc, 'complete')
    if error:
        return error
    return Response(InventorySerializer(doc).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def inventory_action(request, pk, action):
    if action not in ('void', 'reverse', 'close', 'reactivate', 'prepare'):
        return Response({'error': f'不支持的动作：{action}'}, status=400)
    doc = _inventory_qs(request.user).filter(pk=pk).first()
    if doc is None:
        return Response({'error': '盘点单不存在'}, status=404)
    error = _do_action(request, doc, action)
    if error:
        return error
    return Response(InventorySerializer(doc).data)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def movement_list(request):
    qs = _movement_qs(request.user).prefetch_related('lines')
    warehouse_id = request.GET.get('warehouse_id')
    if warehouse_id:
        qs = qs.filter(from_warehouse_id=warehouse_id) | qs.filter(to_warehouse_id=warehouse_id)
    if request.GET.get('doc_status'):
        qs = qs.filter(doc_status=request.GET['doc_status'])
    return _paged(qs.order_by('-doc_date', '-id'), request, MovementSerializer)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def movement_detail(request, pk):
    doc = _movement_qs(request.user).prefetch_related('lines').filter(pk=pk).first()
    if doc is None:
        return Response({'error': '调拨单不存在'}, status=404)
    return Response(MovementSerializer(doc).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def movement_create(request):
    try:
        rows = request.data.get('lines') or []
        lines = _resolve_lines(rows, with_cost=False)
        for index, row in enumerate(rows):
            lines[index]['from_locator_id'] = row.get('from_locator_id') or None
            lines[index]['to_locator_id'] = row.get('to_locator_id') or None
            lines[index]['unit_cost'] = _decimal(row.get('unit_cost'))
        doc = services_docs.create_movement(
            doc_date=_date(request.data.get('doc_date')),
            from_warehouse=_warehouse_or_error(request.user, request.data.get('from_warehouse_id')),
            to_warehouse=_warehouse_or_error(request.user, request.data.get('to_warehouse_id')),
            lines=lines, operator=request.user,
            description=request.data.get('description', '') or '',
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=400)
    return Response(MovementSerializer(doc).data, status=201)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def movement_complete(request, pk):
    doc = _movement_qs(request.user).filter(pk=pk).first()
    if doc is None:
        return Response({'error': '调拨单不存在'}, status=404)
    error = _do_action(request, doc, 'complete')
    if error:
        return error
    return Response(MovementSerializer(doc).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def movement_action(request, pk, action):
    if action not in ('void', 'reverse', 'close', 'reactivate', 'prepare'):
        return Response({'error': f'不支持的动作：{action}'}, status=400)
    doc = _movement_qs(request.user).filter(pk=pk).first()
    if doc is None:
        return Response({'error': '调拨单不存在'}, status=404)
    error = _do_action(request, doc, action)
    if error:
        return error
    return Response(MovementSerializer(doc).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def movement_confirm_create(request, pk):
    doc = _movement_qs(request.user).filter(pk=pk).first()
    if doc is None:
        return Response({'error': '调拨单不存在'}, status=404)
    try:
        confirm = services_docs.create_movement_confirm(
            movement=doc, doc_date=_date(request.data.get('doc_date')),
            lines=request.data.get('lines') or [], operator=request.user,
            description=request.data.get('description', '') or '',
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=400)
    return Response(MovementConfirmSerializer(confirm).data, status=201)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def movement_confirm_list(request):
    qs = MovementConfirm.objects.for_user(request.user).select_related('movement').prefetch_related('lines')
    movement_id = request.GET.get('movement_id')
    if movement_id:
        qs = qs.filter(movement_id=movement_id)
    return _paged(qs.order_by('-doc_date', '-id'), request, MovementConfirmSerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def movement_confirm_complete(request, pk):
    doc = MovementConfirm.objects.for_user(request.user).filter(pk=pk).first()
    if doc is None:
        return Response({'error': '确认单不存在'}, status=404)
    error = _do_action(request, doc, 'complete')
    if error:
        return error
    return Response(MovementConfirmSerializer(doc).data)


# ---------------------------------------------------------------------------
# 库位 / 批次 / 属性集 / 成本 / 补货 / 追溯
# ---------------------------------------------------------------------------

@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def locator_list(request):
    if request.method == 'POST':
        warehouse = Warehouse.objects.for_user(request.user).filter(
            pk=request.data.get('warehouse_id')).first()
        if warehouse is None:
            return Response({'error': '仓库不存在'}, status=404)
        payload = request.data.copy()
        payload['warehouse'] = warehouse.pk
        payload.pop('warehouse_id', None)
        serializer = LocatorSerializer(data=payload)
        if serializer.is_valid():
            serializer.save(warehouse=warehouse)
            return Response(serializer.data, status=201)
        return Response(serializer.errors, status=400)
    qs = Locator.objects.select_related('warehouse')
    warehouse_id = request.GET.get('warehouse_id')
    if warehouse_id:
        qs = qs.filter(warehouse_id=warehouse_id)
    return Response({'results': LocatorSerializer(qs.order_by('warehouse_id', 'code'), many=True).data})


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def locator_update(request, pk):
    locator = Locator.objects.filter(pk=pk).first()
    if locator is None:
        return Response({'error': '库位不存在'}, status=404)
    serializer = LocatorSerializer(locator, data=request.data, partial=True)
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data)
    return Response(serializer.errors, status=400)


@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def lot_list(request):
    if request.method == 'POST':
        sku = _sku_or_error(request.data.get('sku_id'))
        payload = request.data.copy()
        payload['sku'] = sku.pk
        payload.pop('sku_id', None)
        serializer = LotSerializer(data=payload)
        if serializer.is_valid():
            serializer.save(sku=sku)
            return Response(serializer.data, status=201)
        return Response(serializer.errors, status=400)
    qs = Lot.objects.select_related('sku', 'sku__product')
    for key in ('sku_id', 'status'):
        value = request.GET.get(key)
        if value:
            qs = qs.filter(**{key: value})
    code = request.GET.get('code')
    if code:
        qs = qs.filter(code__icontains=code)
    return Response({'results': LotSerializer(qs.order_by('-id'), many=True).data})


@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def attribute_set_list(request):
    if request.method == 'POST':
        serializer = AttributeSetSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=201)
        return Response(serializer.errors, status=400)
    qs = AttributeSet.objects.all()
    return Response({'results': AttributeSetSerializer(qs, many=True).data})


@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def attribute_instance_list(request):
    if request.method == 'POST':
        payload = request.data.copy()
        if payload.get('sku_id'):
            payload['sku'] = payload.get('sku_id')
        payload.pop('sku_id', None)
        if payload.get('attribute_set_id'):
            payload['attribute_set'] = payload.get('attribute_set_id')
        payload.pop('attribute_set_id', None)
        serializer = AttributeSetInstanceSerializer(data=payload)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=201)
        return Response(serializer.errors, status=400)
    qs = AttributeSetInstance.objects.select_related('attribute_set', 'sku')
    if request.GET.get('sku_id'):
        qs = qs.filter(sku_id=request.GET['sku_id'])
    if request.GET.get('attribute_set_id'):
        qs = qs.filter(attribute_set_id=request.GET['attribute_set_id'])
    return Response({'results': AttributeSetInstanceSerializer(qs.order_by('-id'), many=True).data})


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def cost_list(request):
    qs = Cost.objects.select_related('warehouse', 'sku', 'sku__product', 'lot')
    if request.GET.get('warehouse_id'):
        qs = qs.filter(warehouse_id=request.GET['warehouse_id'])
    if request.GET.get('sku_id'):
        qs = qs.filter(sku_id=request.GET['sku_id'])
    total_value = sum((row.total_value for row in qs), Decimal('0'))
    response = _paged(qs.order_by('warehouse_id', 'sku_id'), request, CostSerializer)
    response.data['total_value'] = str(total_value)
    response.data['total_quantity'] = str(sum((row.quantity for row in qs), Decimal('0')))
    return response


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def cost_detail_list(request):
    qs = CostDetail.objects.select_related(
        'cost__warehouse', 'cost__sku', 'movement', 'cost_element')
    if request.GET.get('warehouse_id'):
        qs = qs.filter(cost__warehouse_id=request.GET['warehouse_id'])
    if request.GET.get('sku_id'):
        qs = qs.filter(cost__sku_id=request.GET['sku_id'])
    return _paged(qs.order_by('-created_at', '-id'), request, CostDetailSerializer)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def cost_reference(request):
    """成本要素/成本类型/成本队列查询（参考数据）。"""
    return Response({
        'types': CostTypeSerializer(CostType.objects.all(), many=True).data,
        'elements': CostElementSerializer(CostElement.objects.all(), many=True).data,
        'queues': CostQueueSerializer(
            CostQueue.objects.filter(remaining_quantity__gt=0).order_by('created_at'), many=True).data,
    })


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def inventory_valuation(request):
    """库存估值报表：按仓/SKU 汇总成本主档，与 Cost 聚合一致。"""
    qs = Cost.objects.select_related('warehouse', 'sku', 'sku__product', 'lot')
    if request.GET.get('warehouse_id'):
        qs = qs.filter(warehouse_id=request.GET['warehouse_id'])
    rows = list(qs.order_by('warehouse_id', 'sku_id'))
    total = sum((row.total_value for row in rows), Decimal('0'))
    return Response({
        'total_value': str(total),
        'rows': CostSerializer(rows, many=True).data,
    })


@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def replenish_list(request):
    if request.method == 'POST':
        warehouse = _warehouse_or_error(request.user, request.data.get('warehouse_id'))
        sku = _sku_or_error(request.data.get('sku_id'))
        rule, created = Replenish.objects.update_or_create(
            warehouse=warehouse, sku=sku,
            defaults={
                'min_qty': int(request.data.get('min_qty') or 0),
                'max_qty': int(request.data.get('max_qty') or 0),
                'safety_qty': int(request.data.get('safety_qty') or 0),
                'reorder_point': int(request.data.get('reorder_point') or 0),
                'is_active': bool(request.data.get('is_active', True)),
            },
        )
        return Response(ReplenishSerializer(rule).data, status=201 if created else 200)
    qs = Replenish.objects.select_related('warehouse', 'sku', 'sku__product')
    if request.GET.get('warehouse_id'):
        qs = qs.filter(warehouse_id=request.GET['warehouse_id'])
    return Response({'results': ReplenishSerializer(qs.order_by('warehouse_id', 'sku_id'), many=True).data})


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def replenish_delete(request, pk):
    deleted, _ = Replenish.objects.filter(pk=pk).delete()
    if not deleted:
        return Response({'error': '补货规则不存在'}, status=404)
    return Response({'deleted': True})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def replenish_run(request):
    warehouse = None
    if request.data.get('warehouse_id'):
        warehouse = _warehouse_or_error(request.user, request.data.get('warehouse_id'))
    suggestions = services_docs.run_replenish(warehouse=warehouse)
    return Response({
        'count': len(suggestions),
        'results': ReplenishSuggestionSerializer(suggestions, many=True).data,
    })


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def replenish_suggestion_list(request):
    qs = ReplenishSuggestion.objects.select_related('warehouse', 'sku', 'sku__product')
    if request.GET.get('status'):
        qs = qs.filter(status=request.GET['status'])
    if request.GET.get('warehouse_id'):
        qs = qs.filter(warehouse_id=request.GET['warehouse_id'])
    return _paged(qs.order_by('-created_at', '-id'), request, ReplenishSuggestionSerializer)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def replenish_suggestion_update(request, pk):
    suggestion = ReplenishSuggestion.objects.filter(pk=pk).first()
    if suggestion is None:
        return Response({'error': '补货建议不存在'}, status=404)
    status_value = request.data.get('status')
    if status_value not in dict(ReplenishSuggestion.Status.choices):
        return Response({'error': f'未知状态：{status_value}'}, status=400)
    suggestion.status = status_value
    suggestion.save(update_fields=['status', 'updated_at'])
    return Response(ReplenishSuggestionSerializer(suggestion).data)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def trace_lot_view(request, pk):
    lot = Lot.objects.select_related('sku').filter(pk=pk).first()
    if lot is None:
        return Response({'error': '批次不存在'}, status=404)
    result = services_docs.trace_lot(lot)
    return Response({
        'lot': result['lot'],
        'biz_refs': result['biz_refs'],
        'documents': result['documents'],
        'movements': StockMovementSerializer(result['movements'], many=True).data,
    })


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def trace_serial_view(request):
    serial_no = request.GET.get('serial_no', '').strip()
    if not serial_no:
        return Response({'error': '请提供 serial_no'}, status=400)
    movements = services_docs.trace_serial(serial_no)
    return Response({
        'serial_no': serial_no,
        'movements': StockMovementSerializer(movements, many=True).data,
    })


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def trace_document_view(request):
    doc_no = request.GET.get('doc_no', '').strip()
    if not doc_no:
        return Response({'error': '请提供 doc_no'}, status=400)
    doc = (
        InOut.objects.filter(doc_no=doc_no).first()
        or Inventory.objects.filter(doc_no=doc_no).first()
        or Movement.objects.filter(doc_no=doc_no).first()
    )
    if doc is None:
        return Response({'error': '单据不存在'}, status=404)
    result = services_docs.trace_document(doc)
    return Response({
        'doc_no': doc_no,
        'lots': result['lots'],
        'serials': result['serials'],
        'movements': StockMovementSerializer(result['movements'], many=True).data,
    })


@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def warehouse_acct_list(request):
    if request.method == 'POST':
        payload = request.data.copy()
        if payload.get('warehouse_id'):
            payload['warehouse'] = payload.get('warehouse_id')
        payload.pop('warehouse_id', None)
        if payload.get('schema_id'):
            payload['schema'] = payload.get('schema_id')
        payload.pop('schema_id', None)
        if payload.get('account_id'):
            payload['account'] = payload.get('account_id')
        payload.pop('account_id', None)
        serializer = WarehouseAcctSerializer(data=payload)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=201)
        return Response(serializer.errors, status=400)
    qs = WarehouseAcct.objects.select_related('warehouse', 'account', 'schema')
    if request.GET.get('warehouse_id'):
        qs = qs.filter(warehouse_id=request.GET['warehouse_id'])
    return Response({'results': WarehouseAcctSerializer(qs.order_by('warehouse_id', 'key'), many=True).data})
