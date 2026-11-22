"""移动 ERP 库存查询与扫码快捷出入库（M5-4）。

PC 端仓储接口以 ``IsAdminUser`` 收口；移动端改按三段式权限键 + 数据范围放行：

- ``GET  /api/mobile/inventory/warehouses/``：可见仓库与库位数量
- ``GET  /api/mobile/inventory/locators/``：仓库下的库位
- ``GET  /api/mobile/inventory/lots/``：SKU 批次（扫码/表单选择用）
- ``GET  /api/mobile/inventory/stock/``：库存明细（仓/库位/批次/SKU/关键字筛选）
- ``GET  /api/mobile/inventory/summary/``：库存概览（数量/锁定/低库存/库存金额）
- ``POST /api/mobile/inventory/inout/``：扫码快捷出入库（创建并可立即完成）

库存写入仍只经 ``warehouse.services_docs`` + ``common_doc.engine``，不在移动端
另开写入口。
"""
from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from django.db import transaction
from django.db.models import F, Q, Sum
from rest_framework import status
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from common_doc.doc_status import DocAction, DocStatus
from common_doc.engine import apply_action
from common_doc.exceptions import DocActionError, InvalidActionError
from products.models import Sku
from roles.services import has_permission

from warehouse import services_docs
from warehouse.models import Cost, InOut, Locator, Lot, Warehouse, WarehouseGoods

INVENTORY_KEYS = (
    'warehouse:warehouse:view',
    'warehouse:inout:view',
    'warehouse:masterdata:view',
    'warehouse:stock_log:view',
    'warehouse:cost:view',
    'warehouse:replenish:view',
)
INOUT_CREATE_KEYS = ('warehouse:inout:create',)
INOUT_COMPLETE_KEYS = ('warehouse:inout:complete',)
# 出入库表单需要选仓/库位/批次，具备建单或完成权限即可读取这些主数据
META_KEYS = INVENTORY_KEYS + INOUT_CREATE_KEYS + INOUT_COMPLETE_KEYS

DOC_STATUS_LABELS = dict(DocStatus.choices)


def _money(value):
    return str(Decimal(value or 0).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))


def _has_any(user, keys):
    if user.is_superuser:
        return True
    return any(has_permission(user, key) for key in keys)


def _denied(message):
    return Response({'detail': message}, status=status.HTTP_403_FORBIDDEN)


def _visible_warehouses(user):
    return Warehouse.objects.for_user(user).filter(is_active=True)


def _page_params(request, default_size=20, max_size=100):
    try:
        page = max(int(request.GET.get('page', 1)), 1)
    except (TypeError, ValueError):
        page = 1
    try:
        page_size = int(request.GET.get('page_size', default_size))
    except (TypeError, ValueError):
        page_size = default_size
    page_size = min(max(page_size, 1), max_size)
    return page, page_size


def _warehouse_payload(warehouse):
    return {
        'id': warehouse.id,
        'code': warehouse.code,
        'name': warehouse.name,
        'type': warehouse.type,
        'is_default': warehouse.is_default,
    }


def _locator_payload(locator):
    return {
        'id': locator.id,
        'code': locator.code,
        'name': locator.name,
        'warehouse_id': locator.warehouse_id,
        'warehouse_code': locator.warehouse.code,
        'is_default': locator.is_default,
    }


def _lot_payload(lot):
    return {
        'id': lot.id,
        'code': lot.code,
        'sku_id': lot.sku_id,
        'sku_code': lot.sku.code,
        'product_title': lot.sku.product.title,
        'expiry_date': lot.expiry_date.isoformat() if lot.expiry_date else None,
        'status': lot.status,
        'status_display': lot.get_status_display(),
    }


def _sku_payload(sku):
    if sku is None:
        return None
    product = sku.product
    image = getattr(product, 'featured_image', None)
    image_url = ''
    if image is not None:
        image_url = getattr(image, 'external_url', '') or getattr(image, 'url', '') or ''
    return {
        'id': sku.id,
        'code': sku.code,
        'barcode': sku.barcode,
        'product_id': product.id,
        'product_title': product.title,
        'image': image_url,
        'track_lot': bool(product.track_lot),
        'track_serial': bool(product.track_serial),
        'uom': getattr(product.uom, 'name', '') if product.uom_id else '',
    }


