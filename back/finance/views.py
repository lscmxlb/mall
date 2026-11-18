from functools import wraps

from django.db.models import Q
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
    Bank,
    BankAccount,
    BankStatement,
    BankStatementLine,
    Cash,
    CashBook,
    Dunning,
    DunningRun,
    DunningRunLine,
    Fund,
    FundUsage,
    OpeningFundItem,
    OpeningInventoryItem,
    OpeningReceivablePayable,
    Payable,
    Payment,
    PaymentTerm,
    Receivable,
    Tax,
    TaxCategory,
    TaxDeclaration,
)
from .serializers import (
    AccountingProfileSerializer,
    AllocationCreateSerializer,
    AllocationSerializer,
    BankAccountCreateSerializer,
    BankAccountSerializer,
    BankCreateSerializer,
    BankSerializer,
    BankStatementAutoMatchSerializer,
    BankStatementDetailSerializer,
    BankStatementImportSerializer,
    BankStatementLineSerializer,
    BankStatementMatchSerializer,
    BankStatementSerializer,
    CashBookCreateSerializer,
    CashBookSerializer,
    CashCreateSerializer,
    CashSerializer,
    DunningRunDetailSerializer,
    DunningRunSerializer,
    DunningSerializer,
    FundSerializer,
    FundUsageSerializer,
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
    PaymentTermSerializer,
    ReceivableDetailSerializer,
    ReceivableSerializer,
    TaxCategorySerializer,
    TaxDeclarationSerializer,
    TaxSerializer,
)
from .services import (
    CashError,
    allocate_payment,
    create_allocation,
    create_cash,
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
    """适用税率表，可按纳税人身份/税种方向筛选。"""
    qs = Tax.objects.select_related('category').filter(is_active=True)
    taxpayer_type = request.GET.get('taxpayer_type')
    if taxpayer_type:
        qs = qs.filter(taxpayer_type=taxpayer_type)
    tax_type = request.GET.get('tax_type')
    if tax_type:
        qs = qs.filter(tax_type__in=[tax_type, Tax.Type.BOTH])
    data = TaxSerializer(qs, many=True).data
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


def _resolve_bank_account(bank_account_id):
    if not bank_account_id:
        return None
    account = BankAccount.objects.select_related('gl_account').filter(pk=bank_account_id).first()
    if account is None:
        raise ValueError('银行账户不存在')
    return account


def _resolve_account(account_id):
    from accounting.models import Account

    account = Account.objects.filter(pk=account_id).first()
    if account is None:
        raise ValueError('会计科目不存在')
    return account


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
    """应收账款列表：status / partner_id / mall_order / q 筛选。"""
    from django.db.models import Q

    qs = Receivable.objects.for_user(request.user).select_related(
        'partner', 'sales_invoice', 'mall_order',
    )
    status_filter = request.GET.get('status')
    if status_filter:
        qs = qs.filter(status=status_filter)
    partner_id = request.GET.get('partner_id')
    if partner_id:
        qs = qs.filter(partner_id=partner_id)
    mall_order = request.GET.get('mall_order')
    if mall_order:
        qs = qs.filter(mall_order_id=mall_order)
    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(
            Q(code__icontains=q) | Q(partner__name__icontains=q)
            | Q(mall_order__order_number__icontains=q)
        )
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
            .select_related('partner', 'fund')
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
        bank_account = _resolve_bank_account(data.get('bank_account'))
        fund = None
        if data.get('fund'):
            denied = _has_key(request, 'finance:fund:use')
            if denied is not None:
                return denied
            fund = Fund.objects.filter(pk=data['fund']).first()
            if fund is None:
                raise ValueError('专款基金不存在')
        allocations = _allocation_specs(
            request.user, data['direction'], data.get('allocations'),
        )
        payment = create_payment(
            direction=data['direction'],
            partner=partner,
            amount=data['amount'],
            method=data.get('method') or Payment.Method.BANK,
            bank_account=bank_account,
            fund=fund,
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
        .select_related('partner', 'fund')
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


@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
def bank_list(request):
    """银行主数据：列表（finance:bank:view）/ 新建（finance:bank:manage）。"""
    if request.method == 'GET':
        denied = _has_key(request, 'finance:bank:view')
        if denied is not None:
            return denied
        qs = Bank.objects.order_by('code')
        q = request.GET.get('q')
        if q:
            from django.db.models import Q

            qs = qs.filter(Q(code__icontains=q) | Q(name__icontains=q))
        return Response({'results': BankSerializer(qs, many=True).data, 'count': qs.count()})

    denied = _has_key(request, 'finance:bank:manage')
    if denied is not None:
        return denied
    serializer = BankCreateSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=400)
    bank = serializer.save()
    return Response(BankSerializer(bank).data, status=201)


@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
def bank_account_list(request):
    """银行账户：列表 / 新建（余额过账到指定明细科目）。"""
    if request.method == 'GET':
        denied = _has_key(request, 'finance:bank:view')
        if denied is not None:
            return denied
        qs = BankAccount.objects.select_related('bank', 'currency', 'gl_account').order_by('code')
        if request.GET.get('is_active') in ('true', 'false'):
            qs = qs.filter(is_active=request.GET['is_active'] == 'true')
        return Response({
            'results': BankAccountSerializer(qs, many=True).data, 'count': qs.count(),
        })

    denied = _has_key(request, 'finance:bank:manage')
    if denied is not None:
        return denied
    serializer = BankAccountCreateSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=400)
    account = serializer.save()
    return Response(BankAccountSerializer(account).data, status=201)


