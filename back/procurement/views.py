from decimal import Decimal, InvalidOperation

from django.db.models import Q
from rest_framework import status
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.decorators import api_view, authentication_classes
from rest_framework.response import Response

from common_doc.models import Currency, UOM
from partners.models import BusinessPartner
from products.models import Sku
from roles.permissions import has_permission, require_permission
from warehouse.models import Warehouse

from . import services
from .models import InvoiceBatch, RfQ, RfQResponse, Requisition
from .serializers import (
    InvoiceBatchSerializer,
    InvoiceBatchWriteSerializer,
    MatchInvSerializer,
    MatchPOSerializer,
    PurchaseReturnWriteSerializer,
    RfQAwardSerializer,
    RfQLineSerializer,
    RfQListSerializer,
    RfQResponseSerializer,
    RfQResponseWriteSerializer,
    RfQSerializer,
    RfQWriteSerializer,
    RequisitionConvertSerializer,
    RequisitionListSerializer,
    RequisitionSerializer,
    RequisitionWriteSerializer,
)


def _paginate(request, queryset):
    page = max(int(request.GET.get('page', 1) or 1), 1)
    page_size = min(max(int(request.GET.get('page_size', 20) or 20), 1), 200)
    start = (page - 1) * page_size
    return {
        'count': queryset.count(),
        'page': page,
        'page_size': page_size,
        'results': queryset[start:start + page_size],
    }


def _guard(request, permission_key):
    user = getattr(request, 'user', None)
    if user is None or not user.is_authenticated:
        return Response({'detail': '需要身份认证'}, status=status.HTTP_401_UNAUTHORIZED)
    if not has_permission(user, permission_key):
        return Response(
            {'detail': f'权限不足：{permission_key}', 'permission': permission_key},
            status=status.HTTP_403_FORBIDDEN,
        )
    return None


def _resolve_skus_and_uoms(entries):
    sku_ids = [entry['sku_id'] for entry in entries]
    uom_ids = [entry['uom_id'] for entry in entries if entry.get('uom_id')]
    skus = {sku.id: sku for sku in Sku.objects.filter(pk__in=sku_ids).select_related('product')}
    uoms = {uom.id: uom for uom in UOM.objects.filter(pk__in=uom_ids)}
    for entry in entries:
        if entry['sku_id'] not in skus:
            raise ValueError(f'SKU 不存在：{entry["sku_id"]}')
        if entry.get('uom_id') and entry['uom_id'] not in uoms:
            raise ValueError(f'计量单位不存在：{entry["uom_id"]}')
    return skus, uoms


def _resolve_requisition_items(validated):
    skus, uoms = _resolve_skus_and_uoms(validated)
    return [
        {
            'sku': skus[entry['sku_id']],
            'quantity': entry['quantity'],
            'estimated_price': entry.get('estimated_price', Decimal('0')),
            'uom': uoms.get(entry.get('uom_id')),
            'note': entry.get('note', ''),
        }
        for entry in validated
    ]


def _resolve_rfq_lines(validated):
    skus, uoms = _resolve_skus_and_uoms(validated)
    return [
        {
            'sku': skus[entry['sku_id']],
            'quantity': entry['quantity'],
            'target_price': entry.get('target_price'),
            'uom': uoms.get(entry.get('uom_id')),
            'required_date': entry.get('required_date'),
            'note': entry.get('note', ''),
        }
        for entry in validated
    ]


def _resolve_warehouse(warehouse_id):
    if not warehouse_id:
        return None
    warehouse = Warehouse.objects.filter(pk=warehouse_id).first()
    if warehouse is None:
        raise ValueError('仓库不存在')
    return warehouse


def _resolve_partner(partner_id):
    if not partner_id:
        return None
    partner = BusinessPartner.objects.filter(pk=partner_id).first()
    if partner is None:
        raise ValueError('往来单位不存在')
    return partner


def _resolve_currency(currency_id):
    if not currency_id:
        return None
    currency = Currency.objects.filter(pk=currency_id).first()
    if currency is None:
        raise ValueError('币种不存在')
    return currency


def _requisition(pk, user):
    return Requisition.objects.for_user(user).filter(pk=pk).first()