def _stock_payload(row):
    available = row.quantity - row.locked_quantity
    return {
        'id': row.id,
        'warehouse': _warehouse_payload(row.warehouse),
        'locator': _locator_payload(row.locator),
        'lot': (
            {
                'id': row.lot_id,
                'code': row.lot.code,
                'expiry_date': row.lot.expiry_date.isoformat() if row.lot.expiry_date else None,
            }
            if row.lot_id else None
        ),
        'sku': _sku_payload(row.sku),
        'product_id': row.product_id,
        'product_title': row.product.title,
        'quantity': row.quantity,
        'locked_quantity': row.locked_quantity,
        'available_quantity': available,
        'min_quantity': row.min_quantity,
        'low_stock': bool(row.min_quantity and row.quantity <= row.min_quantity),
        'updated_at': row.updated_at.isoformat() if row.updated_at else None,
    }


# ---------------------------------------------------------------------------
# 基础数据
# ---------------------------------------------------------------------------

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def inventory_warehouses(request):
    """可见仓库列表（库存查询/出入库表单选择用）。"""
    if not _has_any(request.user, META_KEYS):
        return _denied('无库存查询权限')
    qs = _visible_warehouses(request.user)
    keyword = (request.GET.get('q') or '').strip()
    if keyword:
        qs = qs.filter(Q(code__icontains=keyword) | Q(name__icontains=keyword))
    rows = qs.order_by('-is_default', 'id')
    return Response({
        'results': [_warehouse_payload(row) for row in rows],
        'count': len(rows),
    })


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def inventory_locators(request):
    """仓库库位列表；warehouse_id 缺省返回全部可见仓库的库位。"""
    if not _has_any(request.user, META_KEYS):
        return _denied('无库存查询权限')
    qs = Locator.objects.select_related('warehouse').filter(
        is_active=True, warehouse__in=_visible_warehouses(request.user),
    )
    warehouse_id = request.GET.get('warehouse_id')
    if warehouse_id:
        qs = qs.filter(warehouse_id=warehouse_id)
    keyword = (request.GET.get('q') or '').strip()
    if keyword:
        qs = qs.filter(Q(code__icontains=keyword) | Q(name__icontains=keyword))
    rows = qs.order_by('warehouse_id', '-is_default', 'id')[:200]
    return Response({'results': [_locator_payload(row) for row in rows]})


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def inventory_lots(request):
    """SKU 批次列表：扫码/出入库表单选择用。"""
    if not _has_any(request.user, META_KEYS):
        return _denied('无库存查询权限')
    qs = Lot.objects.select_related('sku', 'sku__product')
    sku_id = request.GET.get('sku_id')
    if sku_id:
        qs = qs.filter(sku_id=sku_id)
    keyword = (request.GET.get('q') or '').strip()
    if keyword:
        qs = qs.filter(
            Q(code__icontains=keyword)
            | Q(sku__code__icontains=keyword)
            | Q(sku__product__title__icontains=keyword)
        )
    rows = qs.order_by('-created_at', '-id')[:100]
    return Response({'results': [_lot_payload(row) for row in rows]})


# ---------------------------------------------------------------------------
# 库存查询
# ---------------------------------------------------------------------------

