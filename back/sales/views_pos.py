"""M3-5 POS 收银 API：终端 / 班次 / 收银 / 小票。"""
from decimal import Decimal

from django.http import HttpResponse
from django.db.models import Q
from rest_framework import status
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.decorators import api_view, authentication_classes
from rest_framework.response import Response

from common_doc.models import Currency
from partners.models import BusinessPartner
from pricing.models import PriceList
from products.models import Sku
from roles.permissions import require_permission
from warehouse.models import Warehouse

from . import pos_gateway, pos_services
from .models import PosKeyLayout, PosOrder, PosPayment, PosShift, PosTerminal
from .serializers_pos import (
    PosCheckoutSerializer,
    PosKeyLayoutSerializer,
    PosKeyLayoutWriteSerializer,
    PosOrderListSerializer,
    PosOrderSerializer,
    PosPaymentSerializer,
    PosShiftCloseSerializer,
    PosShiftOpenSerializer,
    PosShiftSerializer,
    PosTerminalSerializer,
    PosTerminalWriteSerializer,
)


def _client_ip(request):
    forwarded = request.META.get('HTTP_X_FORWARDED_FOR', '')
    if forwarded:
        return forwarded.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR', '') or '127.0.0.1'


def _object(model, pk, label):
    if pk is None:
        return None, None
    obj = model.objects.filter(pk=pk).first()
    if obj is None:
        return None, Response(
            {'error': f'{label}不存在'}, status=status.HTTP_400_BAD_REQUEST,
        )
    return obj, None


def _resolve_terminal_refs(data):
    warehouse, error = _object(Warehouse, data.get('warehouse_id'), '仓库')
    if error:
        return None, error
    price_list, error = _object(PriceList, data.get('price_list_id'), '价目表')
    if error:
        return None, error
    customer, error = _object(BusinessPartner, data.get('customer_id'), '客户')
    if error:
        return None, error
    currency, error = _object(Currency, data.get('currency_id'), '币种')
    if error:
        return None, error
    return {
        'warehouse': warehouse, 'price_list': price_list,
        'customer': customer, 'currency': currency,
    }, None


def _resolve_key_layout(data, *, allow_clear=False):
    """终端键位布局引用：未提交→None（保持原值），null→CLEAR（更新时解绑），id→布局。"""
    if 'key_layout_id' not in data:
        return None, None
    layout_id = data.get('key_layout_id')
    if not layout_id:
        return (pos_services.CLEAR if allow_clear else None), None
    layout = PosKeyLayout.objects.filter(pk=layout_id).first()
    if layout is None:
        return None, Response(
            {'error': f'键位布局不存在：{layout_id}'},
            status=status.HTTP_400_BAD_REQUEST,
        )
    return layout, None


def _get_terminal(pk):
    return PosTerminal.objects.filter(pk=pk).first()


def _get_shift(pk, user):
    return PosShift.objects.for_user(user).filter(pk=pk).first()


def _get_pos_order(pk, user):
    return PosOrder.objects.for_user(user).filter(pk=pk).first()


def _summary_payload(shift):
    data = pos_services.shift_summary(shift)
    return {
        key: (str(value) if isinstance(value, Decimal) else value)
        for key, value in data.items()
    }


def _resolve_sku_lines(validated_lines):
    sku_ids = [row['sku_id'] for row in validated_lines]
    skus = {sku.id: sku for sku in Sku.objects.filter(id__in=sku_ids).select_related('product')}
    lines = []
    for row in validated_lines:
        sku = skus.get(row['sku_id'])
        if sku is None:
            return None, Response(
                {'error': f'SKU 不存在：{row["sku_id"]}'}, status=status.HTTP_400_BAD_REQUEST,
            )
        lines.append({
            'sku': sku,
            'quantity': row['quantity'],
            'unit_price': row.get('unit_price'),
            'discount_percent': row.get('discount_percent'),
            'tax_rate': row.get('tax_rate'),
            'description': row.get('description', ''),
        })
    return lines, None