@api_view(['GET', 'PATCH'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
def bank_account_detail(request, pk):
    denied = _has_key(
        request, 'finance:bank:view' if request.method == 'GET' else 'finance:bank:manage',
    )
    if denied is not None:
        return denied
    account = BankAccount.objects.select_related('bank', 'currency', 'gl_account').filter(pk=pk).first()
    if account is None:
        return Response({'error': '银行账户不存在'}, status=404)
    if request.method == 'GET':
        return Response(BankAccountSerializer(account).data)
    serializer = BankAccountCreateSerializer(account, data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=400)
    account = serializer.save()
    return Response(BankAccountSerializer(account).data)


@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
def cash_book_list(request):
    """现金账户：列表 / 新建。"""
    if request.method == 'GET':
        denied = _has_key(request, 'finance:bank:view')
        if denied is not None:
            return denied
        qs = CashBook.objects.select_related('gl_account', 'currency').order_by('code')
        return Response({'results': CashBookSerializer(qs, many=True).data, 'count': qs.count()})

    denied = _has_key(request, 'finance:bank:manage')
    if denied is not None:
        return denied
    serializer = CashBookCreateSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=400)
    book = serializer.save()
    return Response(CashBookSerializer(book).data, status=201)


@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
def bank_statement_list(request):
    """银行对账单：列表（bank:view）/ 导入（bank:manage），支持 rows 或 csv_text。"""
    if request.method == 'GET':
        denied = _has_key(request, 'finance:bankstatement:view')
        if denied is not None:
            return denied
        qs = BankStatement.objects.select_related('bank_account').order_by('-statement_date', '-id')
        for field in ('bank_account', 'status'):
            value = request.GET.get(field)
            if value:
                qs = qs.filter(**{field: value})
        return _paginate(request, qs, BankStatementSerializer)

    denied = _has_key(request, 'finance:bank:manage')
    if denied is not None:
        return denied
    from core.services import next_number

    from .bank_services import BankError, import_bank_statement

    serializer = BankStatementImportSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=400)
    data = serializer.validated_data
    account = BankAccount.objects.filter(pk=data['bank_account']).first()
    if account is None:
        return Response({'error': '银行账户不存在'}, status=400)
    try:
        statement = import_bank_statement(
            bank_account=account,
            statement_no=data.get('statement_no') or next_number('bank_statement'),
            statement_date=data['statement_date'],
            begin_balance=data.get('begin_balance') or 0,
            end_balance=data.get('end_balance') or 0,
            rows=data.get('rows') or None,
            csv_text=data.get('csv_text') or '',
            ofx_text=data.get('ofx_text') or '',
            note=data.get('note', ''),
            operator=request.user,
        )
    except BankError as exc:
        return Response({'error': str(exc)}, status=400)
    statement = BankStatement.objects.select_related('bank_account').get(pk=statement.pk)
    return Response(BankStatementDetailSerializer(statement).data, status=201)


