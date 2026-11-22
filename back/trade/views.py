"""M6-1/M6-2 大宗交易 API：合同、价格、付款、提货、物流与过磅。"""
import hmac

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework import status
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.decorators import (
    api_view, authentication_classes, permission_classes,
)
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from common_doc.models import Currency, UOM
from finance.models import PaymentTerm
from partners.models import BusinessPartner
from products.models import Sku
from roles.permissions import require_permission
from warehouse.models import Warehouse

from . import services
from .models import (
    CreditLimit,
    CustomerPriceAgreement,
    DeliveryOrder,
    DeliveryPlan,
    Deposit,
    Driver,
    PriceIndex,
    PriceQuote,
    TradeContract,
    TradeContractLine,
    TradePaymentNode,
    TransportOrder,
    Vehicle,
    WeighbridgeDevice,
    WeighTicket,
)
from .serializers import (
    AgreementWriteSerializer,
    CreditLimitSerializer,
    CreditLimitWriteSerializer,
    CustomerPriceAgreementSerializer,
    DeliveryOrderSerializer,
    DeliveryOrderUpdateSerializer,
    DeliveryOrderWriteSerializer,
    DeliveryPlanSerializer,
    DeliveryPlanUpdateSerializer,
    DeliveryPlanWriteSerializer,
    DepositSerializer,
    DepositWriteSerializer,
    DriverSerializer,
    DriverWriteSerializer,
    PaymentNodeRowsSerializer,
    PaymentNodeWriteSerializer,
    PriceIndexSerializer,
    PriceIndexWriteSerializer,
    PriceLockSerializer,
    PriceLockWriteSerializer,
    PriceQuoteSerializer,
    PriceQuoteWriteSerializer,
    TradeContractListSerializer,
    TradeContractSerializer,
    TradeContractWriteSerializer,
    TradePaymentNodeSerializer,
    TransportOrderSerializer,
    TransportOrderWriteSerializer,
    VehicleSerializer,
    VehicleWriteSerializer,
    WeighbridgeCallbackSerializer,
    WeighbridgeDeviceSerializer,
    WeighbridgeDeviceWriteSerializer,
    WeighbridgePollSerializer,
    WeighInWriteSerializer,
    WeighOutWriteSerializer,
    WeighTicketSerializer,
    WeighTicketWriteSerializer,
)

User = get_user_model()


def _paginate(request, qs, serializer_class):
    page = int(request.GET.get('page', 1))
    page_size = min(int(request.GET.get('page_size', 20)), 200)
    start = (page - 1) * page_size
    return Response({
        'count': qs.count(), 'page': page, 'page_size': page_size,
        'results': serializer_class(qs[start:start + page_size], many=True).data,
    })


def _error(message, code=status.HTTP_400_BAD_REQUEST):
    return Response({'error': str(message)}, status=code)


def _get(model, pk, label):
    row = model.objects.filter(pk=pk).first() if pk else None
    if row is None:
        raise ValueError(f'{label}不存在')
    return row


def _contract_qs():
    return TradeContract.objects.select_related(
        'partner', 'currency', 'uom', 'price_index', 'payment_term', 'owner',
        'created_by',
    ).prefetch_related(
        'lines__sku__product', 'lines__uom', 'payment_nodes', 'deposits',
        'price_locks__contract_line',
    )


def _resolve_line_rows(rows):
    prepared = []
    for index, row in enumerate(rows or [], start=1):
        if not isinstance(row, dict):
            raise ValueError(f'第 {index} 行数据格式错误')
        sku_value = row.get('sku') if row.get('sku') else row.get('sku_id')
        sku = sku_value if isinstance(sku_value, Sku) \
            else _get(Sku, sku_value, f'第 {index} 行物料')
        uom_value = row.get('uom') if row.get('uom') else row.get('uom_id')
        uom = uom_value if isinstance(uom_value, UOM) \
            else (_get(UOM, uom_value, f'第 {index} 行单位') if uom_value else None)
        index_value = row.get('price_index') if row.get('price_index') \
            else row.get('price_index_id')
        price_index = index_value if isinstance(index_value, PriceIndex) \
            else (_get(PriceIndex, index_value, f'第 {index} 行价格指数')
                  if index_value else None)
        prepared.append({
            'line_no': row.get('line_no'),
            'sku': sku,
            'qty': row.get('qty'),
            'uom': uom,
            'pricing_mode': row.get('pricing_mode') or '',
            'price_index': price_index,
            'premium': row.get('premium'),
            'fixed_price': row.get('fixed_price'),
            'quality_standard': row.get('quality_standard'),
            'delivery_period': row.get('delivery_period'),
            'tolerance_pct': row.get('tolerance_pct'),
            'min_order_qty': row.get('min_order_qty'),
            'order_multiple': row.get('order_multiple'),
        })
    return prepared


def _contract_payload(data):
    fields = {}
    mapping = {
        'contract_type': 'contract_type',
        'sign_date': 'sign_date',
        'valid_from': 'valid_from',
        'valid_to': 'valid_to',
        'total_qty': 'total_qty',
        'tolerance_pct': 'tolerance_pct',
        'min_order_qty': 'min_order_qty',
        'order_multiple': 'order_multiple',
        'pricing_mode': 'pricing_mode',
        'premium': 'premium',
        'deposit_required': 'deposit_required',
        'deposit_amount': 'deposit_amount',
        'delivery_mode': 'delivery_mode',
        'freight_bearer': 'freight_bearer',
        'load_place': 'load_place',
        'unload_place': 'unload_place',
        'quality_standard': 'quality_standard',
        'note': 'note',
        'conversion_rate': 'conversion_rate',
    }
    for src, dst in mapping.items():
        if src in data and data[src] is not None:
            fields[dst] = data[src]
    if data.get('price_index_id'):
        fields['price_index'] = _get(PriceIndex, data['price_index_id'], '价格指数')
    if data.get('payment_term_id'):
        fields['payment_term'] = _get(PaymentTerm, data['payment_term_id'], '账期')
    if data.get('owner_id') is not None:
        fields['owner'] = _get(User, data['owner_id'], '负责人') if data['owner_id'] else None
    return fields


# ---------------------------------------------------------------------------
# 合同
# ---------------------------------------------------------------------------

