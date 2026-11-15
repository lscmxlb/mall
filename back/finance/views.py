from functools import wraps

from django.utils import timezone
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.decorators import api_view, authentication_classes
from rest_framework.response import Response

from roles.permissions import require_permission

from accounting.services import AccountingError
from partners.models import BusinessPartner

from .models import (
    AccountingProfile,
    Allocation,
    OpeningFundItem,
    OpeningInventoryItem,
    OpeningReceivablePayable,
    Payable,
    Payment,
    Receivable,
    TaxRate,
)
from .serializers import (
    AccountingProfileSerializer,
    AllocationCreateSerializer,
    AllocationSerializer,
    OpeningFundItemSerializer,
    OpeningInventoryItemSerializer,
    OpeningReceivablePayableSerializer,
    PayableDetailSerializer,
    PayablePaySerializer,
    PayablePaymentSerializer,
    PayableSerializer,
    PaymentAllocateRequestSerializer,
    PaymentCreateSerializer,
    PaymentSerializer,
    ReceivableDetailSerializer,
    ReceivableSerializer,
    TaxRateSerializer,
)
from .services import (
    allocate_payment,
    create_allocation,
    create_payment,
    register_payment,
    reverse_payment_document,
)

LOCKED_AFTER_OPEN = ('open_date', 'currency', 'costing_method')


def require_accounting(view_func):
    """建账/期初接口权限（D14 三段式）：读 finance:accounting:view，写 finance:accounting:manage。"""
    read_guard = require_permission('finance:accounting:view')
    write_guard = require_permission('finance:accounting:manage')

    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        guard = read_guard if request.method in ('GET', 'HEAD', 'OPTIONS') else write_guard
        return guard(view_func)(request, *args, **kwargs)

    return _wrapped


def _get_profile():
    profile = AccountingProfile.objects.first()
    if profile is None:
        profile = AccountingProfile.objects.create()
    return profile


def _opening_locked(profile):
    return Response({'error': '已开账，期初余额不可再修改'}, status=400) if (
        profile.status == AccountingProfile.Status.OPENED
    ) else None


@api_view(['GET', 'PATCH'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_accounting
def accounting_profile(request):
    """会计档案：查看 / 开账前修改（open_date、currency、costing_method 开账后锁定）。"""
    profile = _get_profile()
    if request.method == 'GET':
        return Response(AccountingProfileSerializer(profile).data)
    locked = [f for f in LOCKED_AFTER_OPEN if f in request.data]
    if profile.status == AccountingProfile.Status.OPENED and locked:
        return Response({'error': f'已开账，字段已锁定：{", ".join(locked)}'}, status=400)
    serializer = AccountingProfileSerializer(profile, data=request.data, partial=True)
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data)
    return Response(serializer.errors, status=400)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_accounting
def accounting_open(request):
    """确认开账：校验建账日期后置为已开账，锁定关键字段。"""
    profile = _get_profile()
    if profile.status == AccountingProfile.Status.OPENED:
        return Response({'error': '已开账，请勿重复操作'}, status=400)
    if request.data:
        serializer = AccountingProfileSerializer(profile, data=request.data, partial=True)
        if not serializer.is_valid():
            return Response(serializer.errors, status=400)
        serializer.save()
    if profile.open_date is None:
        return Response({'error': '请先填写建账日期 open_date'}, status=400)
    profile.status = AccountingProfile.Status.OPENED
    profile.opened_at = timezone.now()
    profile.save(update_fields=['status', 'opened_at', 'updated_at'])
    return Response(AccountingProfileSerializer(profile).data)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_accounting
def tax_rate_list(request):
    """适用税率表，可按纳税人身份筛选。"""
    qs = TaxRate.objects.filter(is_active=True)
    taxpayer_type = request.GET.get('taxpayer_type')
    if taxpayer_type:
        qs = qs.filter(taxpayer_type=taxpayer_type)
    data = TaxRateSerializer(qs, many=True).data
    return Response({'results': data, 'count': len(data)})


@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_accounting
def opening_inventory(request):
    """期初库存：列表 / 新增（开账前）。"""
    if request.method == 'GET':
        qs = OpeningInventoryItem.objects.select_related('warehouse', 'product', 'sku')
        serializer = OpeningInventoryItemSerializer(qs, many=True)
        return Response({'results': serializer.data, 'count': qs.count()})
    locked = _opening_locked(_get_profile())
    if locked:
        return locked
    serializer = OpeningInventoryItemSerializer(data=request.data)
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data, status=201)
    return Response(serializer.errors, status=400)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_accounting