def _statement_or_404(pk):
    return (
        BankStatement.objects.select_related('bank_account__gl_account')
        .prefetch_related('lines__payment__partner')
        .filter(pk=pk).first()
    )


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('finance:bankstatement:view')
def bank_statement_detail(request, pk):
    statement = _statement_or_404(pk)
    if statement is None:
        return Response({'error': '对账单不存在'}, status=404)
    return Response(BankStatementDetailSerializer(statement).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('finance:bank:match')
def bank_statement_auto_match(request, pk):
    from .bank_services import BankError, auto_match_statement

    statement = BankStatement.objects.filter(pk=pk).first()
    if statement is None:
        return Response({'error': '对账单不存在'}, status=404)
    serializer = BankStatementAutoMatchSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=400)
    try:
        result = auto_match_statement(statement, serializer.validated_data['window_days'])
    except BankError as exc:
        return Response({'error': str(exc)}, status=400)
    statement = _statement_or_404(pk)
    return Response({
        **result,
        'statement': BankStatementDetailSerializer(statement).data,
    })


def _line_or_404(statement, line_id):
    return BankStatementLine.objects.select_related('statement').filter(
        pk=line_id, statement=statement,
    ).first()


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('finance:bank:match')
def bank_statement_line_match(request, pk, line_id):
    from .bank_services import BankError, match_statement_line

    statement = BankStatement.objects.filter(pk=pk).first()
    if statement is None:
        return Response({'error': '对账单不存在'}, status=404)
    line = _line_or_404(statement, line_id)
    if line is None:
        return Response({'error': '对账单明细不存在'}, status=404)
    serializer = BankStatementMatchSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=400)
    payment = Payment.objects.filter(pk=serializer.validated_data['payment']).first()
    if payment is None:
        return Response({'error': '收付款单不存在'}, status=400)
    try:
        match_statement_line(line, payment, operator=request.user)
    except BankError as exc:
        return Response({'error': str(exc)}, status=400)
    statement = _statement_or_404(pk)
    return Response(BankStatementDetailSerializer(statement).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('finance:bank:match')
def bank_statement_line_unmatch(request, pk, line_id):
    from .bank_services import unmatch_statement_line

    statement = BankStatement.objects.filter(pk=pk).first()
    if statement is None:
        return Response({'error': '对账单不存在'}, status=404)
    line = _line_or_404(statement, line_id)
    if line is None:
        return Response({'error': '对账单明细不存在'}, status=404)
    unmatch_statement_line(line)
    statement = _statement_or_404(pk)
    return Response(BankStatementDetailSerializer(statement).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('finance:bank:match')
def bank_statement_line_ignore(request, pk, line_id):
    from .bank_services import ignore_statement_line

    statement = BankStatement.objects.filter(pk=pk).first()
    if statement is None:
        return Response({'error': '对账单不存在'}, status=404)
    line = _line_or_404(statement, line_id)
    if line is None:
        return Response({'error': '对账单明细不存在'}, status=404)
    ignore_statement_line(line)
    statement = _statement_or_404(pk)
    return Response(BankStatementDetailSerializer(statement).data)


@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
def cash_list(request):
    """现金单据：列表（cash:view）/ 登记（cash:create）。"""
    if request.method == 'GET':
        denied = _has_key(request, 'finance:cash:view')
        if denied is not None:
            return denied
        qs = Cash.objects.for_user(request.user).select_related('cash_book').prefetch_related(
            'lines__account', 'lines__partner',
        )
        for field in ('cash_book', 'doc_status'):
            value = request.GET.get(field)
            if value:
                qs = qs.filter(**{field: value})
        return _paginate(request, qs.order_by('-doc_date', '-id'), CashSerializer)

    denied = _has_key(request, 'finance:cash:create')
    if denied is not None:
        return denied
    serializer = CashCreateSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=400)
    data = serializer.validated_data
    book = CashBook.objects.select_related('gl_account').filter(pk=data['cash_book']).first()
    if book is None:
        return Response({'error': '现金账户不存在'}, status=400)
    lines = []
    try:
        for raw in data['lines']:
            lines.append({
                'kind': raw.get('kind'),
                'account': _resolve_account(raw.get('account')),
                'amount': raw.get('amount'),
                'description': raw.get('description', ''),
                'partner': _resolve_partner(raw['partner']) if raw.get('partner') else None,
            })
        cash = create_cash(
            cash_book=book,
            lines=lines,
            doc_date=data.get('doc_date'),
            description=data.get('description', ''),
            operator=request.user,
        )
    except CashError as exc:
        return Response({'error': str(exc)}, status=400)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=400)
    return Response(CashSerializer(cash).data, status=201)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('finance:cash:view')