def _stock_queryset(request):
    qs = WarehouseGoods.objects.for_user(request.user).select_related(
        'warehouse', 'locator', 'lot', 'sku', 'sku__product', 'product',
        'sku__product__uom', 'sku__product__featured_image',
    )
    warehouse_id = request.GET.get('warehouse_id')
    if warehouse_id:
        qs = qs.filter(warehouse_id=warehouse_id)
    locator_id = request.GET.get('locator_id')
    if locator_id:
        qs = qs.filter(locator_id=locator_id)
    lot_id = request.GET.get('lot_id')
    if lot_id:
        qs = qs.filter(lot_id=lot_id)
    sku_id = request.GET.get('sku_id')
    if sku_id:
        qs = qs.filter(sku_id=sku_id)
    keyword = (request.GET.get('q') or '').strip()
    if keyword:
        qs = qs.filter(
            Q(sku__code__icontains=keyword)
            | Q(sku__barcode__icontains=keyword)
            | Q(product__title__icontains=keyword)
            | Q(lot__code__icontains=keyword)
        )
    if request.GET.get('only_available') in ('1', 'true'):
        qs = qs.filter(quantity__gt=F('locked_quantity'))
    if request.GET.get('low_stock') in ('1', 'true'):
        qs = qs.filter(min_quantity__gt=0, quantity__lte=F('min_quantity'))
    return qs


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def inventory_stock(request):
    """库存明细：按仓/库位/批次/SKU/关键字筛选，含可用数量与低库存标记。"""
    if not _has_any(request.user, INVENTORY_KEYS):
        return _denied('无库存查询权限')
    qs = _stock_queryset(request)
    page, page_size = _page_params(request, 30)
    start = (page - 1) * page_size
    total = qs.count()
    rows = qs.order_by('warehouse_id', 'sku_id', 'lot_id', 'id')[start:start + page_size]
    return Response({
        'count': total,
        'page': page,
        'page_size': page_size,
        'results': [_stock_payload(row) for row in rows],
    })


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def inventory_summary(request):
    """库存概览：仓库数 / SKU 数 / 在库与锁定数量 / 低库存 / 库存金额。"""
    if not _has_any(request.user, INVENTORY_KEYS):
        return _denied('无库存查询权限')
    goods = WarehouseGoods.objects.for_user(request.user)
    agg = goods.aggregate(
        quantity=Sum('quantity'),
        locked=Sum('locked_quantity'),
    )
    # SQLite/PG 对 distinct 计数的写法不同，直接 count 更稳
    sku_count = goods.exclude(sku__isnull=True).values('sku_id').distinct().count()
    low_stock = goods.filter(
        min_quantity__gt=0, quantity__lte=F('min_quantity'),
    ).count()
    warehouse_count = _visible_warehouses(request.user).count()

    stock_value = None
    if _has_any(request.user, ('warehouse:cost:view',)):
        visible_ids = _visible_warehouses(request.user).values_list('id', flat=True)
        stock_value = _money(
            Cost.objects.filter(warehouse_id__in=list(visible_ids))
            .aggregate(total=Sum('total_value'))['total']
        )

    return Response({
        'warehouse_count': warehouse_count,
        'sku_count': sku_count,
        'total_quantity': agg['quantity'] or 0,
        'locked_quantity': agg['locked'] or 0,
        'available_quantity': (agg['quantity'] or 0) - (agg['locked'] or 0),
        'low_stock_count': low_stock,
        'stock_value': stock_value,
        'stock_value_visible': stock_value is not None,
    })


# ---------------------------------------------------------------------------
# 扫码快捷出入库
# ---------------------------------------------------------------------------

IO_ALIASES = {
    'in': InOut.Type.OTHER_RECEIPT,
    'out': InOut.Type.OTHER_ISSUE,
}


def _as_int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _resolve_sku(row):
    sku_id = _as_int(row.get('sku_id'))
    if sku_id:
        sku = Sku.objects.select_related('product').filter(pk=sku_id).first()
        if sku is None:
            raise ValueError(f'SKU 不存在：{sku_id}')
        return sku
    code = str(row.get('sku_code') or row.get('code') or row.get('barcode') or '').strip()
    if not code:
        raise ValueError('明细行需要 sku_id 或 sku_code/barcode')
    sku = (
        Sku.objects.select_related('product')
        .filter(Q(barcode=code) | Q(code=code))
        .first()
    )
    if sku is None:
        raise ValueError(f'物料不存在：{code}')
    return sku


