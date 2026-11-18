from django.contrib.auth import get_user_model
from django.db.models import Q
from rest_framework import status
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.decorators import api_view, authentication_classes
from rest_framework.response import Response

from accounting.models import Invoice
from accounting.serializers import InvoiceSerializer
from common_doc.models import UOM, Currency
from finance.models import PaymentTerm
from partners.models import BusinessPartner
from pricing.models import PriceList
from products.models import Sku
from roles.permissions import require_permission
from warehouse.models import Warehouse

from . import services
from .models import InvoiceSchedule, Quotation, SalesOrder
from .serializers import (
    DeliverySerializer,
    InvoiceScheduleSerializer,
    InvoiceScheduleSetSerializer,
    QuotationConvertSerializer,
    QuotationListSerializer,
    QuotationSerializer,
    QuotationWriteSerializer,
    SalesInvoiceSerializer,
    SalesOrderListSerializer,
    SalesOrderLogSerializer,
    SalesOrderSerializer,
    SalesOrderWriteSerializer,
    SalesReturnInvoiceSerializer,
    SalesReturnWriteSerializer,
)

User = get_user_model()


def _get_quotation(pk, user):
    return Quotation.objects.for_user(user).filter(pk=pk).first()


def _get_order(pk, user):
    return SalesOrder.objects.for_user(user).filter(pk=pk).first()


def _object(model, pk, label):
    if pk is None:
        return None, None
    obj = model.objects.filter(pk=pk).first()
    if obj is None:
        return None, Response({'error': f'{label}不存在'}, status=status.HTTP_400_BAD_REQUEST)
    return obj, None