@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('trade:contract:view')
def contract_list(request):
    if request.method == 'GET':
        qs = _contract_qs()
        state = request.GET.get('status')
        if state:
            qs = qs.filter(status__in=[v for v in state.split(',') if v])
        contract_type = request.GET.get('contract_type')
        if contract_type:
            qs = qs.filter(contract_type=contract_type)
        partner_id = request.GET.get('partner_id')
        if partner_id:
            qs = qs.filter(partner_id=partner_id)
        pricing_mode = request.GET.get('pricing_mode')
        if pricing_mode:
            qs = qs.filter(pricing_mode=pricing_mode)
        q = request.GET.get('q', '').strip()
        if q:
            qs = qs.filter(
                Q(doc_no__icontains=q) | Q(partner__name__icontains=q)
                | Q(load_place__icontains=q) | Q(unload_place__icontains=q)
            )
        date_from = request.GET.get('date_from')
        date_to = request.GET.get('date_to')
        if date_from:
            qs = qs.filter(sign_date__gte=date_from)
        if date_to:
            qs = qs.filter(sign_date__lte=date_to)
        return _paginate(request, qs.order_by('-sign_date', '-id'),
                         TradeContractListSerializer)

    if not _has(request, 'trade:contract:create'):
        return _error('权限不足：trade:contract:create', status.HTTP_403_FORBIDDEN)
    serializer = TradeContractWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        partner = _get(BusinessPartner, data.get('partner_id'), '客户')
        currency = _get(Currency, data.get('currency_id'), '币种')
        uom = _get(UOM, data.get('uom_id'), '计量单位')
        lines = _resolve_line_rows(data.get('lines'))
        contract = services.create_contract(
            partner=partner,
            contract_type=data.get('contract_type') or TradeContract.ContractType.SPOT,
            sign_date=data.get('sign_date') or timezone.localdate(),
            currency=currency,
            uom=uom,
            lines=lines,
            valid_from=data.get('valid_from'),
            valid_to=data.get('valid_to'),
            total_qty=data.get('total_qty'),
            tolerance_pct=data.get('tolerance_pct') or 0,
            min_order_qty=data.get('min_order_qty') or 0,
            order_multiple=data.get('order_multiple') or 0,
            pricing_mode=data.get('pricing_mode') or TradeContract.PricingMode.FIXED,
            price_index=_get(PriceIndex, data['price_index_id'], '价格指数')
            if data.get('price_index_id') else None,
            premium=data.get('premium') or 0,
            payment_term=_get(PaymentTerm, data['payment_term_id'], '账期')
            if data.get('payment_term_id') else None,
            deposit_required=data.get('deposit_required', False),
            deposit_amount=data.get('deposit_amount') or 0,
            delivery_mode=data.get('delivery_mode') or TradeContract.DeliveryMode.ROAD,
            freight_bearer=data.get('freight_bearer')
            or TradeContract.FreightBearer.BUYER,
            load_place=data.get('load_place') or '',
            unload_place=data.get('unload_place') or '',
            quality_standard=data.get('quality_standard') or '',
            owner=_get(User, data['owner_id'], '负责人') if data.get('owner_id') else None,
            note=data.get('note') or '',
            conversion_rate=data.get('conversion_rate') or 1,
            operator=request.user,
        )
    except ValueError as exc:
        return _error(exc)
    return Response(
        TradeContractSerializer(_contract_qs().get(pk=contract.pk)).data,
        status=status.HTTP_201_CREATED,
    )


