from functools import wraps

from django.utils import timezone
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.decorators import api_view, authentication_classes
from rest_framework.response import Response

from roles.permissions import require_permission

from .models import (
    AccountingProfile,
    OpeningFundItem,
    OpeningInventoryItem,
    OpeningReceivablePayable,
    Payable,
    PayablePayment,
    TaxRate,
)
from .serializers import (
    AccountingProfileSerializer,
    OpeningFundItemSerializer,
    OpeningInventoryItemSerializer,
    OpeningReceivablePayableSerializer,
    PayableDetailSerializer,
    PayablePaySerializer,
    PayablePaymentSerializer,
    PayableSerializer,
    TaxRateSerializer,
)
from .services import register_payment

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
        .select_related('partner', 'purchase_order').prefetch_related('payments').filter(pk=pk).first()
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
        'payment': PayablePaymentSerializer(payment).data,
        'payable': PayableSerializer(payable).data,
    }, status=201)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('finance:payable:view')
def payable_payments(request, pk):
    payable = Payable.objects.for_user(request.user).filter(pk=pk).first()
    if payable is None:
        return Response({'error': '应付单不存在'}, status=404)
    serializer = PayablePaymentSerializer(payable.payments.select_related('operator'), many=True)
    return Response({'results': serializer.data, 'count': len(serializer.data)})


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('finance:payable:view')
def payment_list(request):
    """付款流水列表：payable_id / partner_id / method 筛选。"""
    qs = PayablePayment.objects.for_user(request.user).select_related('payable', 'payable__partner', 'operator')
    payable_id = request.GET.get('payable_id')
    if payable_id:
        qs = qs.filter(payable_id=payable_id)
    partner_id = request.GET.get('partner_id')
    if partner_id:
        qs = qs.filter(payable__partner_id=partner_id)
    method = request.GET.get('method')
    if method:
        qs = qs.filter(method=method)

    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    start = (page - 1) * page_size
    total = qs.count()
    serializer = PayablePaymentSerializer(qs.order_by('-created_at')[start:start + page_size], many=True)
    return Response({'count': total, 'page': page, 'page_size': page_size, 'results': serializer.data})