def _resolve_lines(validated_lines):
    sku_ids = [row['sku_id'] for row in validated_lines]
    uom_ids = [row['uom_id'] for row in validated_lines if row.get('uom_id')]
    skus = {sku.id: sku for sku in Sku.objects.filter(id__in=sku_ids).select_related('product')}
    uoms = {uom.id: uom for uom in UOM.objects.filter(id__in=uom_ids)}
    lines = []
    for row in validated_lines:
        sku = skus.get(row['sku_id'])
        if sku is None:
            return None, Response(
                {'error': f'SKU 不存在：{row["sku_id"]}'}, status=status.HTTP_400_BAD_REQUEST,
            )
        uom = None
        if row.get('uom_id'):
            uom = uoms.get(row['uom_id'])
            if uom is None:
                return None, Response(
                    {'error': f'计量单位不存在：{row["uom_id"]}'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        lines.append({
            'sku': sku,
            'quantity': row.get('quantity'),
            'unit_price': row.get('unit_price'),
            'discount_percent': row.get('discount_percent'),
            'tax_rate': row.get('tax_rate'),
            'uom': uom,
            'qty_entered': row.get('qty_entered'),
            'description': row.get('description', ''),
        })
    return lines, None


def _resolve_header(data):
    """解析单头外键；返回 (kwargs, error_response)。"""
    kwargs = {}
    for key, model, label in (
        ('partner_id', BusinessPartner, '客户'),
        ('warehouse_id', Warehouse, '仓库'),
        ('currency_id', Currency, '币种'),
        ('price_list_id', PriceList, '价目表'),
        ('payment_term_id', PaymentTerm, '账期'),
        ('salesperson_id', User, '销售员'),
    ):
        if key in data:
            obj, error = _object(model, data[key], label)
            if error:
                return None, error
            kwargs[key[:-3]] = obj
    return kwargs, None


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:quotation:view')
def quotation_list(request):
    qs = (
        Quotation.objects.for_user(request.user)
        .select_related('partner', 'currency', 'payment_term', 'salesperson', 'created_by')
        .prefetch_related('lines')
    )
    quotation_status = request.GET.get('status')
    if quotation_status:
        qs = qs.filter(status=quotation_status)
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
    serializer = QuotationListSerializer(
        qs.order_by('-created_at')[start:start + page_size], many=True,
    )
    return Response({'count': total, 'page': page, 'page_size': page_size, 'results': serializer.data})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:quotation:create')
def quotation_create(request):
    serializer = QuotationWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    if 'partner_id' not in data:
        return Response({'error': '必须指定客户'}, status=status.HTTP_400_BAD_REQUEST)
    lines, error = _resolve_lines(data.get('lines', []))
    if error:
        return error
    kwargs, error = _resolve_header(data)
    if error:
        return error
    try:
        quotation = services.create_quotation(
            partner=kwargs.pop('partner'),
            lines=lines,
            operator=request.user,
            doc_date=data.get('doc_date'),
            valid_until=data.get('valid_until'),
            currency=kwargs.pop('currency', None),
            price_list=kwargs.pop('price_list', None),
            payment_term=kwargs.pop('payment_term', None),
            salesperson=kwargs.pop('salesperson', None),
            warehouse=kwargs.pop('warehouse', None),
            note=data.get('note', ''),
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(QuotationSerializer(quotation).data, status=status.HTTP_201_CREATED)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:quotation:view')
def quotation_detail(request, pk):
    quotation = _get_quotation(pk, request.user)
    if quotation is None:
        return Response({'error': '报价单不存在'}, status=status.HTTP_404_NOT_FOUND)
    return Response(QuotationSerializer(quotation).data)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:quotation:update')
def quotation_update(request, pk):
    quotation = _get_quotation(pk, request.user)
    if quotation is None:
        return Response({'error': '报价单不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = QuotationWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    kwargs, error = _resolve_header(data)
    if error:
        return error
    for field in ('doc_date', 'valid_until', 'note'):
        if field in data:
            kwargs[field] = data[field]
    if 'lines' in data:
        lines, error = _resolve_lines(data['lines'])
        if error:
            return error
        kwargs['lines'] = lines
    try:
        quotation = services.update_quotation(quotation, **kwargs)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(QuotationSerializer(quotation).data)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:quotation:delete')
def quotation_delete(request, pk):
    quotation = _get_quotation(pk, request.user)
    if quotation is None:
        return Response({'error': '报价单不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        services.delete_quotation(quotation)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:quotation:send')
def quotation_send(request, pk):
    quotation = _get_quotation(pk, request.user)
    if quotation is None:
        return Response({'error': '报价单不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        quotation = services.send_quotation(quotation, operator=request.user)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    from workflow.serializers_approval import ApprovalRecordSerializer
    from workflow.services import pending_approval_for

    record = pending_approval_for(quotation)
    if record is not None:
        return Response({
            'approval_required': True,
            'quotation': QuotationSerializer(quotation).data,
            'approval': ApprovalRecordSerializer(record).data,
        }, status=status.HTTP_202_ACCEPTED)
    return Response(QuotationSerializer(quotation).data)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:quotation:accept')
def quotation_accept(request, pk):
    quotation = _get_quotation(pk, request.user)
    if quotation is None:
        return Response({'error': '报价单不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        quotation = services.accept_quotation(quotation, operator=request.user)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(QuotationSerializer(quotation).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:quotation:convert')
def quotation_convert(request, pk):
    quotation = _get_quotation(pk, request.user)
    if quotation is None:
        return Response({'error': '报价单不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = QuotationConvertSerializer(data=request.data or {})
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    warehouse, error = _object(Warehouse, data.get('warehouse_id'), '仓库')
    if error:
        return error
    try:
        order = services.convert_quotation_to_order(
            quotation, operator=request.user, warehouse=warehouse,
            order_date=data.get('order_date'), note=data.get('note', ''),
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(SalesOrderSerializer(order).data, status=status.HTTP_201_CREATED)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:quotation:cancel')
def quotation_cancel(request, pk):
    quotation = _get_quotation(pk, request.user)
    if quotation is None:
        return Response({'error': '报价单不存在'}, status=status.HTTP_404_NOT_FOUND)
    reason = (request.data or {}).get('reason', '') if isinstance(request.data, dict) else ''
    try:
        quotation = services.cancel_quotation(quotation, operator=request.user, reason=reason)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(QuotationSerializer(quotation).data)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:order:view')
def order_list(request):
    qs = (
        SalesOrder.objects.for_user(request.user)
        .select_related('partner', 'warehouse', 'currency', 'payment_term', 'salesperson', 'created_by')
        .prefetch_related('items')
    )
    order_status = request.GET.get('status')
    if order_status:
        qs = qs.filter(status=order_status)
    partner_id = request.GET.get('partner_id')
    if partner_id:
        qs = qs.filter(partner_id=partner_id)
    source_type = request.GET.get('source_type')
    if source_type:
        qs = qs.filter(source_type=source_type)
    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(Q(code__icontains=q) | Q(partner__name__icontains=q))

    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    start = (page - 1) * page_size
    total = qs.count()
    serializer = SalesOrderListSerializer(
        qs.order_by('-created_at')[start:start + page_size], many=True,
    )
    return Response({'count': total, 'page': page, 'page_size': page_size, 'results': serializer.data})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:order:create')
def order_create(request):
    serializer = SalesOrderWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    if 'partner_id' not in data:
        return Response({'error': '必须指定客户'}, status=status.HTTP_400_BAD_REQUEST)
    lines, error = _resolve_lines(data.get('lines', []))
    if error:
        return error
    kwargs, error = _resolve_header(data)
    if error:
        return error
    try:
        order = services.create_order(
            partner=kwargs.pop('partner'),
            lines=lines,
            operator=request.user,
            warehouse=kwargs.pop('warehouse', None),
            order_date=data.get('order_date'),
            delivery_date=data.get('delivery_date'),
            currency=kwargs.pop('currency', None),
            conversion_rate=data.get('conversion_rate', 1),
            price_list=kwargs.pop('price_list', None),
            payment_term=kwargs.pop('payment_term', None),
            salesperson=kwargs.pop('salesperson', None),
            note=data.get('note', ''),
            source_type=data.get('source_type', SalesOrder.SourceType.MANUAL),
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(SalesOrderSerializer(order).data, status=status.HTTP_201_CREATED)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:order:view')
def order_detail(request, pk):
    order = _get_order(pk, request.user)
    if order is None:
        return Response({'error': '销售订单不存在'}, status=status.HTTP_404_NOT_FOUND)
    return Response(SalesOrderSerializer(order).data)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:order:update')
def order_update(request, pk):
    order = _get_order(pk, request.user)
    if order is None:
        return Response({'error': '销售订单不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = SalesOrderWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    kwargs, error = _resolve_header(data)
    if error:
        return error
    for field in ('order_date', 'delivery_date', 'conversion_rate', 'note'):
        if field in data:
            kwargs[field] = data[field]
    if 'lines' in data:
        lines, error = _resolve_lines(data['lines'])
        if error:
            return error
        kwargs['lines'] = lines
    try:
        order = services.update_order(order, operator=request.user, **kwargs)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(SalesOrderSerializer(order).data)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:order:delete')
def order_delete(request, pk):
    order = _get_order(pk, request.user)
    if order is None:
        return Response({'error': '销售订单不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        services.delete_order(order)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:order:confirm')
def order_confirm(request, pk):
    """确认销售订单：命中审批策略返回 202（待审批，订单保持草稿）；否则直接确认返回 200。"""
    order = _get_order(pk, request.user)
    if order is None:
        return Response({'error': '销售订单不存在'}, status=status.HTTP_404_NOT_FOUND)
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
            'order': SalesOrderSerializer(order).data,
            'approval': ApprovalRecordSerializer(record).data,
        }, status=status.HTTP_202_ACCEPTED)
    return Response(SalesOrderSerializer(order).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:order:deliver')
def order_deliver(request, pk):
    order = _get_order(pk, request.user)
    if order is None:
        return Response({'error': '销售订单不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = DeliverySerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    warehouse, error = _object(Warehouse, data.get('warehouse_id'), '仓库')
    if error:
        return error
    try:
        order = services.deliver_order(
            order, data['items'], operator=request.user,
            warehouse=warehouse, doc_date=data.get('doc_date'),
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(SalesOrderSerializer(order).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:order:invoice')
def order_invoice(request, pk):
    order = _get_order(pk, request.user)
    if order is None:
        return Response({'error': '销售订单不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = SalesInvoiceSerializer(data=request.data or {})
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        invoice = services.create_sales_invoice(
            order, items=data.get('items'), operator=request.user,
            doc_date=data.get('doc_date'), note=data.get('note', ''),
            tax_rate=data.get('tax_rate'),
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    order.refresh_from_db()
    return Response({
        'invoice': InvoiceSerializer(invoice).data,
        'order': SalesOrderSerializer(order).data,
    }, status=status.HTTP_201_CREATED)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:order:close')
def order_close(request, pk):
    order = _get_order(pk, request.user)
    if order is None:
        return Response({'error': '销售订单不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        order = services.close_order(order, operator=request.user)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(SalesOrderSerializer(order).data)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:order:cancel')
def order_cancel(request, pk):
    order = _get_order(pk, request.user)
    if order is None:
        return Response({'error': '销售订单不存在'}, status=status.HTTP_404_NOT_FOUND)
    reason = (request.data or {}).get('reason', '') if isinstance(request.data, dict) else ''
    try:
        order = services.cancel_order(order, operator=request.user, reason=reason)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(SalesOrderSerializer(order).data)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:order:view')
def order_logs(request, pk):
    order = _get_order(pk, request.user)
    if order is None:
        return Response({'error': '销售订单不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = SalesOrderLogSerializer(order.logs.select_related('user'), many=True)
    return Response({'results': serializer.data, 'count': len(serializer.data)})


# ---------------------------------------------------------------------------
# 销售退货（红字销售发票 + 客户退货入库）
# ---------------------------------------------------------------------------

def _sales_invoice(pk):
    return (
        Invoice.objects.select_related('partner', 'currency', 'sales_order', 'return_of')
        .prefetch_related('lines__sku', 'lines__product')
        .filter(pk=pk, direction=Invoice.Direction.SALES)
        .first()
    )


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:return:view')
def sales_invoice_list(request):
    qs = (
        Invoice.objects.select_related('partner', 'currency', 'sales_order', 'return_of')
        .prefetch_related('lines')
        .filter(direction=Invoice.Direction.SALES)
    )
    is_return = request.query_params.get('is_return')
    if is_return in ('true', 'false'):
        qs = qs.filter(is_return=is_return == 'true')
    doc_status = request.query_params.get('doc_status')
    if doc_status:
        qs = qs.filter(doc_status=doc_status)
    partner_id = request.query_params.get('partner_id')
    if partner_id:
        qs = qs.filter(partner_id=partner_id)
    search = (request.query_params.get('search') or '').strip()
    if search:
        qs = qs.filter(Q(doc_no__icontains=search) | Q(description__icontains=search))
    data = InvoiceSerializer(qs, many=True).data
    return Response({'results': data, 'count': len(data)})


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:return:view')
def sales_invoice_detail(request, pk):
    invoice = _sales_invoice(pk)
    if invoice is None:
        return Response({'error': '销售发票不存在'}, status=status.HTTP_404_NOT_FOUND)
    return Response(SalesReturnInvoiceSerializer(invoice).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:return:create')
def sales_invoice_return(request, pk):
    invoice = _sales_invoice(pk)
    if invoice is None:
        return Response({'error': '销售发票不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = SalesReturnWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    warehouse = None
    if data.get('warehouse_id'):
        warehouse = Warehouse.objects.filter(pk=data['warehouse_id']).first()
        if warehouse is None:
            return Response({'error': '仓库不存在'}, status=status.HTTP_400_BAD_REQUEST)
    try:
        red = services.create_sales_return(
            invoice, items=data['lines'], operator=request.user, warehouse=warehouse,
            return_stock=data.get('return_stock', True),
            complete=data.get('complete', True),
            doc_date=data.get('doc_date'), note=data.get('note', ''),
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    red = _sales_invoice(red.pk)
    return Response(SalesReturnInvoiceSerializer(red).data, status=status.HTTP_201_CREATED)


# ---------------------------------------------------------------------------
# M3 遗留第 4 项补强：分期开票计划（C_InvoiceSchedule）
# ---------------------------------------------------------------------------

def _get_schedule(pk, user):
    return InvoiceSchedule.objects.for_user(user).filter(pk=pk).first()


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:schedule:view')
def order_invoice_schedule(request, pk):
    """订单的分期开票计划列表。"""
    order = _get_order(pk, request.user)
    if order is None:
        return Response({'error': '销售订单不存在'}, status=status.HTTP_404_NOT_FOUND)
    return Response({'results': services.schedule_summary(order)})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:schedule:manage')
def order_invoice_schedule_set(request, pk):
    """整体重建订单的分期开票计划（已开票/已取消的历史行保留）。"""
    order = _get_order(pk, request.user)
    if order is None:
        return Response({'error': '销售订单不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = InvoiceScheduleSetSerializer(data=request.data or {})
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        rows = [
            {
                'planned_date': row['planned_date'],
                'title': row.get('title') or '',
                'note': row.get('note') or '',
                'percent': row.get('percent'),
                'line_plan': row.get('line_plan') or [],
            }
            for row in data['rows']
        ]
        created = services.set_invoice_schedule(
            order, rows, operator=request.user, replace=data['replace'],
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(
        {'results': InvoiceScheduleSerializer(created, many=True).data},
        status=status.HTTP_201_CREATED,
    )


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:schedule:generate')
def order_invoice_schedule_generate(request, pk):
    """一键生成该订单已到期的开票计划发票。"""
    order = _get_order(pk, request.user)
    if order is None:
        return Response({'error': '销售订单不存在'}, status=status.HTTP_404_NOT_FOUND)
    rows = list(order.invoice_schedules.filter(status__in=services.SCHEDULE_OPEN))
    result = {'generated': 0, 'blocked': 0, 'failed': 0, 'invoices': [], 'messages': []}
    for row in rows:
        try:
            invoice = services.generate_scheduled_invoice(
                row, operator=request.user, doc_date=request.data.get('doc_date'),
            )
        except ValueError as exc:
            row.refresh_from_db()
            key = 'blocked' if row.status == InvoiceSchedule.Status.BLOCKED else 'failed'
            result[key] += 1
            result['messages'].append(f'第 {row.seq} 期：{exc}')
            continue
        result['generated'] += 1
        result['invoices'].append(invoice.doc_no)
    return Response(result)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:schedule:view')
def invoice_schedule_list(request):
    """开票计划台账：可按状态、订单、到期日筛选。"""
    qs = InvoiceSchedule.objects.for_user(request.user).select_related(
        'order', 'invoiced_invoice',
    )
    order_id = request.query_params.get('order')
    if order_id:
        qs = qs.filter(order_id=order_id)
    state = request.query_params.get('status')
    if state:
        qs = qs.filter(status=state)
    due_before = request.query_params.get('due_before')
    if due_before:
        qs = qs.filter(planned_date__lte=due_before)
    open_only = request.query_params.get('open')
    if open_only in ('1', 'true'):
        qs = qs.filter(status__in=services.SCHEDULE_OPEN)
    total = qs.count()
    rows = list(qs[:200])
    results = InvoiceScheduleSerializer(rows, many=True).data
    display = services.schedule_line_display(rows)
    for item in results:
        item['line_plan_display'] = display.get(item['id'], '')
    return Response({'count': total, 'results': results})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:schedule:generate')
def invoice_schedule_generate_due(request):
    """全局到期开票计划批量开票（与 Celery beat 同一入口）。"""
    result = services.generate_due_scheduled_invoices(
        request.data.get('as_of') if request.data else None,
        operator=request.user,
    )
    return Response(result)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:schedule:manage')
def invoice_schedule_generate(request, pk):
    """按单期计划开票。"""
    row = _get_schedule(pk, request.user)
    if row is None:
        return Response({'error': '开票计划不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        invoice = services.generate_scheduled_invoice(
            row, operator=request.user, doc_date=(request.data or {}).get('doc_date'),
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(
        InvoiceSerializer(invoice).data, status=status.HTTP_201_CREATED,
    )


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:schedule:manage')
def invoice_schedule_skip(request, pk):
    """取消一期未终结的开票计划。"""
    row = _get_schedule(pk, request.user)
    if row is None:
        return Response({'error': '开票计划不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        row = services.skip_invoice_schedule(
            row, operator=request.user, reason=(request.data or {}).get('reason', ''),
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(InvoiceScheduleSerializer(row).data)