def opening_inventory_delete(request, pk):
    """删除期初库存（开账前）。"""
    locked = _opening_locked(_get_profile())
    if locked:
        return locked
    deleted, _ = OpeningInventoryItem.objects.filter(id=pk).delete()
    if not deleted:
        return Response({'error': '记录不存在'}, status=404)
    return Response(status=204)


@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_accounting
def opening_receivable_payable(request):
    """期初应收/应付：列表 / 新增（开账前）。"""
    if request.method == 'GET':
        qs = OpeningReceivablePayable.objects.select_related('partner')
        serializer = OpeningReceivablePayableSerializer(qs, many=True)
        return Response({'results': serializer.data, 'count': qs.count()})
    locked = _opening_locked(_get_profile())
    if locked:
        return locked
    serializer = OpeningReceivablePayableSerializer(data=request.data)
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data, status=201)
    return Response(serializer.errors, status=400)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_accounting
def opening_receivable_payable_delete(request, pk):
    """删除期初应收/应付（开账前）。"""
    locked = _opening_locked(_get_profile())
    if locked:
        return locked
    deleted, _ = OpeningReceivablePayable.objects.filter(id=pk).delete()
    if not deleted:
        return Response({'error': '记录不存在'}, status=404)
    return Response(status=204)


@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_accounting
def opening_fund(request):
    """期初资金：列表 / 新增（开账前）。"""
    if request.method == 'GET':
        qs = OpeningFundItem.objects.all()
        serializer = OpeningFundItemSerializer(qs, many=True)
        return Response({'results': serializer.data, 'count': qs.count()})
    locked = _opening_locked(_get_profile())
    if locked:
        return locked
    serializer = OpeningFundItemSerializer(data=request.data)
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data, status=201)
    return Response(serializer.errors, status=400)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_accounting
def opening_fund_delete(request, pk):
    """删除期初资金（开账前）。"""
    locked = _opening_locked(_get_profile())
    if locked:
        return locked
    deleted, _ = OpeningFundItem.objects.filter(id=pk).delete()
    if not deleted:
        return Response({'error': '记录不存在'}, status=404)
    return Response(status=204)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('finance:payable:view')
def payable_list(request):
    """应付账款列表：status / partner_id / q（应付单号、供应商名）筛选。"""
    from django.db.models import Q

    qs = Payable.objects.for_user(request.user).select_related('partner', 'purchase_order')
    pay_status = request.GET.get('status')
    if pay_status:
        qs = qs.filter(status=pay_status)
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
    serializer = PayableSerializer(qs.order_by('-created_at')[start:start + page_size], many=True)
    return Response({'count': total, 'page': page, 'page_size': page_size, 'results': serializer.data})


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('finance:payable:view')
def payable_detail(request, pk):
    payable = (
        Payable.objects.for_user(request.user)
        .select_related('partner', 'purchase_order')
        .prefetch_related('payment_allocations__payment__created_by')
        .filter(pk=pk).first()
    )
    if payable is None:
        return Response({'error': '应付单不存在'}, status=404)
    return Response(PayableDetailSerializer(payable).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('finance:payable:pay')
def payable_pay(request, pk):
    """付款登记：金额不得超过未付金额。"""
    payable = Payable.objects.for_user(request.user).filter(pk=pk).first()
    if payable is None:
        return Response({'error': '应付单不存在'}, status=404)
    serializer = PayablePaySerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=400)
    data = serializer.validated_data
    try:
        payment = register_payment(
            payable, data['amount'], operator=request.user,
            method=data.get('method', 'bank'),
            paid_at=data.get('paid_at'), note=data.get('note', ''),
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=400)
    payable.refresh_from_db()
    return Response({
        'payment': PaymentSerializer(payment).data,
        'payable': PayableSerializer(payable).data,
    }, status=201)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('finance:payable:view')