def _rfq(pk, user):
    return RfQ.objects.for_user(user).filter(pk=pk).first()


# ---------------------------------------------------------------------------
# 采购申请
# ---------------------------------------------------------------------------

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('procurement:requisition:view')
def requisition_list(request):
    qs = (
        Requisition.objects.for_user(request.user)
        .select_related('requester', 'department', 'org', 'warehouse', 'partner', 'purchase_order')
        .prefetch_related('lines')
    )
    req_status = request.GET.get('status')
    if req_status:
        qs = qs.filter(status=req_status)
    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(Q(code__icontains=q) | Q(note__icontains=q))
    page = _paginate(request, qs.order_by('-created_at'))
    page['results'] = RequisitionListSerializer(page['results'], many=True).data
    return Response(page)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('procurement:requisition:create')
def requisition_create(request):
    serializer = RequisitionWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    if not data.get('items'):
        return Response({'error': '采购申请至少需要一条明细'}, status=status.HTTP_400_BAD_REQUEST)
    try:
        items = _resolve_requisition_items(data['items'])
        requisition = services.create_requisition(
            items=items, operator=request.user,
            warehouse=_resolve_warehouse(data.get('warehouse_id')),
            partner=_resolve_partner(data.get('partner_id')),
            required_date=data.get('required_date'), note=data.get('note', ''),
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(
        RequisitionSerializer(requisition, context={'include_approval': True}).data,
        status=status.HTTP_201_CREATED,
    )


@api_view(['GET', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
def requisition_detail(request, pk):
    requisition = _requisition(pk, request.user)
    if requisition is None:
        return Response({'error': '采购申请不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        if err := _guard(request, 'procurement:requisition:view'):
            return err
        return Response(
            RequisitionSerializer(requisition, context={'include_approval': True}).data,
        )
    if err := _guard(request, 'procurement:requisition:delete'):
        return err
    try:
        services.delete_requisition(requisition)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response({'message': '删除成功'})


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('procurement:requisition:update')
def requisition_update(request, pk):
    requisition = _requisition(pk, request.user)
    if requisition is None:
        return Response({'error': '采购申请不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = RequisitionWriteSerializer(data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        items = _resolve_requisition_items(data['items']) if data.get('items') is not None else None
        requisition = services.update_requisition(
            requisition, items=items,
            warehouse=_resolve_warehouse(data.get('warehouse_id')),
            partner=_resolve_partner(data.get('partner_id')),
            required_date=data.get('required_date'), note=data.get('note'),
            operator=request.user,
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(RequisitionSerializer(requisition).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('procurement:requisition:submit')
def requisition_submit(request, pk):
    requisition = _requisition(pk, request.user)
    if requisition is None:
        return Response({'error': '采购申请不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        services.submit_requisition(requisition, operator=request.user)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(
        RequisitionSerializer(requisition, context={'include_approval': True}).data,
    )


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('procurement:requisition:cancel')
def requisition_cancel(request, pk):
    requisition = _requisition(pk, request.user)
    if requisition is None:
        return Response({'error': '采购申请不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        services.cancel_requisition(
            requisition, operator=request.user, reason=request.data.get('reason', ''),
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(RequisitionSerializer(requisition).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('procurement:requisition:convert')
def requisition_convert(request, pk):
    requisition = _requisition(pk, request.user)
    if requisition is None:
        return Response({'error': '采购申请不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = RequisitionConvertSerializer(data=request.data or {})
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        order = services.convert_requisition_to_order(
            requisition, operator=request.user,
            partner=_resolve_partner(data.get('partner_id')),
            warehouse=_resolve_warehouse(data.get('warehouse_id')),
            note=data.get('note', ''),
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(
        {
            'requisition': RequisitionSerializer(requisition).data,
            'purchase_order_id': order.pk,
            'purchase_order_code': order.code,
        },
        status=status.HTTP_201_CREATED,
    )


# ---------------------------------------------------------------------------
# 询价
# ---------------------------------------------------------------------------

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('procurement:rfq:view')
def rfq_list(request):
    qs = (
        RfQ.objects.for_user(request.user)
        .select_related('requisition', 'buyer', 'warehouse', 'currency', 'purchase_order')
        .prefetch_related('lines', 'invites', 'responses')
    )
    rfq_status = request.GET.get('status')
    if rfq_status:
        qs = qs.filter(status=rfq_status)
    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(Q(code__icontains=q) | Q(note__icontains=q))
    page = _paginate(request, qs.order_by('-created_at'))
    page['results'] = RfQListSerializer(page['results'], many=True).data
    return Response(page)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('procurement:rfq:create')
def rfq_create(request):
    serializer = RfQWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    requisition = None
    if data.get('requisition_id'):
        requisition = _requisition(data['requisition_id'], request.user)
        if requisition is None:
            return Response({'error': '采购申请不存在'}, status=status.HTTP_400_BAD_REQUEST)
    try:
        lines = _resolve_rfq_lines(data['lines']) if data.get('lines') is not None else []
        suppliers = services.resolve_partners(data.get('supplier_ids') or [])
        if not suppliers:
            raise ValueError('请至少邀请一家供应商')
        rfq = services.create_rfq(
            lines=lines, suppliers=suppliers, operator=request.user,
            requisition=requisition,
            warehouse=_resolve_warehouse(data.get('warehouse_id')),
            currency=_resolve_currency(data.get('currency_id')),
            due_date=data.get('due_date'), note=data.get('note', ''),
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(RfQSerializer(rfq).data, status=status.HTTP_201_CREATED)


@api_view(['GET', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
def rfq_detail(request, pk):
    rfq = _rfq(pk, request.user)
    if rfq is None:
        return Response({'error': '询价单不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        if err := _guard(request, 'procurement:rfq:view'):
            return err
        return Response(RfQSerializer(rfq).data)
    if err := _guard(request, 'procurement:rfq:delete'):
        return err
    try:
        services.delete_rfq(rfq)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response({'message': '删除成功'})


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('procurement:rfq:update')
def rfq_update(request, pk):
    rfq = _rfq(pk, request.user)
    if rfq is None:
        return Response({'error': '询价单不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = RfQWriteSerializer(data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        lines = _resolve_rfq_lines(data['lines']) if data.get('lines') is not None else None
        suppliers = None
        if data.get('supplier_ids') is not None:
            suppliers = services.resolve_partners(data['supplier_ids'])
        rfq = services.update_rfq(
            rfq, lines=lines, suppliers=suppliers,
            warehouse=_resolve_warehouse(data.get('warehouse_id')),
            currency=_resolve_currency(data.get('currency_id')),
            due_date=data.get('due_date'), note=data.get('note'),
            operator=request.user,
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(RfQSerializer(rfq).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('procurement:rfq:send')
def rfq_send(request, pk):
    rfq = _rfq(pk, request.user)
    if rfq is None:
        return Response({'error': '询价单不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        services.send_rfq(rfq, operator=request.user)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(RfQSerializer(rfq).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('procurement:rfq:respond')
def rfq_record_response(request, pk):
    rfq = _rfq(pk, request.user)
    if rfq is None:
        return Response({'error': '询价单不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = RfQResponseWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    partner = _resolve_partner(data['partner_id'])
    if partner is None:
        return Response({'error': '供应商不存在'}, status=status.HTTP_400_BAD_REQUEST)
    try:
        response = services.record_response(
            rfq, partner=partner, items=data['items'], operator=request.user,
            valid_until=data.get('valid_until'), note=data.get('note', ''),
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(RfQResponseSerializer(response).data, status=status.HTTP_201_CREATED)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('procurement:rfq:respond')
def rfq_submit_response(request, pk, response_id):
    rfq = _rfq(pk, request.user)
    if rfq is None:
        return Response({'error': '询价单不存在'}, status=status.HTTP_404_NOT_FOUND)
    response = RfQResponse.objects.filter(pk=response_id, rfq=rfq).first()
    if response is None:
        return Response({'error': '报价单不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        services.submit_response(response, operator=request.user)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(RfQResponseSerializer(response).data)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('procurement:rfq:view')
def rfq_compare(request, pk):
    rfq = _rfq(pk, request.user)
    if rfq is None:
        return Response({'error': '询价单不存在'}, status=status.HTTP_404_NOT_FOUND)
    comparison = services.compare_rfq(rfq)
    lines = []
    for row in comparison['lines']:
        lines.append({
            'line': RfQLineSerializer(row['line']).data,
            'quotes': [
                {
                    'response_id': quote['response'].pk,
                    'partner_id': quote['partner'].pk,
                    'partner_name': quote['partner'].name,
                    'unit_price': str(quote['unit_price']),
                    'effective_unit_price': str(quote['effective_unit_price']),
                    'quantity': str(quote['quantity']),
                    'demand_quantity': str(quote['demand_quantity']),
                    'lead_time_days': quote['lead_time_days'],
                    'amount': str(quote['amount']),
                    'is_best': quote['is_best'],
                    'tiers': [
                        {
                            'min_quantity': str(tier['min_quantity']),
                            'max_quantity': (
                                str(tier['max_quantity'])
                                if tier['max_quantity'] is not None else None
                            ),
                            'unit_price': str(tier['unit_price']),
                            'lead_time_days': tier['lead_time_days'],
                        }
                        for tier in quote['tiers']
                    ],
                }
                for quote in row['quotes']
            ],
        })
    return Response({
        'rfq_id': rfq.pk,
        'rfq_code': rfq.code,
        'lines': lines,
        'responses': RfQResponseSerializer(comparison['responses'], many=True).data,
    })


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('procurement:rfq:award')
def rfq_award(request, pk):
    rfq = _rfq(pk, request.user)
    if rfq is None:
        return Response({'error': '询价单不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = RfQAwardSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    response = RfQResponse.objects.filter(
        pk=serializer.validated_data['response_id'], rfq=rfq,
    ).first()
    if response is None:
        return Response({'error': '报价单不存在'}, status=status.HTTP_400_BAD_REQUEST)
    try:
        services.award_rfq(rfq, response, operator=request.user)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(RfQSerializer(rfq).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('procurement:rfq:convert')
def rfq_convert(request, pk):
    rfq = _rfq(pk, request.user)
    if rfq is None:
        return Response({'error': '询价单不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = RequisitionConvertSerializer(data=request.data or {})
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        order = services.convert_rfq_to_order(
            rfq, operator=request.user,
            warehouse=_resolve_warehouse(data.get('warehouse_id')),
            note=data.get('note', ''),
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(
        {
            'rfq': RfQSerializer(rfq).data,
            'purchase_order_id': order.pk,
            'purchase_order_code': order.code,
        },
        status=status.HTTP_201_CREATED,
    )


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('procurement:rfq:cancel')
def rfq_cancel(request, pk):
    rfq = _rfq(pk, request.user)
    if rfq is None:
        return Response({'error': '询价单不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        services.cancel_rfq(rfq, operator=request.user, reason=request.data.get('reason', ''))
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(RfQSerializer(rfq).data)


# ---------------------------------------------------------------------------
# M3-3 三单匹配 / 批量发票 / 采购退货
# ---------------------------------------------------------------------------

def _purchase_invoice(pk):
    from accounting.models import Invoice

    return (
        Invoice.objects.select_related('partner', 'schema', 'currency', 'purchase_order')
        .prefetch_related('lines')
        .filter(pk=pk, direction=Invoice.Direction.PURCHASE)
        .first()
    )


def _invoice_payload(invoice):
    from accounting.serializers import InvoiceSerializer

    return InvoiceSerializer(invoice).data


@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
def invoice_match(request, pk):
    if request.method == 'GET':
        if err := _guard(request, 'procurement:match:view'):
            return err
    else:
        if err := _guard(request, 'procurement:match:run'):
            return err
    invoice = _purchase_invoice(pk)
    if invoice is None:
        return Response({'error': '采购发票不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'POST':
        try:
            summary = services.run_match(invoice)
        except ValueError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as exc:  # noqa: BLE001 - 匹配依赖采购单/收货数据，透出可读错误
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        invoice.refresh_from_db()
        return Response({
            'invoice': _invoice_payload(invoice),
            'summary': {
                'has_diff': summary['has_diff'],
                'matched_count': summary['matched_count'],
                'line_count': summary['line_count'],
            },
        })
    from .models import MatchInv, MatchPO

    return Response({
        'invoice': _invoice_payload(invoice),
        'po': MatchPOSerializer(
            MatchPO.objects.filter(invoice_line__invoice=invoice).select_related(
                'purchase_order_item__sku',
            ), many=True,
        ).data,
        'inv': MatchInvSerializer(
            MatchInv.objects.filter(invoice_line__invoice=invoice), many=True,
        ).data,
    })


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('procurement:return:create')
def purchase_return_create(request, pk):
    invoice = _purchase_invoice(pk)
    if invoice is None:
        return Response({'error': '采购发票不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = PurchaseReturnWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    warehouse = None
    if data.get('warehouse_id'):
        warehouse = Warehouse.objects.filter(pk=data['warehouse_id']).first()
        if warehouse is None:
            return Response({'error': '仓库不存在'}, status=status.HTTP_400_BAD_REQUEST)
    try:
        red = services.create_purchase_return(
            invoice, items=data['lines'], operator=request.user, warehouse=warehouse,
            return_stock=data.get('return_stock', True),
            doc_date=data.get('doc_date'), note=data.get('note', ''),
            partner_ref=data.get('partner_ref', ''),
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    red = _purchase_invoice(red.pk)
    return Response(_invoice_payload(red), status=status.HTTP_201_CREATED)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('procurement:batch:view')
def invoice_batch_list(request):
    qs = InvoiceBatch.objects.select_related('partner').prefetch_related('lines__invoice')
    partner_id = request.GET.get('partner')
    if partner_id:
        qs = qs.filter(partner_id=partner_id)
    doc_status = request.GET.get('doc_status')
    if doc_status:
        qs = qs.filter(doc_status=doc_status)
    search = (request.GET.get('q') or '').strip()
    if search:
        qs = qs.filter(Q(doc_no__icontains=search) | Q(description__icontains=search))
    page = _paginate(request, qs)
    page['results'] = InvoiceBatchSerializer(page['results'], many=True).data
    return Response(page)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('procurement:batch:create')
def invoice_batch_create(request):
    from accounting.models import Invoice

    serializer = InvoiceBatchWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    invoices = list(
        Invoice.objects.filter(pk__in=data['invoice_ids'], direction=Invoice.Direction.PURCHASE)
        .select_related('partner')
    )
    if len(invoices) != len(set(data['invoice_ids'])):
        return Response({'error': '包含不存在的采购发票'}, status=status.HTTP_400_BAD_REQUEST)
    try:
        batch = services.create_invoice_batch(
            invoices, operator=request.user,
            doc_date=data.get('doc_date'), description=data.get('description', ''),
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    batch = InvoiceBatch.objects.select_related('partner').prefetch_related(
        'lines__invoice',
    ).get(pk=batch.pk)
    return Response(InvoiceBatchSerializer(batch).data, status=status.HTTP_201_CREATED)


@api_view(['GET', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
def invoice_batch_detail(request, pk):
    from common_doc.doc_status import DocStatus

    batch = InvoiceBatch.objects.select_related('partner').prefetch_related(
        'lines__invoice',
    ).filter(pk=pk).first()
    if batch is None:
        return Response({'error': '批量发票不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        if err := _guard(request, 'procurement:batch:view'):
            return err
        return Response(InvoiceBatchSerializer(batch).data)
    if err := _guard(request, 'procurement:batch:delete'):
        return err
    if batch.doc_status != DocStatus.DRAFTED:
        return Response({'error': '只有草稿批次可以删除'}, status=status.HTTP_400_BAD_REQUEST)
    batch.delete()
    return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('procurement:batch:complete')
def invoice_batch_complete(request, pk):
    from common_doc.doc_status import DocAction
    from common_doc.engine import apply_action
    from common_doc.exceptions import DocActionError

    batch = InvoiceBatch.objects.filter(pk=pk).first()
    if batch is None:
        return Response({'error': '批量发票不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        apply_action(batch, DocAction.COMPLETE, operator=request.user)
    except (DocActionError, ValueError) as exc:
        if hasattr(exc, 'as_dict'):
            return Response(exc.as_dict(), status=status.HTTP_400_BAD_REQUEST)
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    batch.refresh_from_db()
    batch = InvoiceBatch.objects.select_related('partner').prefetch_related(
        'lines__invoice',
    ).get(pk=batch.pk)
    return Response(InvoiceBatchSerializer(batch).data)