# ---------------------------------------------------------------------------
# 终端
# ---------------------------------------------------------------------------

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:terminal:view')
def terminal_list(request):
    qs = PosTerminal.objects.select_related('warehouse', 'price_list', 'customer', 'currency')
    is_active = request.GET.get('is_active')
    if is_active in ('true', 'false'):
        qs = qs.filter(is_active=is_active == 'true')
    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(Q(code__icontains=q) | Q(name__icontains=q))
    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    start = (page - 1) * page_size
    total = qs.count()
    serializer = PosTerminalSerializer(qs.order_by('code', 'id')[start:start + page_size], many=True)
    return Response({'count': total, 'page': page, 'page_size': page_size, 'results': serializer.data})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:terminal:create')
def terminal_create(request):
    serializer = PosTerminalWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    refs, error = _resolve_terminal_refs(data)
    if error:
        return error
    key_layout, error = _resolve_key_layout(data)
    if error:
        return error
    try:
        terminal = pos_services.create_terminal(
            name=data['name'], operator=request.user, code=data.get('code', ''),
            is_active=data.get('is_active', True), note=data.get('note', ''),
            key_layout=key_layout, **refs,
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(PosTerminalSerializer(terminal).data, status=status.HTTP_201_CREATED)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:terminal:view')
def terminal_detail(request, pk):
    terminal = _get_terminal(pk)
    if terminal is None:
        return Response({'error': 'POS 终端不存在'}, status=status.HTTP_404_NOT_FOUND)
    return Response(PosTerminalSerializer(terminal).data)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:terminal:update')
def terminal_update(request, pk):
    terminal = _get_terminal(pk)
    if terminal is None:
        return Response({'error': 'POS 终端不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = PosTerminalWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    refs, error = _resolve_terminal_refs(data)
    if error:
        return error
    key_layout, error = _resolve_key_layout(data, allow_clear=True)
    if error:
        return error
    try:
        terminal = pos_services.update_terminal(
            terminal,
            name=data.get('name'),
            code=data.get('code'),
            is_active=data.get('is_active'),
            note=data.get('note'),
            key_layout=key_layout,
            warehouse=refs['warehouse'],
            price_list=refs['price_list'],
            customer=refs['customer'],
            currency=refs['currency'],
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(PosTerminalSerializer(terminal).data)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:terminal:delete')
def terminal_delete(request, pk):
    terminal = _get_terminal(pk)
    if terminal is None:
        return Response({'error': 'POS 终端不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        pos_services.delete_terminal(terminal)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(status=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------------
# 键位布局（对标 C_POSKeyLayout / C_POSKey）
# ---------------------------------------------------------------------------

def _get_key_layout(pk):
    return PosKeyLayout.objects.filter(pk=pk).first()


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:poskey:view')
def key_layout_list(request):
    qs = PosKeyLayout.objects.all()
    is_active = request.GET.get('is_active')
    if is_active in ('true', 'false'):
        qs = qs.filter(is_active=is_active == 'true')
    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(Q(code__icontains=q) | Q(name__icontains=q))
    layouts = qs.order_by('-is_default', 'code', 'id')
    return Response({
        'count': layouts.count(),
        'results': PosKeyLayoutSerializer(layouts, many=True).data,
    })


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:poskey:manage')
def key_layout_create(request):
    serializer = PosKeyLayoutWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        layout = pos_services.create_key_layout(
            name=data['name'], columns=data.get('columns', 5),
            is_default=data.get('is_default', False),
            is_active=data.get('is_active', True),
            note=data.get('note', ''), keys=data.get('keys'),
            operator=request.user,
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(
        PosKeyLayoutSerializer(layout).data, status=status.HTTP_201_CREATED,
    )


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:poskey:view')
def key_layout_detail(request, pk):
    layout = _get_key_layout(pk)
    if layout is None:
        return Response({'error': '键位布局不存在'}, status=status.HTTP_404_NOT_FOUND)
    return Response(PosKeyLayoutSerializer(layout).data)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:poskey:manage')
def key_layout_update(request, pk):
    layout = _get_key_layout(pk)
    if layout is None:
        return Response({'error': '键位布局不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = PosKeyLayoutWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        layout = pos_services.update_key_layout(
            layout,
            name=data.get('name'),
            columns=data.get('columns'),
            is_default=data.get('is_default'),
            is_active=data.get('is_active'),
            note=data.get('note'),
            keys=data.get('keys'),
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(PosKeyLayoutSerializer(layout).data)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:poskey:manage')
def key_layout_delete(request, pk):
    layout = _get_key_layout(pk)
    if layout is None:
        return Response({'error': '键位布局不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        pos_services.delete_key_layout(layout)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:pos:view')
def terminal_keys(request, pk):
    """收银台按键网格：终端绑定的布局优先，否则取全局默认布局。"""
    terminal = _get_terminal(pk)
    if terminal is None:
        return Response({'error': 'POS 终端不存在'}, status=status.HTTP_404_NOT_FOUND)
    return Response(pos_services.terminal_key_layout(terminal))


# ---------------------------------------------------------------------------
# 班次
# ---------------------------------------------------------------------------

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:pos:view')
def shift_list(request):
    qs = (
        PosShift.objects.for_user(request.user)
        .select_related('terminal', 'opened_by', 'closed_by')
    )
    shift_status = request.GET.get('status')
    if shift_status:
        qs = qs.filter(status=shift_status)
    terminal_id = request.GET.get('terminal_id')
    if terminal_id:
        qs = qs.filter(terminal_id=terminal_id)
    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(Q(code__icontains=q) | Q(terminal__name__icontains=q))
    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    start = (page - 1) * page_size
    total = qs.count()
    serializer = PosShiftSerializer(qs.order_by('-opened_at', '-id')[start:start + page_size], many=True)
    return Response({'count': total, 'page': page, 'page_size': page_size, 'results': serializer.data})


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:pos:view')
def shift_current(request):
    terminal_id = request.GET.get('terminal_id')
    if not terminal_id:
        return Response({'error': '请指定终端'}, status=status.HTTP_400_BAD_REQUEST)
    shift = (
        PosShift.objects.filter(terminal_id=terminal_id, status=PosShift.Status.OPEN)
        .select_related('terminal', 'opened_by')
        .first()
    )
    if shift is None:
        return Response({'shift': None, 'summary': None})
    return Response({
        'shift': PosShiftSerializer(shift).data,
        'summary': _summary_payload(shift),
    })


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:pos:open')
def shift_open(request):
    serializer = PosShiftOpenSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    terminal, error = _object(PosTerminal, data['terminal_id'], 'POS 终端')
    if error:
        return error
    try:
        shift = pos_services.open_shift(
            terminal=terminal, operator=request.user,
            opening_cash=data.get('opening_cash', 0), note=data.get('note', ''),
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(
        {'shift': PosShiftSerializer(shift).data, 'summary': _summary_payload(shift)},
        status=status.HTTP_201_CREATED,
    )


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:pos:view')
def shift_detail(request, pk):
    shift = _get_shift(pk, request.user)
    if shift is None:
        return Response({'error': '班次不存在'}, status=status.HTTP_404_NOT_FOUND)
    return Response({
        'shift': PosShiftSerializer(shift).data,
        'summary': _summary_payload(shift),
        'orders': PosOrderListSerializer(
            shift.pos_orders.filter(status=PosOrder.Status.COMPLETED)
            .select_related('terminal', 'customer', 'cashier', 'invoice', 'inout'),
            many=True,
        ).data,
    })


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:pos:close')
def shift_close(request, pk):
    shift = _get_shift(pk, request.user)
    if shift is None:
        return Response({'error': '班次不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = PosShiftCloseSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        shift = pos_services.close_shift(
            shift, counted_cash=data['counted_cash'], operator=request.user,
            note=data.get('note', ''),
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response({
        'shift': PosShiftSerializer(shift).data,
        'summary': _summary_payload(shift),
    })


# ---------------------------------------------------------------------------
# 收银 / 小票
# ---------------------------------------------------------------------------

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:pos:view')
def pos_order_list(request):
    qs = (
        PosOrder.objects.for_user(request.user)
        .select_related('terminal', 'customer', 'cashier', 'invoice', 'inout')
    )
    shift_id = request.GET.get('shift_id')
    if shift_id:
        qs = qs.filter(shift_id=shift_id)
    terminal_id = request.GET.get('terminal_id')
    if terminal_id:
        qs = qs.filter(terminal_id=terminal_id)
    order_status = request.GET.get('status')
    if order_status:
        qs = qs.filter(status=order_status)
    doc_date = request.GET.get('doc_date')
    if doc_date:
        qs = qs.filter(doc_date=doc_date)
    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(Q(code__icontains=q) | Q(customer__name__icontains=q))
    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    start = (page - 1) * page_size
    total = qs.count()
    serializer = PosOrderListSerializer(qs.order_by('-created_at')[start:start + page_size], many=True)
    return Response({'count': total, 'page': page, 'page_size': page_size, 'results': serializer.data})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:pos:checkout')
def pos_checkout(request):
    serializer = PosCheckoutSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    terminal, error = _object(PosTerminal, data['terminal_id'], 'POS 终端')
    if error:
        return error
    shift = None
    if data.get('shift_id'):
        shift = PosShift.objects.filter(pk=data['shift_id']).first()
        if shift is None:
            return Response({'error': '班次不存在'}, status=status.HTTP_400_BAD_REQUEST)
    customer, error = _object(BusinessPartner, data.get('customer_id'), '客户')
    if error:
        return error
    lines, error = _resolve_sku_lines(data['lines'])
    if error:
        return error
    try:
        order = pos_services.checkout(
            terminal=terminal, lines=lines, payments=data['payments'],
            operator=request.user, shift=shift, customer=customer,
            doc_date=data.get('doc_date'),
            conversion_rate=data.get('conversion_rate', 1),
            note=data.get('note', ''),
            tenant=getattr(request, 'tenant', None),
            notify_base=request.build_absolute_uri('/')[:-1],
            client_ip=_client_ip(request),
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(PosOrderSerializer(order).data, status=status.HTTP_201_CREATED)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:pos:view')
def pos_order_detail(request, pk):
    order = _get_pos_order(pk, request.user)
    if order is None:
        return Response({'error': 'POS 销售单不存在'}, status=status.HTTP_404_NOT_FOUND)
    return Response(PosOrderSerializer(order).data)


# ---------------------------------------------------------------------------
# 在线收款（通道目录 / 查单 / 撤销 / 整单同步）
# ---------------------------------------------------------------------------

def _get_pos_payment(pk, user):
    return (
        PosPayment.objects
        .filter(order__in=PosOrder.objects.for_user(user), pk=pk)
        .select_related('order', 'finance_payment')
        .first()
    )


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:pos:view')
def pos_gateways(request):
    """收银台在线通道目录：支付方式 → 插件及开通状态。"""
    tenant = getattr(request, 'tenant', None)
    return Response({
        'gateways': pos_gateway.available_gateways(tenant),
        'tenant_bound': tenant is not None,
    })


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:pos:checkout')
def pos_payment_query(request, pk):
    """查询在线收款单：已支付则落财务收款并核销应收（幂等）。"""
    row = _get_pos_payment(pk, request.user)
    if row is None:
        return Response({'error': 'POS 支付行不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        row, result = pos_services.settle_online_payment(
            row, tenant=getattr(request, 'tenant', None), operator=request.user,
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    row.order.refresh_from_db()
    return Response({
        'payment': PosPaymentSerializer(row).data,
        'result': result,
        'order': PosOrderSerializer(row.order).data,
    })


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:pos:checkout')
def pos_payment_cancel(request, pk):
    """撤销待确认的在线收款行（应收保留为客户欠款）。"""
    row = _get_pos_payment(pk, request.user)
    if row is None:
        return Response({'error': 'POS 支付行不存在'}, status=status.HTTP_404_NOT_FOUND)
    reason = str(request.data.get('reason') or '')[:80]
    try:
        row = pos_services.cancel_online_payment(
            row, operator=request.user, reason=reason,
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response({
        'payment': PosPaymentSerializer(row).data,
        'order': PosOrderSerializer(row.order).data,
    })


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:pos:checkout')
def pos_order_sync(request, pk):
    """整单查单：批量确认该 POS 单全部待确认在线收款。"""
    order = _get_pos_order(pk, request.user)
    if order is None:
        return Response({'error': 'POS 销售单不存在'}, status=status.HTTP_404_NOT_FOUND)
    result = pos_services.sync_order_online_payments(
        order, tenant=getattr(request, 'tenant', None), operator=request.user,
    )
    order.refresh_from_db()
    payload = {
        key: (str(value) if isinstance(value, Decimal) else value)
        for key, value in result.items()
    }
    return Response({'sync': payload, 'order': PosOrderSerializer(order).data})


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:pos:receipt')
def pos_receipt(request, pk):
    order = _get_pos_order(pk, request.user)
    if order is None:
        return Response({'error': 'POS 销售单不存在'}, status=status.HTTP_404_NOT_FOUND)
    return HttpResponse(
        pos_services.receipt_text(order),
        content_type='text/plain; charset=utf-8',
    )