def payable_payments(request, pk):
    payable = Payable.objects.for_user(request.user).filter(pk=pk).first()
    if payable is None:
        return Response({'error': '应付单不存在'}, status=404)
    serializer = PayablePaymentSerializer(
        payable.payment_allocations.select_related('payment__created_by'), many=True,
    )
    return Response({'results': serializer.data, 'count': len(serializer.data)})


def _has_key(request, permission_key):
    """方法级权限判定（同一路由 GET/POST 用不同键时）。"""
    from roles.services import has_permission

    if not request.user.is_authenticated:
        return Response({'detail': '需要身份认证'}, status=401)
    if not has_permission(request.user, permission_key):
        return Response(
            {'detail': f'权限不足：{permission_key}', 'permission': permission_key}, status=403,
        )
    return None


def _paginate(request, queryset, serializer_class):
    page = max(int(request.GET.get('page', 1)), 1)
    page_size = min(max(int(request.GET.get('page_size', 20)), 1), 200)
    start = (page - 1) * page_size
    total = queryset.count()
    data = serializer_class(queryset[start:start + page_size], many=True).data
    return Response({'count': total, 'page': page, 'page_size': page_size, 'results': data})


def _resolve_partner(partner_id):
    partner = BusinessPartner.objects.filter(pk=partner_id).first()
    if partner is None:
        raise ValueError('往来单位不存在')
    return partner


def _resolve_currency(currency_id):
    if not currency_id:
        return None
    from common_doc.models import Currency

    currency = Currency.objects.filter(pk=currency_id).first()
    if currency is None:
        raise ValueError('币种不存在')
    return currency


def _allocation_specs(user, direction, raw_rows):
    specs = []
    for raw in raw_rows or ():
        if direction == Payment.Direction.RECEIVE:
            receivable = Receivable.objects.for_user(user).filter(pk=raw.get('receivable')).first()
            if receivable is None:
                raise ValueError('应收账款不存在')
            specs.append({
                'receivable': receivable,
                'amount': raw.get('amount'),
                'discount_amount': raw.get('discount_amount') or 0,
            })
        else:
            payable = Payable.objects.for_user(user).filter(pk=raw.get('payable')).first()
            if payable is None:
                raise ValueError('应付账款不存在')
            specs.append({
                'payable': payable,
                'amount': raw.get('amount'),
                'discount_amount': raw.get('discount_amount') or 0,
            })
    return specs


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('finance:receivable:view')
def receivable_list(request):
    """应收账款列表：status / partner_id / q 筛选。"""
    from django.db.models import Q

    qs = Receivable.objects.for_user(request.user).select_related('partner', 'sales_invoice')
    status_filter = request.GET.get('status')
    if status_filter:
        qs = qs.filter(status=status_filter)
    partner_id = request.GET.get('partner_id')
    if partner_id:
        qs = qs.filter(partner_id=partner_id)
    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(Q(code__icontains=q) | Q(partner__name__icontains=q))
    return _paginate(request, qs.order_by('-created_at', '-id'), ReceivableSerializer)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('finance:receivable:view')
def receivable_detail(request, pk):
    receivable = (
        Receivable.objects.for_user(request.user)
        .select_related('partner', 'sales_invoice')
        .prefetch_related('payment_allocations__payment__created_by')
        .filter(pk=pk).first()
    )
    if receivable is None:
        return Response({'error': '应收单不存在'}, status=404)
    return Response(ReceivableDetailSerializer(receivable).data)


@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
def payment_list(request):
    """收付款：列表（finance:payment:view）/ 登记（finance:payment:create）。"""
    if request.method == 'GET':
        denied = _has_key(request, 'finance:payment:view')
        if denied is not None:
            return denied
        qs = (
            Payment.objects.for_user(request.user)
            .select_related('partner')
            .prefetch_related('allocations__receivable', 'allocations__payable')
        )
        for field in ('direction', 'method', 'doc_status'):
            value = request.GET.get(field)
            if value:
                qs = qs.filter(**{field: value})
        partner_id = request.GET.get('partner_id')
        if partner_id:
            qs = qs.filter(partner_id=partner_id)
        return _paginate(request, qs.order_by('-created_at', '-id'), PaymentSerializer)

    denied = _has_key(request, 'finance:payment:create')
    if denied is not None:
        return denied
    serializer = PaymentCreateSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=400)
    data = serializer.validated_data
    try:
        partner = _resolve_partner(data['partner'])
        currency = _resolve_currency(data.get('currency'))
        allocations = _allocation_specs(
            request.user, data['direction'], data.get('allocations'),
        )
        payment = create_payment(
            direction=data['direction'],
            partner=partner,
            amount=data['amount'],
            method=data.get('method') or Payment.Method.BANK,
            doc_date=data.get('doc_date'),
            operator=request.user,
            currency=currency,
            conversion_rate=data.get('conversion_rate'),
            reference=data.get('reference', ''),
            note=data.get('note', ''),
            allocations=allocations,
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=400)
    return Response(PaymentSerializer(payment).data, status=201)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('finance:payment:view')