def cash_detail(request, pk):
    cash = (
        Cash.objects.for_user(request.user)
        .select_related('cash_book')
        .prefetch_related('lines__account', 'lines__partner')
        .filter(pk=pk).first()
    )
    if cash is None:
        return Response({'error': '现金单据不存在'}, status=404)
    return Response(CashSerializer(cash).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('finance:cash:create')
def cash_action(request, pk):
    """现金单据动作：complete / reverse。"""
    from common_doc.doc_status import DocAction
    from common_doc.engine import apply_action
    from common_doc.exceptions import DocActionError

    cash = Cash.objects.for_user(request.user).filter(pk=pk).first()
    if cash is None:
        return Response({'error': '现金单据不存在'}, status=404)
    action = request.data.get('action')
    if action == DocAction.REVERSE:
        denied = _has_key(request, 'finance:cash:reverse')
        if denied is not None:
            return denied
    if action not in (DocAction.COMPLETE, DocAction.REVERSE):
        return Response({'error': '不支持的现金单据动作'}, status=400)
    try:
        cash = apply_action(cash, action, operator=request.user)
    except (DocActionError, AccountingError) as exc:
        return Response({'error': str(exc)}, status=400)
    cash.refresh_from_db()
    return Response(CashSerializer(cash).data)


@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
def tax_category_list(request):
    if request.method == 'GET':
        denied = _has_key(request, 'finance:tax:view')
        if denied is not None:
            return denied
        qs = TaxCategory.objects.order_by('code')
        return Response({
            'results': TaxCategorySerializer(qs, many=True).data, 'count': qs.count(),
        })

    denied = _has_key(request, 'finance:tax:manage')
    if denied is not None:
        return denied
    serializer = TaxCategorySerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=400)
    category = serializer.save()
    return Response(TaxCategorySerializer(category).data, status=201)


@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
def tax_list(request):
    """税种：列表 / 新建。"""
    if request.method == 'GET':
        denied = _has_key(request, 'finance:tax:view')
        if denied is not None:
            return denied
        qs = Tax.objects.select_related('category').order_by('taxpayer_type', 'sort', 'id')
        tax_type = request.GET.get('tax_type')
        if tax_type:
            qs = qs.filter(tax_type__in=[tax_type, Tax.Type.BOTH])
        for field in ('taxpayer_type', 'category'):
            value = request.GET.get(field)
            if value:
                qs = qs.filter(**{field: value})
        if request.GET.get('is_active') in ('true', 'false'):
            qs = qs.filter(is_active=request.GET['is_active'] == 'true')
        return Response({'results': TaxSerializer(qs, many=True).data, 'count': qs.count()})

    denied = _has_key(request, 'finance:tax:manage')
    if denied is not None:
        return denied
    serializer = TaxSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=400)
    tax = serializer.save()
    return Response(TaxSerializer(tax).data, status=201)