@api_view(['GET', 'PUT', 'PATCH', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('trade:contract:view')
def contract_detail(request, pk):
    contract = _contract_qs().filter(pk=pk).first()
    if contract is None:
        return _error('合同不存在', status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        return Response(TradeContractSerializer(contract).data)

    if request.method == 'DELETE':
        if not _has(request, 'trade:contract:delete'):
            return _error('权限不足：trade:contract:delete', status.HTTP_403_FORBIDDEN)
        try:
            services.delete_contract(contract)
        except ValueError as exc:
            return _error(exc)
        return Response(status=status.HTTP_204_NO_CONTENT)

    if not _has(request, 'trade:contract:update'):
        return _error('权限不足：trade:contract:update', status.HTTP_403_FORBIDDEN)
    serializer = TradeContractWriteSerializer(data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        fields = _contract_payload(data)
        if 'partner_id' in data:
            fields['partner'] = _get(BusinessPartner, data['partner_id'], '客户')
        if 'currency_id' in data:
            fields['currency'] = _get(Currency, data['currency_id'], '币种')
        if 'uom_id' in data:
            fields['uom'] = _get(UOM, data['uom_id'], '计量单位')
        if 'price_index_id' in data and not data.get('price_index_id'):
            fields['price_index'] = None
        if 'payment_term_id' in data and not data.get('payment_term_id'):
            fields['payment_term'] = None
        lines = _resolve_line_rows(data.get('lines')) if 'lines' in data else None
        contract = services.update_contract(contract, lines=lines, **fields)
    except ValueError as exc:
        return _error(exc)
    return Response(TradeContractSerializer(_contract_qs().get(pk=contract.pk)).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('trade:contract:status')
def contract_action(request, pk, action):
    contract = TradeContract.objects.filter(pk=pk).first()
    if contract is None:
        return _error('合同不存在', status.HTTP_404_NOT_FOUND)
    try:
        if action == 'submit':
            contract = services.submit_contract(contract, operator=request.user)
        else:
            contract = services.apply_contract_action(
                contract, action, operator=request.user,
            )
    except ValueError as exc:
        return _error(exc)
    except Exception as exc:  # DocActionError / InvalidActionError
        return _error(exc)
    return Response(TradeContractSerializer(_contract_qs().get(pk=contract.pk)).data)


@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('trade:contract:view')
def contract_lines(request, pk):
    contract = TradeContract.objects.filter(pk=pk).first()
    if contract is None:
        return _error('合同不存在', status.HTTP_404_NOT_FOUND)
    from .serializers import TradeContractLineSerializer

    if request.method == 'GET':
        return Response(
            TradeContractLineSerializer(
                contract.lines.select_related('sku__product', 'uom'), many=True,
            ).data
        )
    if not _has(request, 'trade:contract:update'):
        return _error('权限不足：trade:contract:update', status.HTTP_403_FORBIDDEN)
    if not contract.is_editable:
        return _error('只有草稿合同可以维护明细')
    try:
        row = _resolve_line_rows([request.data])[0]
        next_no = (contract.lines.order_by('-line_no')
                   .values_list('line_no', flat=True).first() or 0) + 1
        row['line_no'] = row['line_no'] or next_no
        row['uom'] = row['uom'] or contract.uom
        from trade.services import _normalize_lines

        normalized = _normalize_lines(contract, [row])[0]
        line = TradeContractLine.objects.create(contract=contract, **normalized)
        contract.total_qty = services.q_qty(
            sum(contract.lines.values_list('qty', flat=True))
        )
        contract.save(update_fields=['total_qty', 'updated_at'])
        services.recalc_contract_amount(contract)
    except (ValueError, TypeError) as exc:
        return _error(exc)
    return Response(
        TradeContractLineSerializer(line).data, status=status.HTTP_201_CREATED,
    )


@api_view(['PUT', 'PATCH', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('trade:contract:update')
def contract_line_detail(request, pk):
    line = TradeContractLine.objects.select_related(
        'contract', 'sku__product', 'uom',
    ).filter(pk=pk).first()
    if line is None:
        return _error('合同行不存在', status.HTTP_404_NOT_FOUND)
    if not line.contract.is_editable:
        return _error('只有草稿合同可以维护明细')
    from .serializers import TradeContractLineSerializer

    if request.method == 'DELETE':
        contract = line.contract
        line.delete()
        contract.total_qty = services.q_qty(
            sum(contract.lines.values_list('qty', flat=True))
        )
        contract.save(update_fields=['total_qty', 'updated_at'])
        services.recalc_contract_amount(contract)
        return Response(status=status.HTTP_204_NO_CONTENT)

    try:
        merged = {
            'sku': line.sku, 'uom': line.uom, 'qty': line.qty,
            'pricing_mode': line.pricing_mode,
            'price_index': line.price_index, 'premium': line.premium,
            'fixed_price': line.fixed_price,
            'quality_standard': line.quality_standard,
            'delivery_period': line.delivery_period,
            'tolerance_pct': line.tolerance_pct,
            'min_order_qty': line.min_order_qty,
            'order_multiple': line.order_multiple,
        }
        resolved = _resolve_line_rows([{**merged, **request.data, 'line_no': line.line_no}])[0]
        from trade.services import _normalize_lines

        normalized = _normalize_lines(line.contract, [resolved])[0]
        for attr, value in normalized.items():
            setattr(line, attr, value)
        line.save()
        services.recalc_contract_amount(line.contract)
    except (ValueError, TypeError) as exc:
        return _error(exc)
    return Response(TradeContractLineSerializer(line).data)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('trade:contract:view')
def contract_prices(request, pk):
    contract = TradeContract.objects.filter(pk=pk).first()
    if contract is None:
        return _error('合同不存在', status.HTTP_404_NOT_FOUND)
    kwargs = {}
    for key in ('window_start', 'window_end', 'as_of'):
        value = request.GET.get(key)
        if value:
            kwargs[key] = value
    if request.GET.get('provisional_price'):
        kwargs['provisional_price'] = request.GET['provisional_price']
    try:
        return Response(services.contract_price_snapshot(contract, **kwargs))
    except ValueError as exc:
        return _error(exc)


@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('trade:contract:view')
def contract_price_locks(request, pk):
    contract = TradeContract.objects.filter(pk=pk).first()
    if contract is None:
        return _error('合同不存在', status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        return Response(
            PriceLockSerializer(
                contract.price_locks.select_related('contract_line', 'locked_by'),
                many=True,
            ).data
        )
    if not _has(request, 'trade:contract:status'):
        return _error('权限不足：trade:contract:status', status.HTTP_403_FORBIDDEN)
    serializer = PriceLockWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        line = _get(TradeContractLine, data.get('contract_line_id'), '合同行') \
            if data.get('contract_line_id') else None
        if line is not None and line.contract_id != contract.id:
            raise ValueError('合同行不属于该合同')
        record = services.lock_price(
            contract, data['lock_price'], data['lock_date'],
            contract_line=line, reason=data.get('reason') or '', operator=request.user,
        )
    except ValueError as exc:
        return _error(exc)
    return Response(PriceLockSerializer(record).data, status=status.HTTP_201_CREATED)


# ---------------------------------------------------------------------------
# 付款节点
# ---------------------------------------------------------------------------

@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('trade:payment:view')
def payment_nodes(request, pk):
    contract = TradeContract.objects.filter(pk=pk).first()
    if contract is None:
        return _error('合同不存在', status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        return Response(
            TradePaymentNodeSerializer(
                contract.payment_nodes.all(), many=True,
            ).data
        )
    if not _has(request, 'trade:payment:manage'):
        return _error('权限不足：trade:payment:manage', status.HTTP_403_FORBIDDEN)
    payload = request.data
    try:
        if isinstance(payload, list) or 'rows' in payload:
            rows = payload if isinstance(payload, list) else payload.get('rows')
            serializer = PaymentNodeRowsSerializer(data={'rows': rows})
            if not serializer.is_valid():
                return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
            nodes = services.set_payment_nodes(
                contract, serializer.validated_data['rows'], operator=request.user,
            )
            return Response(
                TradePaymentNodeSerializer(nodes, many=True).data,
                status=status.HTTP_201_CREATED,
            )
        serializer = PaymentNodeWriteSerializer(data=payload)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        data = serializer.validated_data
        node = services.create_payment_node(
            contract, trigger=data['trigger'], ratio=data.get('ratio') or 0,
            amount=data.get('amount') or 0, due_days=data.get('due_days') or 0,
            due_date=data.get('due_date'), note=data.get('note') or '',
        )
    except ValueError as exc:
        return _error(exc)
    return Response(
        TradePaymentNodeSerializer(node).data, status=status.HTTP_201_CREATED,
    )


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('trade:payment:manage')
def payment_node_action(request, pk, action):
    node = TradePaymentNode.objects.filter(pk=pk).first()
    if node is None:
        return _error('付款节点不存在', status.HTTP_404_NOT_FOUND)
    try:
        node = services.payment_node_action(node, action)
    except ValueError as exc:
        return _error(exc)
    return Response(TradePaymentNodeSerializer(node).data)


# ---------------------------------------------------------------------------
# 定金
# ---------------------------------------------------------------------------

@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('trade:payment:view')
def deposits(request, pk):
    contract = TradeContract.objects.filter(pk=pk).first()
    if contract is None:
        return _error('合同不存在', status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        return Response(
            DepositSerializer(
                contract.deposits.select_related('payment'), many=True,
            ).data
        )
    if not _has(request, 'trade:payment:manage'):
        return _error('权限不足：trade:payment:manage', status.HTTP_403_FORBIDDEN)
    serializer = DepositWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        deposit = services.create_deposit(
            contract, amount=data['amount'], direction=data.get('direction') or 'receive',
            due_date=data.get('due_date'), note=data.get('note') or '',
        )
    except ValueError as exc:
        return _error(exc)
    return Response(DepositSerializer(deposit).data, status=status.HTTP_201_CREATED)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('trade:payment:manage')
def deposit_action(request, pk, action):
    deposit = Deposit.objects.filter(pk=pk).first()
    if deposit is None:
        return _error('定金记录不存在', status.HTTP_404_NOT_FOUND)
    try:
        deposit = services.deposit_action(deposit, action)
    except ValueError as exc:
        return _error(exc)
    return Response(DepositSerializer(deposit).data)


# ---------------------------------------------------------------------------
# 价格指数 / 行情 / 协议价
# ---------------------------------------------------------------------------

@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('trade:index:view')
def index_list(request):
    if request.method == 'GET':
        qs = PriceIndex.objects.select_related('currency', 'uom')
        is_active = request.GET.get('is_active')
        if is_active in ('0', '1'):
            qs = qs.filter(is_active=is_active == '1')
        q = request.GET.get('q', '').strip()
        if q:
            qs = qs.filter(Q(code__icontains=q) | Q(name__icontains=q))
        return _paginate(request, qs.order_by('code'), PriceIndexSerializer)

    if not _has(request, 'trade:index:manage'):
        return _error('权限不足：trade:index:manage', status.HTTP_403_FORBIDDEN)
    serializer = PriceIndexWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        if PriceIndex.objects.filter(code=data['code']).exists():
            raise ValueError('指数编码已存在')
        index = PriceIndex.objects.create(
            code=data['code'], name=data['name'],
            source=data.get('source') or 'manual',
            quote_unit=data.get('quote_unit') or '',
            currency=_get(Currency, data['currency_id'], '币种'),
            uom=_get(UOM, data['uom_id'], '计量单位'),
            sampling_rule=data.get('sampling_rule') or 'average',
            is_active=data.get('is_active', True),
            created_by=request.user,
        )
    except ValueError as exc:
        return _error(exc)
    return Response(PriceIndexSerializer(index).data, status=status.HTTP_201_CREATED)


@api_view(['GET', 'PUT', 'PATCH', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('trade:index:view')
def index_detail(request, pk):
    index = PriceIndex.objects.filter(pk=pk).first()
    if index is None:
        return _error('价格指数不存在', status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        return Response(PriceIndexSerializer(index).data)
    if not _has(request, 'trade:index:manage'):
        return _error('权限不足：trade:index:manage', status.HTTP_403_FORBIDDEN)
    if request.method == 'DELETE':
        index.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
    serializer = PriceIndexWriteSerializer(data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        if data.get('code') and data['code'] != index.code:
            if PriceIndex.objects.filter(code=data['code']).exists():
                raise ValueError('指数编码已存在')
            index.code = data['code']
        for attr in ('name', 'source', 'quote_unit', 'sampling_rule', 'is_active'):
            if attr in data:
                setattr(index, attr, data[attr])
        if data.get('currency_id'):
            index.currency = _get(Currency, data['currency_id'], '币种')
        if data.get('uom_id'):
            index.uom = _get(UOM, data['uom_id'], '计量单位')
        index.save()
    except ValueError as exc:
        return _error(exc)
    return Response(PriceIndexSerializer(index).data)


@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('trade:index:view')
def index_quotes(request, pk):
    index = PriceIndex.objects.filter(pk=pk).first()
    if index is None:
        return _error('价格指数不存在', status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        qs = index.quotes.all()
        date_from = request.GET.get('date_from')
        date_to = request.GET.get('date_to')
        if date_from:
            qs = qs.filter(quote_date__gte=date_from)
        if date_to:
            qs = qs.filter(quote_date__lte=date_to)
        return _paginate(request, qs.order_by('-quote_date'), PriceQuoteSerializer)

    if not _has(request, 'trade:index:manage'):
        return _error('权限不足：trade:index:manage', status.HTTP_403_FORBIDDEN)
    serializer = PriceQuoteWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        quote = services.upsert_quote(
            index, data['quote_date'], data['price'],
            status=data.get('status') or 'confirmed',
            source_ref=data.get('source_ref') or '', operator=request.user,
        )
    except ValueError as exc:
        return _error(exc)
    return Response(PriceQuoteSerializer(quote).data, status=status.HTTP_201_CREATED)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('trade:index:manage')
def quote_delete(request, pk):
    quote = PriceQuote.objects.filter(pk=pk).first()
    if quote is None:
        return _error('行情记录不存在', status.HTTP_404_NOT_FOUND)
    quote.delete()
    return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('trade:index:view')
def index_sample(request, pk):
    index = PriceIndex.objects.filter(pk=pk).first()
    if index is None:
        return _error('价格指数不存在', status.HTTP_404_NOT_FOUND)
    start = request.GET.get('start')
    end = request.GET.get('end')
    if not start or not end:
        return _error('start / end 必填')
    try:
        average, count = services.sample_average(index, start, end)
    except ValueError as exc:
        return _error(exc)
    return Response({
        'index': index.id, 'code': index.code, 'start': start, 'end': end,
        'average': str(average), 'quote_count': count,
    })


@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('trade:agreement:view')
def agreement_list(request):
    if request.method == 'GET':
        qs = CustomerPriceAgreement.objects.select_related(
            'partner', 'sku__product', 'currency', 'uom',
        )
        partner_id = request.GET.get('partner_id')
        if partner_id:
            qs = qs.filter(partner_id=partner_id)
        sku_id = request.GET.get('sku_id')
        if sku_id:
            qs = qs.filter(sku_id=sku_id)
        return _paginate(request, qs.order_by('partner_id', 'sku_id'),
                         CustomerPriceAgreementSerializer)

    if not _has(request, 'trade:agreement:manage'):
        return _error('权限不足：trade:agreement:manage', status.HTTP_403_FORBIDDEN)
    serializer = AgreementWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        agreement = CustomerPriceAgreement.objects.create(
            partner=_get(BusinessPartner, data['partner_id'], '客户'),
            sku=_get(Sku, data['sku_id'], '物料'),
            uom=_get(UOM, data['uom_id'], '计量单位'),
            price=data['price'],
            min_qty=data.get('min_qty') or 0,
            currency=_get(Currency, data['currency_id'], '币种'),
            valid_from=data['valid_from'],
            valid_to=data.get('valid_to'),
            is_active=data.get('is_active', True),
            created_by=request.user,
        )
        agreement.full_clean()
    except ValueError as exc:
        return _error(exc)
    except Exception as exc:
        return _error(exc)
    return Response(
        CustomerPriceAgreementSerializer(agreement).data,
        status=status.HTTP_201_CREATED,
    )


@api_view(['PUT', 'PATCH', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('trade:agreement:view')
def agreement_detail(request, pk):
    agreement = CustomerPriceAgreement.objects.filter(pk=pk).first()
    if agreement is None:
        return _error('协议价不存在', status.HTTP_404_NOT_FOUND)
    if not _has(request, 'trade:agreement:manage'):
        return _error('权限不足：trade:agreement:manage', status.HTTP_403_FORBIDDEN)
    if request.method == 'DELETE':
        agreement.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
    serializer = AgreementWriteSerializer(data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        if data.get('partner_id'):
            agreement.partner = _get(BusinessPartner, data['partner_id'], '客户')
        if data.get('sku_id'):
            agreement.sku = _get(Sku, data['sku_id'], '物料')
        if data.get('uom_id'):
            agreement.uom = _get(UOM, data['uom_id'], '计量单位')
        if data.get('currency_id'):
            agreement.currency = _get(Currency, data['currency_id'], '币种')
        for attr in ('price', 'min_qty', 'valid_from', 'valid_to', 'is_active'):
            if attr in data:
                setattr(agreement, attr, data[attr])
        agreement.full_clean()
        agreement.save()
    except ValueError as exc:
        return _error(exc)
    except Exception as exc:
        return _error(exc)
    return Response(CustomerPriceAgreementSerializer(agreement).data)


# ---------------------------------------------------------------------------
# 授信
# ---------------------------------------------------------------------------

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('trade:credit:view')
def credit_list(request):
    qs = CreditLimit.objects.select_related('partner', 'currency')
    partner_id = request.GET.get('partner_id')
    if partner_id:
        qs = qs.filter(partner_id=partner_id)
    return _paginate(request, qs.order_by('partner_id'), CreditLimitSerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('trade:credit:manage')
def credit_set(request):
    serializer = CreditLimitWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        limit = services.set_credit_limit(
            _get(BusinessPartner, data['partner_id'], '客户'),
            _get(Currency, data['currency_id'], '币种'),
            data['limit_amount'],
            status=data.get('status') or 'active',
            operator=request.user,
        )
    except ValueError as exc:
        return _error(exc)
    return Response(CreditLimitSerializer(limit).data, status=status.HTTP_201_CREATED)


@api_view(['GET', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('trade:credit:view')
def credit_detail(request, pk):
    limit = CreditLimit.objects.filter(pk=pk).first()
    if limit is None:
        return _error('授信记录不存在', status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        return Response(CreditLimitSerializer(limit).data)
    if not _has(request, 'trade:credit:manage'):
        return _error('权限不足：trade:credit:manage', status.HTTP_403_FORBIDDEN)
    limit.delete()
    return Response(status=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------------
# 提货计划
# ---------------------------------------------------------------------------

def _plan_qs():
    return DeliveryPlan.objects.select_related('contract__partner', 'contract__uom')


@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('trade:delivery:view')
def delivery_plan_list(request):
    if request.method == 'GET':
        qs = _plan_qs()
        contract_id = request.GET.get('contract_id')
        if contract_id:
            qs = qs.filter(contract_id=contract_id)
        state = request.GET.get('status')
        if state:
            qs = qs.filter(status__in=[v for v in state.split(',') if v])
        period = request.GET.get('period')
        if period:
            qs = qs.filter(period=period)
        q = request.GET.get('q', '').strip()
        if q:
            qs = qs.filter(
                Q(contract__doc_no__icontains=q)
                | Q(contract__partner__name__icontains=q)
                | Q(period__icontains=q)
            )
        return _paginate(request, qs.order_by('planned_date', '-id'),
                         DeliveryPlanSerializer)

    if not _has(request, 'trade:delivery:plan'):
        return _error('权限不足：trade:delivery:plan', status.HTTP_403_FORBIDDEN)
    serializer = DeliveryPlanWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        contract = _get(TradeContract, data['contract_id'], '合同')
        plan = services.create_delivery_plan(
            contract, period=data['period'], planned_qty=data['planned_qty'],
            planned_date=data['planned_date'], note=data.get('note') or '',
            operator=request.user,
        )
    except ValueError as exc:
        return _error(exc)
    return Response(DeliveryPlanSerializer(plan).data, status=status.HTTP_201_CREATED)


@api_view(['GET', 'PUT', 'PATCH', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('trade:delivery:view')
def delivery_plan_detail(request, pk):
    plan = _plan_qs().filter(pk=pk).first()
    if plan is None:
        return _error('提货计划不存在', status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        return Response(DeliveryPlanSerializer(plan).data)
    if not _has(request, 'trade:delivery:plan'):
        return _error('权限不足：trade:delivery:plan', status.HTTP_403_FORBIDDEN)
    if request.method == 'DELETE':
        try:
            services.delete_delivery_plan(plan)
        except ValueError as exc:
            return _error(exc)
        return Response(status=status.HTTP_204_NO_CONTENT)
    serializer = DeliveryPlanUpdateSerializer(data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    try:
        plan = services.update_delivery_plan(plan, **serializer.validated_data)
    except ValueError as exc:
        return _error(exc)
    return Response(DeliveryPlanSerializer(plan).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('trade:delivery:plan')
def delivery_plan_action(request, pk, action):
    plan = DeliveryPlan.objects.filter(pk=pk).first()
    if plan is None:
        return _error('提货计划不存在', status.HTTP_404_NOT_FOUND)
    try:
        if action == 'confirm':
            plan = services.confirm_delivery_plan(plan)
        elif action == 'cancel':
            plan = services.cancel_delivery_plan(plan)
        else:
            raise ValueError(f'未知提货计划动作：{action}')
    except ValueError as exc:
        return _error(exc)
    return Response(DeliveryPlanSerializer(plan).data)


# ---------------------------------------------------------------------------
# 提货单
# ---------------------------------------------------------------------------

def _delivery_order_qs():
    return DeliveryOrder.objects.select_related(
        'contract', 'plan', 'partner', 'warehouse', 'sku__product', 'uom',
    ).prefetch_related('transport_orders__vehicle', 'weigh_tickets')


@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('trade:delivery:view')
def delivery_order_list(request):
    if request.method == 'GET':
        qs = _delivery_order_qs()
        state = request.GET.get('status')
        if state:
            qs = qs.filter(status__in=[v for v in state.split(',') if v])
        for param, lookup in (
            ('contract_id', 'contract_id'), ('plan_id', 'plan_id'),
            ('partner_id', 'partner_id'), ('warehouse_id', 'warehouse_id'),
            ('sku_id', 'sku_id'),
        ):
            value = request.GET.get(param)
            if value:
                qs = qs.filter(**{lookup: value})
        q = request.GET.get('q', '').strip()
        if q:
            qs = qs.filter(
                Q(doc_no__icontains=q) | Q(contract__doc_no__icontains=q)
                | Q(partner__name__icontains=q) | Q(sku__code__icontains=q)
                | Q(sku__product__title__icontains=q)
            )
        date_from = request.GET.get('date_from')
        date_to = request.GET.get('date_to')
        if date_from:
            qs = qs.filter(doc_date__gte=date_from)
        if date_to:
            qs = qs.filter(doc_date__lte=date_to)
        return _paginate(request, qs.order_by('-doc_date', '-id'),
                         DeliveryOrderListSerializer)

    if not _has(request, 'trade:delivery:create'):
        return _error('权限不足：trade:delivery:create', status.HTTP_403_FORBIDDEN)
    serializer = DeliveryOrderWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        order = services.create_delivery_order(
            _get(TradeContract, data['contract_id'], '合同'),
            sku=_get(Sku, data['sku_id'], '物料'),
            warehouse=_get(Warehouse, data['warehouse_id'], '仓库'),
            planned_qty=data['planned_qty'],
            uom=_get(UOM, data['uom_id'], '计量单位') if data.get('uom_id') else None,
            plan=_get(DeliveryPlan, data['plan_id'], '提货计划')
            if data.get('plan_id') else None,
            doc_date=data.get('doc_date') or timezone.localdate(),
            transport_mode=data.get('transport_mode'),
            load_place=data.get('load_place') or '',
            unload_place=data.get('unload_place') or '',
            note=data.get('note') or '',
            operator=request.user,
        )
    except ValueError as exc:
        return _error(exc)
    return Response(
        DeliveryOrderSerializer(_delivery_order_qs().get(pk=order.pk)).data,
        status=status.HTTP_201_CREATED,
    )


@api_view(['GET', 'PATCH', 'PUT', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('trade:delivery:view')
def delivery_order_detail(request, pk):
    order = _delivery_order_qs().filter(pk=pk).first()
    if order is None:
        return _error('提货单不存在', status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        return Response(DeliveryOrderSerializer(order).data)

    if request.method == 'DELETE':
        if not _has(request, 'trade:delivery:delete'):
            return _error('权限不足：trade:delivery:delete', status.HTTP_403_FORBIDDEN)
        try:
            services.delete_delivery_order(order)
        except ValueError as exc:
            return _error(exc)
        return Response(status=status.HTTP_204_NO_CONTENT)

    if not _has(request, 'trade:delivery:update'):
        return _error('权限不足：trade:delivery:update', status=status.HTTP_403_FORBIDDEN)
    serializer = DeliveryOrderUpdateSerializer(data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        order = services.update_delivery_order(
            order,
            planned_qty=data.get('planned_qty'),
            uom=_get(UOM, data['uom_id'], '计量单位') if data.get('uom_id') else None,
            warehouse=_get(Warehouse, data['warehouse_id'], '仓库')
            if data.get('warehouse_id') else None,
            plan=_get(DeliveryPlan, data['plan_id'], '提货计划')
            if data.get('plan_id') else None,
            doc_date=data.get('doc_date'),
            transport_mode=data.get('transport_mode'),
            load_place=data.get('load_place'),
            unload_place=data.get('unload_place'),
            note=data.get('note'),
        )
    except ValueError as exc:
        return _error(exc)
    return Response(DeliveryOrderSerializer(_delivery_order_qs().get(pk=order.pk)).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('trade:delivery:status')
def delivery_order_action(request, pk, action):
    order = DeliveryOrder.objects.filter(pk=pk).first()
    if order is None:
        return _error('提货单不存在', status.HTTP_404_NOT_FOUND)
    try:
        order = services.apply_delivery_action(order, action, operator=request.user)
    except ValueError as exc:
        return _error(exc)
    except Exception as exc:  # ValidationError / DocActionError
        return _error(exc)
    return Response(DeliveryOrderSerializer(_delivery_order_qs().get(pk=order.pk)).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('trade:delivery:weigh')
def delivery_order_weigh_in(request, pk):
    order = DeliveryOrder.objects.filter(pk=pk).first()
    if order is None:
        return _error('提货单不存在', status.HTTP_404_NOT_FOUND)
    serializer = WeighInWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        ticket = services.weigh_in(
            order, gross_weight=data['gross_weight'],
            device=_get(WeighbridgeDevice, data['device_id'], '地磅设备')
            if data.get('device_id') else None,
            plate_no=data.get('plate_no') or '',
            ticket_no=data.get('ticket_no') or '',
            operator=request.user, weighed_at=data.get('weighed_at'),
        )
    except ValueError as exc:
        return _error(exc)
    return Response(WeighTicketSerializer(ticket).data, status=status.HTTP_201_CREATED)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('trade:delivery:weigh')
def delivery_order_weigh_out(request, pk):
    order = DeliveryOrder.objects.filter(pk=pk).first()
    if order is None:
        return _error('提货单不存在', status.HTTP_404_NOT_FOUND)
    serializer = WeighOutWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        ticket = services.weigh_out(
            order, tare_weight=data['tare_weight'], operator=request.user,
            weighed_at=data.get('weighed_at'),
        )
    except ValueError as exc:
        return _error(exc)
    return Response(WeighTicketSerializer(ticket).data)


# ---------------------------------------------------------------------------
# 车辆 / 司机
# ---------------------------------------------------------------------------

@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('trade:logistics:view')
def vehicle_list(request):
    if request.method == 'GET':
        qs = Vehicle.objects.select_related('carrier')
        carrier_id = request.GET.get('carrier_id')
        if carrier_id:
            qs = qs.filter(carrier_id=carrier_id)
        state = request.GET.get('status')
        if state:
            qs = qs.filter(status=state)
        q = request.GET.get('q', '').strip()
        if q:
            qs = qs.filter(
                Q(plate_no__icontains=q) | Q(vehicle_type__icontains=q)
                | Q(carrier__name__icontains=q)
            )
        return _paginate(request, qs.order_by('plate_no'), VehicleSerializer)

    if not _has(request, 'trade:logistics:manage'):
        return _error('权限不足：trade:logistics:manage', status.HTTP_403_FORBIDDEN)
    serializer = VehicleWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        if Vehicle.objects.filter(plate_no=data['plate_no']).exists():
            raise ValueError('车牌号已存在')
        carrier = _get(BusinessPartner, data['carrier_id'], '承运商')
        services.validate_carrier(carrier)
        vehicle = Vehicle.objects.create(
            carrier=carrier, plate_no=data['plate_no'].strip(),
            vehicle_type=data.get('vehicle_type') or '',
            max_load=data.get('max_load') or 0,
            status=data.get('status') or Vehicle.Status.ACTIVE,
            created_by=request.user,
        )
    except ValueError as exc:
        return _error(exc)
    return Response(VehicleSerializer(vehicle).data, status=status.HTTP_201_CREATED)


@api_view(['GET', 'PUT', 'PATCH', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('trade:logistics:view')
def vehicle_detail(request, pk):
    vehicle = Vehicle.objects.select_related('carrier').filter(pk=pk).first()
    if vehicle is None:
        return _error('车辆不存在', status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        return Response(VehicleSerializer(vehicle).data)
    if not _has(request, 'trade:logistics:manage'):
        return _error('权限不足：trade:logistics:manage', status.HTTP_403_FORBIDDEN)
    if request.method == 'DELETE':
        vehicle.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
    serializer = VehicleWriteSerializer(data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        if data.get('plate_no') and data['plate_no'] != vehicle.plate_no:
            if Vehicle.objects.filter(plate_no=data['plate_no']).exists():
                raise ValueError('车牌号已存在')
            vehicle.plate_no = data['plate_no'].strip()
        if data.get('carrier_id'):
            carrier = _get(BusinessPartner, data['carrier_id'], '承运商')
            services.validate_carrier(carrier)
            vehicle.carrier = carrier
        for attr in ('vehicle_type', 'max_load', 'status'):
            if attr in data:
                setattr(vehicle, attr, data[attr])
        vehicle.full_clean()
        vehicle.save()
    except ValueError as exc:
        return _error(exc)
    return Response(VehicleSerializer(vehicle).data)


@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('trade:logistics:view')
def driver_list(request):
    if request.method == 'GET':
        qs = Driver.objects.select_related('carrier')
        carrier_id = request.GET.get('carrier_id')
        if carrier_id:
            qs = qs.filter(carrier_id=carrier_id)
        state = request.GET.get('status')
        if state:
            qs = qs.filter(status=state)
        q = request.GET.get('q', '').strip()
        if q:
            qs = qs.filter(
                Q(name__icontains=q) | Q(phone__icontains=q)
                | Q(license_no__icontains=q) | Q(carrier__name__icontains=q)
            )
        return _paginate(request, qs.order_by('name'), DriverSerializer)

    if not _has(request, 'trade:logistics:manage'):
        return _error('权限不足：trade:logistics:manage', status.HTTP_403_FORBIDDEN)
    serializer = DriverWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        carrier = _get(BusinessPartner, data['carrier_id'], '承运商')
        services.validate_carrier(carrier)
        driver = Driver.objects.create(
            carrier=carrier, name=data['name'].strip(),
            phone=data.get('phone') or '',
            id_no_masked=data.get('id_no_masked') or '',
            license_no=data.get('license_no') or '',
            status=data.get('status') or Driver.Status.ACTIVE,
        )
    except ValueError as exc:
        return _error(exc)
    return Response(DriverSerializer(driver).data, status=status.HTTP_201_CREATED)


@api_view(['GET', 'PUT', 'PATCH', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('trade:logistics:view')
def driver_detail(request, pk):
    driver = Driver.objects.select_related('carrier').filter(pk=pk).first()
    if driver is None:
        return _error('司机不存在', status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        return Response(DriverSerializer(driver).data)
    if not _has(request, 'trade:logistics:manage'):
        return _error('权限不足：trade:logistics:manage', status.HTTP_403_FORBIDDEN)
    if request.method == 'DELETE':
        driver.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
    serializer = DriverWriteSerializer(data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        if data.get('carrier_id'):
            carrier = _get(BusinessPartner, data['carrier_id'], '承运商')
            services.validate_carrier(carrier)
            driver.carrier = carrier
        for attr in ('name', 'phone', 'id_no_masked', 'license_no', 'status'):
            if attr in data:
                setattr(driver, attr, data[attr])
        driver.save()
    except ValueError as exc:
        return _error(exc)
    return Response(DriverSerializer(driver).data)


# ---------------------------------------------------------------------------
# 派车单
# ---------------------------------------------------------------------------

@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('trade:logistics:view')
def transport_order_list(request):
    if request.method == 'GET':
        qs = TransportOrder.objects.select_related(
            'delivery_order', 'carrier', 'vehicle', 'driver',
        )
        state = request.GET.get('status')
        if state:
            qs = qs.filter(status__in=[v for v in state.split(',') if v])
        delivery_id = request.GET.get('delivery_order_id')
        if delivery_id:
            qs = qs.filter(delivery_order_id=delivery_id)
        carrier_id = request.GET.get('carrier_id')
        if carrier_id:
            qs = qs.filter(carrier_id=carrier_id)
        q = request.GET.get('q', '').strip()
        if q:
            qs = qs.filter(
                Q(doc_no__icontains=q) | Q(delivery_order__doc_no__icontains=q)
                | Q(vehicle__plate_no__icontains=q)
                | Q(driver__name__icontains=q)
            )
        return _paginate(request, qs.order_by('-id'), TransportOrderSerializer)

    if not _has(request, 'trade:logistics:dispatch'):
        return _error('权限不足：trade:logistics:dispatch', status.HTTP_403_FORBIDDEN)
    serializer = TransportOrderWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        order = services.create_transport_order(
            _get(DeliveryOrder, data['delivery_order_id'], '提货单'),
            carrier=_get(BusinessPartner, data['carrier_id'], '承运商'),
            vehicle=_get(Vehicle, data['vehicle_id'], '车辆'),
            driver=_get(Driver, data['driver_id'], '司机'),
            freight_rate=data.get('freight_rate') or 0,
            freight_bearer=data.get('freight_bearer'),
            note=data.get('note') or '',
            operator=request.user,
        )
    except ValueError as exc:
        return _error(exc)
    return Response(TransportOrderSerializer(order).data,
                    status=status.HTTP_201_CREATED)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('trade:logistics:view')
def transport_order_detail(request, pk):
    order = TransportOrder.objects.select_related(
        'delivery_order', 'carrier', 'vehicle', 'driver',
    ).filter(pk=pk).first()
    if order is None:
        return _error('派车单不存在', status.HTTP_404_NOT_FOUND)
    return Response(TransportOrderSerializer(order).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('trade:logistics:dispatch')
def transport_order_action(request, pk, action):
    order = TransportOrder.objects.filter(pk=pk).first()
    if order is None:
        return _error('派车单不存在', status.HTTP_404_NOT_FOUND)
    try:
        order = services.apply_transport_action(order, action)
    except ValueError as exc:
        return _error(exc)
    return Response(TransportOrderSerializer(order).data)


# ---------------------------------------------------------------------------
# 地磅设备 / 磅单
# ---------------------------------------------------------------------------

@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('trade:weigh:view')
def weigh_device_list(request):
    if request.method == 'GET':
        qs = WeighbridgeDevice.objects.select_related('warehouse')
        is_active = request.GET.get('is_active')
        if is_active in ('0', '1'):
            qs = qs.filter(is_active=is_active == '1')
        q = request.GET.get('q', '').strip()
        if q:
            qs = qs.filter(Q(code__icontains=q) | Q(name__icontains=q))
        return _paginate(request, qs.order_by('code'), WeighbridgeDeviceSerializer)

    if not _has(request, 'trade:weigh:device'):
        return _error('权限不足：trade:weigh:device', status.HTTP_403_FORBIDDEN)
    serializer = WeighbridgeDeviceWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        if WeighbridgeDevice.objects.filter(code=data['code']).exists():
            raise ValueError('地磅设备编码已存在')
        device = WeighbridgeDevice.objects.create(
            code=data['code'], name=data['name'],
            protocol=data.get('protocol') or 'http',
            endpoint=data.get('endpoint') or '',
            adapter_code=data.get('adapter_code') or 'default',
            warehouse=_get(Warehouse, data['warehouse_id'], '仓库')
            if data.get('warehouse_id') else None,
            is_active=data.get('is_active', True),
        )
    except ValueError as exc:
        return _error(exc)
    return Response(WeighbridgeDeviceSerializer(device).data,
                    status=status.HTTP_201_CREATED)


@api_view(['GET', 'PUT', 'PATCH', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('trade:weigh:view')
def weigh_device_detail(request, pk):
    device = WeighbridgeDevice.objects.select_related('warehouse').filter(pk=pk).first()
    if device is None:
        return _error('地磅设备不存在', status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        return Response(WeighbridgeDeviceSerializer(device).data)
    if not _has(request, 'trade:weigh:device'):
        return _error('权限不足：trade:weigh:device', status.HTTP_403_FORBIDDEN)
    if request.method == 'DELETE':
        device.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
    serializer = WeighbridgeDeviceWriteSerializer(data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        if data.get('code') and data['code'] != device.code:
            if WeighbridgeDevice.objects.filter(code=data['code']).exists():
                raise ValueError('地磅设备编码已存在')
            device.code = data['code']
        for attr in ('name', 'protocol', 'endpoint', 'adapter_code', 'is_active'):
            if attr in data:
                setattr(device, attr, data[attr])
        if 'warehouse_id' in data:
            device.warehouse = _get(Warehouse, data['warehouse_id'], '仓库') \
                if data['warehouse_id'] else None
        device.save()
    except ValueError as exc:
        return _error(exc)
    return Response(WeighbridgeDeviceSerializer(device).data)


@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('trade:weigh:view')
def weigh_ticket_list(request):
    if request.method == 'GET':
        qs = WeighTicket.objects.select_related(
            'delivery_order', 'device', 'operator',
        )
        delivery_id = request.GET.get('delivery_order_id')
        if delivery_id:
            qs = qs.filter(delivery_order_id=delivery_id)
        state = request.GET.get('status')
        if state:
            qs = qs.filter(status__in=[v for v in state.split(',') if v])
        plate_no = request.GET.get('plate_no')
        if plate_no:
            qs = qs.filter(plate_no__icontains=plate_no)
        q = request.GET.get('q', '').strip()
        if q:
            qs = qs.filter(
                Q(ticket_no__icontains=q) | Q(plate_no__icontains=q)
                | Q(delivery_order__doc_no__icontains=q)
            )
        return _paginate(request, qs.order_by('-id'), WeighTicketSerializer)

    if not _has(request, 'trade:weigh:manage'):
        return _error('权限不足：trade:weigh:manage', status.HTTP_403_FORBIDDEN)
    serializer = WeighTicketWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        ticket = services.ingest_weigh_ticket(
            _get(DeliveryOrder, data['delivery_order_id'], '提货单'),
            gross_weight=data.get('gross_weight'),
            tare_weight=data.get('tare_weight'),
            device=_get(WeighbridgeDevice, data['device_id'], '地磅设备')
            if data.get('device_id') else None,
            plate_no=data.get('plate_no') or '',
            ticket_no=data.get('ticket_no') or '',
            photos=data.get('photos'),
            note=data.get('note') or '',
            operator=request.user, weighed_at=data.get('weighed_at'),
        )
    except ValueError as exc:
        return _error(exc)
    return Response(WeighTicketSerializer(ticket).data, status=status.HTTP_201_CREATED)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('trade:weigh:manage')
def weigh_ticket_action(request, pk, action):
    ticket = WeighTicket.objects.filter(pk=pk).first()
    if ticket is None:
        return _error('磅单不存在', status.HTTP_404_NOT_FOUND)
    try:
        if action == 'confirm':
            ticket = services.confirm_weigh_ticket(ticket)
        elif action == 'void':
            ticket = services.void_weigh_ticket(ticket)
        else:
            raise ValueError(f'未知磅单动作：{action}')
    except ValueError as exc:
        return _error(exc)
    return Response(WeighTicketSerializer(ticket).data)


def _weigh_callback_authorized(request):
    token = getattr(settings, 'TRADE_WEIGH_CALLBACK_TOKEN', '')
    provided = request.headers.get('X-Weigh-Token', '')
    if token and provided and hmac.compare_digest(str(token), provided):
        return True
    user = request.user
    return bool(
        user is not None and user.is_authenticated
        and _has(request, 'trade:weigh:manage')
    )


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([AllowAny])
def weighbridge_callback(request):
    """设备/中间件推送磅单：X-Weigh-Token 或具备过磅权限的登录用户。"""
    if not _weigh_callback_authorized(request):
        return Response({'detail': '需要地磅回调令牌或过磅权限'},
                        status=status.HTTP_401_UNAUTHORIZED)
    serializer = WeighbridgeCallbackSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    device = WeighbridgeDevice.objects.filter(code=data['device_code']).first()
    if device is None:
        return _error('地磅设备不存在', status.HTTP_404_NOT_FOUND)
    try:
        ticket = services.ingest_weighbridge_callback(
            device=device, plate_no=data.get('plate_no') or '',
            gross_weight=data.get('gross_weight'),
            tare_weight=data.get('tare_weight'),
            ticket_no=data.get('ticket_no') or '', photos=data.get('photos'),
            operator=request.user if request.user.is_authenticated else None,
            weighed_at=data.get('weighed_at'),
            delivery_order=_get(DeliveryOrder, data['delivery_order_id'], '提货单')
            if data.get('delivery_order_id') else None,
        )
    except ValueError as exc:
        return _error(exc)
    return Response(WeighTicketSerializer(ticket).data, status=status.HTTP_201_CREATED)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('trade:weigh:manage')
def weighbridge_poll(request):
    serializer = WeighbridgePollSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    device = WeighbridgeDevice.objects.filter(code=data['device_code']).first()
    if device is None:
        return _error('地磅设备不存在', status.HTTP_404_NOT_FOUND)
    try:
        ticket = services.poll_weighbridge(
            device,
            delivery_order=_get(DeliveryOrder, data['delivery_order_id'], '提货单'),
            ticket_no=data.get('ticket_no') or '',
            operator=request.user,
        )
    except ValueError as exc:
        return _error(exc)
    return Response(WeighTicketSerializer(ticket).data, status=status.HTTP_201_CREATED)


# ---------------------------------------------------------------------------
# 元数据（admin 下拉）
# ---------------------------------------------------------------------------

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
def meta(request):
    """大宗模块共用下拉元数据：任一 trade 查看权限即可读取。"""
    user = request.user
    if user is None or not user.is_authenticated:
        return Response({'detail': '需要身份认证'}, status=status.HTTP_401_UNAUTHORIZED)
    if not any(_has(request, key) for key in (
        'trade:contract:view', 'trade:index:view',
        'trade:agreement:view', 'trade:credit:view',
        'trade:delivery:view', 'trade:logistics:view', 'trade:weigh:view',
    )):
        return _error('权限不足：trade 模块查看权限', status.HTTP_403_FORBIDDEN)
    partners = BusinessPartner.objects.filter(
        type__in=[BusinessPartner.Type.CUSTOMER, BusinessPartner.Type.BOTH],
        is_active=True,
    ).order_by('name').values('id', 'code', 'name', 'type')
    carriers = BusinessPartner.objects.filter(
        type__in=[BusinessPartner.Type.SUPPLIER, BusinessPartner.Type.BOTH],
        is_active=True,
    ).order_by('name').values('id', 'code', 'name', 'type')
    currencies = Currency.objects.filter(is_active=True).order_by('code').values(
        'id', 'code', 'name', 'is_base',
    )
    uoms = UOM.objects.filter(is_active=True).order_by('symbol').values(
        'id', 'name', 'symbol', 'precision', 'is_base',
    )
    skus = Sku.objects.filter(is_active=True).select_related('product').order_by(
        '-created_at',
    )[:500]
    sku_rows = [
        {'id': sku.id, 'code': sku.code, 'name': sku.product.title,
         'price': str(sku.price), 'uom_id': sku.product.uom_id}
        for sku in skus
    ]
    indexes = PriceIndex.objects.filter(is_active=True).values(
        'id', 'code', 'name', 'sampling_rule',
    )
    terms = PaymentTerm.objects.order_by('name').values('id', 'name')
    warehouses = Warehouse.objects.filter(is_active=True).order_by('name').values(
        'id', 'code', 'name', 'type', 'is_default',
    )
    vehicles = Vehicle.objects.filter(status=Vehicle.Status.ACTIVE).values(
        'id', 'plate_no', 'carrier_id', 'vehicle_type', 'max_load',
    )
    drivers = Driver.objects.filter(status=Driver.Status.ACTIVE).values(
        'id', 'name', 'carrier_id', 'phone',
    )
    weigh_devices = WeighbridgeDevice.objects.filter(is_active=True).values(
        'id', 'code', 'name', 'warehouse_id',
    )
    return Response({
        'partners': list(partners), 'carriers': list(carriers),
        'currencies': list(currencies),
        'uoms': list(uoms), 'skus': sku_rows, 'indexes': list(indexes),
        'payment_terms': list(terms), 'warehouses': list(warehouses),
        'vehicles': list(vehicles), 'drivers': list(drivers),
        'weigh_devices': list(weigh_devices),
        'contract_types': [
            {'value': v, 'label': label} for v, label in TradeContract.ContractType.choices
        ],
        'pricing_modes': [
            {'value': v, 'label': label} for v, label in TradeContract.PricingMode.choices
        ],
        'delivery_modes': [
            {'value': v, 'label': label} for v, label in TradeContract.DeliveryMode.choices
        ],
        'freight_bearers': [
            {'value': v, 'label': label} for v, label in TradeContract.FreightBearer.choices
        ],
        'plan_statuses': [
            {'value': v, 'label': label} for v, label in DeliveryPlan.Status.choices
        ],
        'delivery_statuses': [
            {'value': v, 'label': label} for v, label in DeliveryOrder.Status.choices
        ],
        'transport_statuses': [
            {'value': v, 'label': label} for v, label in TransportOrder.Status.choices
        ],
        'weigh_statuses': [
            {'value': v, 'label': label} for v, label in WeighTicket.Status.choices
        ],
        'weigh_sources': [
            {'value': v, 'label': label} for v, label in WeighTicket.Source.choices
        ],
        'payment_triggers': [
            {'value': v, 'label': label} for v, label in TradePaymentNode.Trigger.choices
        ],
    })


def _has(request, key):
    from roles.services import has_permission

    return has_permission(request.user, key)