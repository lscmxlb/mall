"""结算与抽佣 API（P4-4/D8，D14 三段式权限键，finance 模块域）。

抽佣规则 CRUD（finance:commission_rule:view/manage）、结算单列表/生成/详情/确认/打款
（finance:settlement:view/generate/confirm/pay）、结算台账流水（finance:transaction:view）。
"""
from datetime import date

from rest_framework import status
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.decorators import api_view, authentication_classes
from rest_framework.response import Response

from merchants.models import Merchant
from roles.permissions import require_permission

from .models import CommissionRule, Settlement, SettlementEntry
from .serializers import (
    CommissionRuleSerializer,
    SettlementDetailSerializer,
    SettlementEntrySerializer,
    SettlementListSerializer,
)
from .services import (
    SettlementError,
    confirm_settlement,
    create_commission_rule,
    generate_settlement,
    pay_settlement,
    update_commission_rule,
)


# ========== 抽佣规则 ==========

@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
def commission_rule_collection(request):
    """抽佣规则列表（GET）/ 创建（POST）。"""
    if request.method == 'GET':
        return _commission_rule_list(request)
    return _commission_rule_create(request)


@require_permission('finance:commission_rule:view')
def _commission_rule_list(request):
    qs = CommissionRule.objects.select_related('category').all()
    is_active = request.GET.get('is_active')
    if is_active is not None:
        qs = qs.filter(is_active=is_active.lower() == 'true')
    return Response(CommissionRuleSerializer(qs, many=True).data)


@require_permission('finance:commission_rule:manage')
def _commission_rule_create(request):
    serializer = CommissionRuleSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    try:
        rule = create_commission_rule(**serializer.validated_data)
    except SettlementError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(CommissionRuleSerializer(rule).data, status=status.HTTP_201_CREATED)


@api_view(['GET', 'PUT', 'PATCH', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
def commission_rule_detail(request, pk):
    """抽佣规则详情（GET）/ 更新（PUT/PATCH）/ 删除（DELETE）。"""
    rule = CommissionRule.objects.filter(pk=pk).first()
    if rule is None:
        return Response({'error': '抽佣规则不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        return _commission_rule_view(request, rule)
    if request.method == 'DELETE':
        return _commission_rule_delete(request, rule)
    return _commission_rule_update(request, rule)


@require_permission('finance:commission_rule:view')
def _commission_rule_view(request, rule):
    return Response(CommissionRuleSerializer(rule).data)


@require_permission('finance:commission_rule:manage')
def _commission_rule_update(request, rule):
    serializer = CommissionRuleSerializer(rule, data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    try:
        rule = update_commission_rule(rule, **serializer.validated_data)
    except SettlementError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(CommissionRuleSerializer(rule).data)


@require_permission('finance:commission_rule:manage')
def _commission_rule_delete(request, rule):
    rule.delete()
    return Response({'message': '抽佣规则已删除'})


# ========== 结算单 ==========

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('finance:settlement:view')
def settlement_list(request):
    """结算单列表：status / merchant / period 筛选 + 分页。"""
    qs = Settlement.objects.select_related('merchant').all()
    status_filter = request.GET.get('status')
    if status_filter:
        qs = qs.filter(status=status_filter)
    merchant_id = request.GET.get('merchant')
    if merchant_id:
        qs = qs.filter(merchant_id=merchant_id)
    period_start = request.GET.get('period_start')
    if period_start:
        qs = qs.filter(period_start__gte=period_start)
    period_end = request.GET.get('period_end')
    if period_end:
        qs = qs.filter(period_end__lte=period_end)

    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    start = (page - 1) * page_size
    total = qs.count()
    return Response({
        'count': total,
        'page': page,
        'page_size': page_size,
        'results': SettlementListSerializer(qs[start:start + page_size], many=True).data,
    })


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('finance:settlement:view')
def settlement_detail(request, pk):
    settlement = Settlement.objects.select_related('merchant', 'created_by').prefetch_related('entries').filter(pk=pk).first()
    if settlement is None:
        return Response({'error': '结算单不存在'}, status=status.HTTP_404_NOT_FOUND)
    return Response(SettlementDetailSerializer(settlement).data)


def _parse_period(data):
    try:
        return date.fromisoformat(str(data.get('period_start', ''))), date.fromisoformat(str(data.get('period_end', '')))
    except ValueError:
        return None, None


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('finance:settlement:generate')
def settlement_generate(request):
    """生成结算单：有 merchant_id 生成单张；否则为全部已通过入驻商批量生成（无台账/已生成自动跳过）。"""
    period_start, period_end = _parse_period(request.data)
    if period_start is None or period_end is None:
        return Response({'error': '请提供 period_start 和 period_end（YYYY-MM-DD）'}, status=status.HTTP_400_BAD_REQUEST)
    notes = request.data.get('notes', '')

    merchant_id = request.data.get('merchant_id')
    if merchant_id:
        merchant = Merchant.objects.filter(pk=merchant_id).first()
        if merchant is None:
            return Response({'error': '入驻商不存在'}, status=status.HTTP_404_NOT_FOUND)
        try:
            settlement = generate_settlement(
                merchant, period_start, period_end, operator=request.user, notes=notes,
            )
        except SettlementError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(SettlementDetailSerializer(settlement).data, status=status.HTTP_201_CREATED)

    created, skipped = [], []
    for merchant in Merchant.objects.filter(status='approved').order_by('id'):
        try:
            settlement = generate_settlement(merchant, period_start, period_end, operator=request.user)
            created.append(SettlementListSerializer(settlement).data)
        except SettlementError as exc:
            skipped.append({'merchant': merchant.name, 'reason': str(exc)})
    return Response(
        {
            'message': f'生成 {len(created)} 张，跳过 {len(skipped)} 家',
            'created': created,
            'skipped': skipped,
        },
        status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
    )


@api_view(['PUT', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('finance:settlement:confirm')
def settlement_confirm(request, pk):
    settlement = Settlement.objects.filter(pk=pk).first()
    if settlement is None:
        return Response({'error': '结算单不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        settlement = confirm_settlement(settlement)
    except SettlementError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(SettlementDetailSerializer(settlement).data)


@api_view(['PUT', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('finance:settlement:pay')
def settlement_pay(request, pk):
    settlement = Settlement.objects.filter(pk=pk).first()
    if settlement is None:
        return Response({'error': '结算单不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        settlement = pay_settlement(settlement)
    except SettlementError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(SettlementDetailSerializer(settlement).data)


# ========== 结算台账流水 ==========

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('finance:transaction:view')
def transaction_list(request):
    """台账流水：type / merchant / settled / order_number 筛选 + 分页。"""
    qs = SettlementEntry.objects.select_related('merchant', 'settlement').all()
    type_filter = request.GET.get('type')
    if type_filter:
        qs = qs.filter(type=type_filter)
    merchant_id = request.GET.get('merchant')
    if merchant_id:
        qs = qs.filter(merchant_id=merchant_id)
    settled = request.GET.get('settled')
    if settled is not None:
        qs = qs.filter(settlement__isnull=settled.lower() != 'true')
    order_number = request.GET.get('order_number')
    if order_number:
        qs = qs.filter(order_number__icontains=order_number)

    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 50))
    start = (page - 1) * page_size
    total = qs.count()
    return Response({
        'count': total,
        'page': page,
        'page_size': page_size,
        'results': SettlementEntrySerializer(qs[start:start + page_size], many=True).data,
    })