def payment_detail(request, pk):
    payment = (
        Payment.objects.for_user(request.user)
        .select_related('partner')
        .prefetch_related('allocations__receivable', 'allocations__payable')
        .filter(pk=pk).first()
    )
    if payment is None:
        return Response({'error': '收付款单不存在'}, status=404)
    return Response(PaymentSerializer(payment).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('finance:payment:allocate')
def payment_allocate(request, pk):
    """预收/预付后续核销：追加核销行并重过账。"""
    payment = Payment.objects.for_user(request.user).filter(pk=pk).first()
    if payment is None:
        return Response({'error': '收付款单不存在'}, status=404)
    serializer = PaymentAllocateRequestSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=400)
    try:
        allocations = _allocation_specs(
            request.user, payment.direction, serializer.validated_data['allocations'],
        )
        payment = allocate_payment(payment, allocations, operator=request.user)
    except (ValueError, AccountingError) as exc:
        return Response({'error': str(exc)}, status=400)
    return Response(PaymentSerializer(payment).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('finance:payment:reverse')
def payment_reverse(request, pk):
    payment = Payment.objects.for_user(request.user).filter(pk=pk).first()
    if payment is None:
        return Response({'error': '收付款单不存在'}, status=404)
    try:
        payment = reverse_payment_document(payment, operator=request.user)
    except (ValueError, AccountingError) as exc:
        return Response({'error': str(exc)}, status=400)
    return Response(PaymentSerializer(payment).data)


@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
def allocation_list(request):
    """手工核销单：列表（finance:allocation:view）/ 新建（finance:allocation:create）。"""
    if request.method == 'GET':
        denied = _has_key(request, 'finance:allocation:view')
        if denied is not None:
            return denied
        qs = (
            Allocation.objects.for_user(request.user)
            .select_related('partner')
            .prefetch_related('lines__receivable', 'lines__payable')
        )
        partner_id = request.GET.get('partner_id')
        if partner_id:
            qs = qs.filter(partner_id=partner_id)
        return _paginate(request, qs.order_by('-created_at', '-id'), AllocationSerializer)

    denied = _has_key(request, 'finance:allocation:create')
    if denied is not None:
        return denied
    serializer = AllocationCreateSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=400)
    data = serializer.validated_data
    try:
        partner = _resolve_partner(data['partner'])
        currency = _resolve_currency(data.get('currency'))
        lines = []
        for raw in data['lines']:
            line = {'amount': raw.get('amount')}
            if raw.get('payable'):
                line['payable'] = Payable.objects.for_user(request.user).filter(pk=raw['payable']).first()
                if line['payable'] is None:
                    return Response({'error': '应付账款不存在'}, status=400)
            elif raw.get('receivable'):
                line['receivable'] = (
                    Receivable.objects.for_user(request.user).filter(pk=raw['receivable']).first()
                )
                if line['receivable'] is None:
                    return Response({'error': '应收账款不存在'}, status=400)
            lines.append(line)
        allocation = create_allocation(
            partner=partner,
            lines=lines,
            doc_date=data.get('doc_date'),
            operator=request.user,
            currency=currency,
            note=data.get('note', ''),
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=400)
    return Response(AllocationSerializer(allocation).data, status=201)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('finance:allocation:view')
def allocation_detail(request, pk):
    allocation = (
        Allocation.objects.for_user(request.user)
        .select_related('partner')
        .prefetch_related('lines__receivable', 'lines__payable')
        .filter(pk=pk).first()
    )
    if allocation is None:
        return Response({'error': '核销单不存在'}, status=404)
    return Response(AllocationSerializer(allocation).data)