def _resolve_lines(rows, is_receipt=False):
    if not isinstance(rows, list) or not rows:
        raise ValueError('出入库单至少需要一行明细')
    lines = []
    for index, row in enumerate(rows, start=1):
        if not isinstance(row, dict):
            raise ValueError(f'第 {index} 行格式不正确')
        sku = _resolve_sku(row)
        quantity = _as_int(row.get('quantity'))
        if quantity is None or quantity <= 0:
            raise ValueError(f'第 {index} 行数量必须为正整数')
        lot_id = _as_int(row.get('lot_id'))
        lot_code = str(row.get('lot_code') or '').strip()
        # 移动收货常见场景：批次条码首次入库，按 SKU + 批次号建档
        if not lot_id and lot_code and is_receipt:
            lot, _ = Lot.objects.get_or_create(sku=sku, code=lot_code)
            lot_id = lot.id
        lines.append({
            'sku': sku,
            'quantity': quantity,
            'locator_id': _as_int(row.get('locator_id')),
            'lot_id': lot_id,
            'serial_no': str(row.get('serial_no') or ''),
            'description': str(row.get('description') or ''),
        })
    return lines


def _doc_payload(doc):
    doc.refresh_from_db()
    return {
        'id': doc.id,
        'doc_no': doc.doc_no,
        'io_type': doc.io_type,
        'io_type_display': doc.get_io_type_display(),
        'doc_status': doc.doc_status,
        'doc_status_display': DOC_STATUS_LABELS.get(doc.doc_status, doc.doc_status),
        'doc_date': doc.doc_date.isoformat() if doc.doc_date else None,
        'warehouse': _warehouse_payload(doc.warehouse),
        'total_quantity': doc.total_quantity,
        'line_count': doc.lines.count(),
        'completed_at': doc.completed_at.isoformat() if doc.completed_at else None,
        'pending_approval': doc.doc_status == DocStatus.IN_PROGRESS,
    }


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def inventory_quick_inout(request):
    """扫码快捷出入库：建单后可按 complete 标记立即完成（受审批策略影响）。"""
    if not _has_any(request.user, INOUT_CREATE_KEYS):
        return _denied('无出入库建单权限')
    data = request.data if isinstance(request.data, dict) else {}
    complete = data.get('complete', True)
    if isinstance(complete, str):
        complete = complete.lower() in ('1', 'true', 'yes')
    complete = bool(complete)
    if complete and not _has_any(request.user, INOUT_COMPLETE_KEYS):
        return _denied('无出入库完成权限')

    io_type = str(data.get('io_type') or 'in').strip()
    io_type = IO_ALIASES.get(io_type, io_type)
    if io_type not in dict(InOut.Type.choices):
        return Response({'error': f'未知出入库类型：{io_type}'}, status=status.HTTP_400_BAD_REQUEST)

    warehouse = _visible_warehouses(request.user).filter(pk=_as_int(data.get('warehouse_id'))).first()
    if warehouse is None:
        return Response({'error': '仓库不存在或无权访问'}, status=status.HTTP_400_BAD_REQUEST)

    doc_date = date.today()
    if data.get('doc_date'):
        try:
            doc_date = date.fromisoformat(str(data['doc_date']))
        except ValueError:
            return Response({'error': 'doc_date 日期格式不正确'}, status=status.HTTP_400_BAD_REQUEST)

    partner = None
    partner_id = _as_int(data.get('partner_id'))
    if partner_id:
        from partners.models import BusinessPartner

        partner = BusinessPartner.objects.filter(pk=partner_id).first()
        if partner is None:
            return Response({'error': '往来单位不存在'}, status=status.HTTP_400_BAD_REQUEST)

    try:
        with transaction.atomic():
            doc = services_docs.create_inout(
                io_type=io_type,
                doc_date=doc_date,
                warehouse=warehouse,
                lines=_resolve_lines(
                    data.get('lines'),
                    is_receipt=io_type in InOut.RECEIPT_TYPES,
                ),
                operator=request.user,
                partner=partner,
                source_doc=str(data.get('source_doc') or ''),
                description=str(data.get('description') or ''),
            )
            if complete:
                try:
                    apply_action(doc, DocAction.COMPLETE, operator=request.user)
                except (DocActionError, InvalidActionError, ValueError) as exc:
                    # 未完成即回滚，避免在移动端留下半成品草稿
                    raise ValueError(str(exc)) from exc
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

    return Response(_doc_payload(doc), status=status.HTTP_201_CREATED)