@api_view(['GET', 'PATCH'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
def tax_detail(request, pk):
    denied = _has_key(
        request, 'finance:tax:view' if request.method == 'GET' else 'finance:tax:manage',
    )
    if denied is not None:
        return denied
    tax = Tax.objects.select_related('category').filter(pk=pk).first()
    if tax is None:
        return Response({'error': '税种不存在'}, status=404)
    if request.method == 'GET':
        return Response(TaxSerializer(tax).data)
    serializer = TaxSerializer(tax, data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=400)
    tax = serializer.save()
    return Response(TaxSerializer(tax).data)


@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
def tax_declaration_list(request):
    """税务申报：列表（tax:view）/ 按期间生成（tax:declare）。"""
    if request.method == 'GET':
        denied = _has_key(request, 'finance:tax:view')
        if denied is not None:
            return denied
        qs = TaxDeclaration.objects.select_related('period').prefetch_related(
            'lines__tax',
        ).order_by('-period__year', '-period__period_no', 'declaration_type')
        if request.GET.get('period'):
            qs = qs.filter(period_id=request.GET['period'])
        if request.GET.get('year'):
            qs = qs.filter(period__year=request.GET['year'])
        return Response({
            'results': TaxDeclarationSerializer(qs, many=True).data, 'count': qs.count(),
        })

    denied = _has_key(request, 'finance:tax:declare')
    if denied is not None:
        return denied
    from accounting.models import Period

    from .tax_services import TaxError, generate_tax_declaration, period_tax_summary

    period = Period.objects.filter(pk=request.data.get('period')).first()
    if period is None:
        return Response({'error': '会计期间不存在'}, status=400)
    declaration_type = request.data.get('declaration_type')
    try:
        declaration = generate_tax_declaration(
            period, declaration_type, operator=request.user,
            note=request.data.get('note', ''),
        )
    except TaxError as exc:
        return Response({'error': str(exc)}, status=400)
    return Response({
        'declaration': TaxDeclarationSerializer(declaration).data,
        'summary': period_tax_summary(period),
    }, status=201)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('finance:tax:view')
def tax_declaration_detail(request, pk):
    declaration = TaxDeclaration.objects.select_related('period').prefetch_related(
        'lines__tax',
    ).filter(pk=pk).first()
    if declaration is None:
        return Response({'error': '申报单不存在'}, status=404)
    return Response(TaxDeclarationSerializer(declaration).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('finance:tax:declare')
def tax_declaration_file(request, pk):
    from .tax_services import TaxError, file_tax_declaration

    declaration = TaxDeclaration.objects.filter(pk=pk).first()
    if declaration is None:
        return Response({'error': '申报单不存在'}, status=404)
    try:
        declaration = file_tax_declaration(declaration, operator=request.user)
    except TaxError as exc:
        return Response({'error': str(exc)}, status=400)
    return Response(TaxDeclarationSerializer(declaration).data)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('finance:tax:view')
def tax_summary(request):
    from accounting.models import Period

    from .tax_services import period_tax_summary

    period = Period.objects.filter(pk=request.GET.get('period')).first()
    if period is None:
        return Response({'error': '会计期间不存在'}, status=400)
    return Response(period_tax_summary(period))



# ---------------------------------------------------------------- 报表 / 催收（M1-6）


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('accounting:report:view')
def aging_report_view(request):
    from datetime import date

    from .aging import aging_report

    direction = request.query_params.get('direction') or 'receivable'
    if direction not in ('receivable', 'payable'):
        return Response({'error': 'direction 只能是 receivable / payable'}, status=400)
    as_of = date.today()
    if request.query_params.get('as_of'):
        try:
            as_of = date.fromisoformat(request.query_params['as_of'])
        except ValueError:
            return Response({'error': 'as_of 日期格式不正确'}, status=400)
    org = None
    if request.query_params.get('org'):
        from roles.models import Org

        org = Org.objects.filter(pk=request.query_params['org']).first()
        if org is None:
            return Response({'error': '组织不存在'}, status=400)
    return Response(aging_report(direction=direction, as_of=as_of, org=org))


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('finance:dunning:view')
def dunning_list(request):
    qs = Dunning.objects.all()
    return Response({'results': DunningSerializer(qs, many=True).data, 'count': qs.count()})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('finance:dunning:manage')
def dunning_create(request):
    serializer = DunningSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=400)
    serializer.save()
    return Response(serializer.data, status=201)


@api_view(['GET', 'PATCH', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
def dunning_detail(request, pk):
    denied = _has_key(
        request, 'finance:dunning:view' if request.method == 'GET' else 'finance:dunning:manage',
    )
    if denied is not None:
        return denied
    dunning = Dunning.objects.filter(pk=pk).first()
    if dunning is None:
        return Response({'error': '催收级别不存在'}, status=404)
    if request.method == 'GET':
        return Response(DunningSerializer(dunning).data)
    if request.method == 'DELETE':
        if DunningRun.objects.filter(dunning=dunning).exists():
            return Response({'error': '该级别已有催收批次，不能删除，请改为停用'}, status=400)
        dunning.delete()
        return Response(status=204)
    serializer = DunningSerializer(dunning, data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=400)
    serializer.save()
    return Response(serializer.data)


@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
def dunning_run_list(request):
    """催收批次：列表 / 执行催收。"""
    if request.method == 'GET':
        denied = _has_key(request, 'finance:dunning:view')
        if denied is not None:
            return denied
        qs = DunningRun.objects.select_related('dunning', 'created_by').all()
        return Response({
            'results': DunningRunSerializer(qs, many=True).data, 'count': qs.count(),
        })

    denied = _has_key(request, 'finance:dunning:run')
    if denied is not None:
        return denied
    from datetime import date

    from .dunning import DunningError, run_dunning

    as_of = date.today()
    if request.data.get('as_of_date'):
        try:
            as_of = date.fromisoformat(request.data['as_of_date'])
        except ValueError:
            return Response({'error': 'as_of_date 日期格式不正确'}, status=400)
    dunning = None
    if request.data.get('dunning'):
        dunning = Dunning.objects.filter(pk=request.data['dunning']).first()
        if dunning is None:
            return Response({'error': '催收级别不存在'}, status=400)
    org = None
    if request.data.get('org'):
        from roles.models import Org

        org = Org.objects.filter(pk=request.data['org']).first()
        if org is None:
            return Response({'error': '组织不存在'}, status=400)
    try:
        run = run_dunning(as_of=as_of, dunning=dunning, org=org, operator=request.user)
    except DunningError as exc:
        return Response({'error': str(exc)}, status=400)
    return Response(DunningRunSerializer(run).data, status=201)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('finance:dunning:view')
def dunning_run_detail(request, pk):
    run = DunningRun.objects.select_related('dunning', 'created_by').filter(pk=pk).first()
    if run is None:
        return Response({'error': '催收批次不存在'}, status=404)
    return Response(DunningRunDetailSerializer(run).data)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('finance:dunning:view')
def dunning_run_letter(request, pk):
    from django.http import HttpResponse

    from .dunning import letter_document

    run = DunningRun.objects.filter(pk=pk).first()
    if run is None:
        return Response({'error': '催收批次不存在'}, status=404)
    line = None
    line_id = request.query_params.get('line')
    if line_id:
        line = DunningRunLine.objects.filter(pk=line_id, run=run).first()
        if line is None:
            return Response({'error': '催收明细不存在'}, status=404)
    text = letter_document(run, line)
    return HttpResponse(text, content_type='text/plain; charset=utf-8')


# ---------------------------------------------------------------- 专款基金


@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
def fund_list(request):
    """专款基金：列表（finance:fund:view）/ 新建（finance:fund:manage）。"""
    if request.method == 'GET':
        denied = _has_key(request, 'finance:fund:view')
        if denied is not None:
            return denied
        qs = Fund.objects.select_related('currency', 'org', 'partner').all()
        status_value = request.GET.get('status')
        if status_value:
            qs = qs.filter(status=status_value)
        search = (request.GET.get('search') or '').strip()
        if search:
            qs = qs.filter(Q(code__icontains=search) | Q(name__icontains=search))
        return _paginate(request, qs.order_by('-created_at', '-id'), FundSerializer)

    denied = _has_key(request, 'finance:fund:manage')
    if denied is not None:
        return denied
    serializer = FundSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=400)
    fund = serializer.save(created_by=request.user)
    return Response(FundSerializer(fund).data, status=201)


@api_view(['GET', 'PUT', 'PATCH', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('finance:fund:view')
def fund_detail(request, pk):
    fund = Fund.objects.select_related('currency', 'org', 'partner').filter(pk=pk).first()
    if fund is None:
        return Response({'error': '专款基金不存在'}, status=404)
    if request.method == 'GET':
        return Response(FundSerializer(fund).data)
    denied = _has_key(request, 'finance:fund:manage')
    if denied is not None:
        return denied
    if request.method == 'DELETE':
        if fund.payments.exists() or fund.usages.exists():
            return Response({'error': '基金已有付款占用，不能删除，可关闭后停用'}, status=400)
        fund.delete()
        return Response(status=204)
    serializer = FundSerializer(fund, data=request.data, partial=request.method == 'PATCH')
    if not serializer.is_valid():
        return Response(serializer.errors, status=400)
    return Response(FundSerializer(serializer.save()).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('finance:fund:manage')
def fund_action(request, pk):
    fund = Fund.objects.filter(pk=pk).first()
    if fund is None:
        return Response({'error': '专款基金不存在'}, status=404)
    action = request.data.get('action')
    if action == 'close':
        fund.status = Fund.Status.CLOSED
    elif action == 'reopen':
        fund.status = Fund.Status.ACTIVE
    else:
        return Response({'error': f'不支持的动作：{action}'}, status=400)
    fund.save(update_fields=['status', 'updated_at'])
    return Response(FundSerializer(fund).data)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('finance:fund:view')
def fund_usages(request, pk):
    fund = Fund.objects.filter(pk=pk).first()
    if fund is None:
        return Response({'error': '专款基金不存在'}, status=404)
    qs = FundUsage.objects.select_related('payment', 'fund').filter(fund=fund)
    return _paginate(request, qs.order_by('-created_at', '-id'), FundUsageSerializer)


# ---------------------------------------------------------------------------
# 账期主数据（M3）
# ---------------------------------------------------------------------------

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('finance:payment_term:view')
def payment_term_list(request):
    qs = PaymentTerm.objects.all()
    active = request.GET.get('is_active')
    if active in ('0', '1'):
        qs = qs.filter(is_active=active == '1')
    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(Q(code__icontains=q) | Q(name__icontains=q))
    return _paginate(request, qs, PaymentTermSerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('finance:payment_term:create')
def payment_term_create(request):
    serializer = PaymentTermSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=400)
    return Response(PaymentTermSerializer(serializer.save()).data, status=201)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('finance:payment_term:view')
def payment_term_detail(request, pk):
    term = PaymentTerm.objects.filter(pk=pk).first()
    if term is None:
        return Response({'error': '账期不存在'}, status=404)
    return Response(PaymentTermSerializer(term).data)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('finance:payment_term:update')
def payment_term_update(request, pk):
    term = PaymentTerm.objects.filter(pk=pk).first()
    if term is None:
        return Response({'error': '账期不存在'}, status=404)
    serializer = PaymentTermSerializer(term, data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=400)
    return Response(PaymentTermSerializer(serializer.save()).data)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('finance:payment_term:delete')
def payment_term_delete(request, pk):
    term = PaymentTerm.objects.filter(pk=pk).first()
    if term is None:
        return Response({'error': '账期不存在'}, status=404)
    term.delete()
    return Response({'message': '删除成功'})
