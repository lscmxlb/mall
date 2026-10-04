from decimal import Decimal
from django.utils import timezone
from django.db.models import Sum, F
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status

from .models import CommissionRule, Settlement, Transaction
from .serializers import (
    CommissionRuleSerializer,
    SettlementListSerializer, SettlementDetailSerializer,
    TransactionSerializer,
)


# ========== 抽佣规则 ==========

@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
def commission_rule_list(request):
    """抽佣规则列表 / 创建"""
    if request.method == 'GET':
        qs = CommissionRule.objects.select_related('category').all()
        is_active = request.GET.get('is_active')
        if is_active is not None:
            qs = qs.filter(is_active=is_active.lower() == 'true')
        return Response(CommissionRuleSerializer(qs, many=True).data)

    serializer = CommissionRuleSerializer(data=request.data)
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data, status=201)
    return Response(serializer.errors, status=400)


@api_view(['GET', 'PUT', 'DELETE'])
@permission_classes([IsAuthenticated])
def commission_rule_detail(request, pk):
    """抽佣规则详情 / 更新 / 删除"""
    try:
        rule = CommissionRule.objects.get(pk=pk)
    except CommissionRule.DoesNotExist:
        return Response({'error': 'Rule not found'}, status=404)

    if request.method == 'GET':
        return Response(CommissionRuleSerializer(rule).data)
    elif request.method == 'PUT':
        serializer = CommissionRuleSerializer(rule, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=400)
    elif request.method == 'DELETE':
        rule.delete()
        return Response({'message': 'Rule deleted'})


# ========== 结算单 ==========

@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
def settlement_list(request):
    """结算单列表 / 手动生成结算单"""
    if request.method == 'GET':
        user = request.user
        qs = Settlement.objects.select_related('merchant').all()

        # 非管理员只能看自己商户的
        if not user.is_superuser:
            if hasattr(user, 'owned_merchants') and user.owned_merchants.exists():
                merchant_ids = user.owned_merchants.values_list('id', flat=True)
                qs = qs.filter(merchant_id__in=merchant_ids)
            else:
                qs = qs.none()

        status_filter = request.GET.get('status')
        if status_filter:
            qs = qs.filter(status=status_filter)
        merchant_id = request.GET.get('merchant')
        if merchant_id:
            qs = qs.filter(merchant_id=merchant_id)

        page = int(request.GET.get('page', 1))
        page_size = int(request.GET.get('page_size', 20))
        start = (page - 1) * page_size
        end = start + page_size

        total = qs.count()
        settlements = qs[start:end]
        return Response({
            'count': total,
            'page': page,
            'page_size': page_size,
            'results': SettlementListSerializer(settlements, many=True).data,
        })

    # POST: 手动生成结算单
    merchant_id = request.data.get('merchant_id')
    period_start = request.data.get('period_start')
    period_end = request.data.get('period_end')

    if not all([merchant_id, period_start, period_end]):
        return Response({'error': '请提供 merchant_id, period_start, period_end'}, status=400)

    return _generate_settlement(merchant_id, period_start, period_end, request.user)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def settlement_detail(request, pk):
    """结算单详情"""
    try:
        settlement = Settlement.objects.select_related('merchant').get(pk=pk)
    except Settlement.DoesNotExist:
        return Response({'error': 'Settlement not found'}, status=404)
    return Response(SettlementDetailSerializer(settlement).data)


@api_view(['PUT'])
@permission_classes([IsAuthenticated])
def settlement_confirm(request, pk):
    """确认结算单"""
    try:
        settlement = Settlement.objects.get(pk=pk)
    except Settlement.DoesNotExist:
        return Response({'error': 'Settlement not found'}, status=404)

    if settlement.status != 'pending':
        return Response({'error': '只有待确认的结算单可以确认'}, status=400)

    settlement.status = 'confirmed'
    settlement.confirmed_at = timezone.now()
    settlement.save(update_fields=['status', 'confirmed_at'])

    return Response({'message': '结算单已确认', 'status': 'confirmed'})


@api_view(['PUT'])
@permission_classes([IsAuthenticated])
def settlement_pay(request, pk):
    """标记已打款"""
    try:
        settlement = Settlement.objects.get(pk=pk)
    except Settlement.DoesNotExist:
        return Response({'error': 'Settlement not found'}, status=404)

    if settlement.status != 'confirmed':
        return Response({'error': '只有已确认的结算单可以打款'}, status=400)

    settlement.status = 'paid'
    settlement.paid_at = timezone.now()
    settlement.save(update_fields=['status', 'paid_at'])

    # 记录交易流水
    Transaction.objects.create(
        merchant=settlement.merchant,
        type='payout',
        amount=-settlement.settlement_amount,  # 负数表示出账
        balance=0,  # 简化处理
        description=f'结算单打款 {settlement.period_start}~{settlement.period_end}',
    )

    return Response({'message': '已标记打款', 'status': 'paid'})


def _generate_settlement(merchant_id, period_start, period_end, user):
    """生成结算单的核心逻辑"""
    from merchants.models import Merchant
    from orders.models import Order

    try:
        merchant = Merchant.objects.get(pk=merchant_id)
    except Merchant.DoesNotExist:
        return Response({'error': '商户不存在'}, status=404)

    # 查询该周期内的已送达订单
    orders = Order.objects.filter(
        merchant=merchant,
        status__in=['delivered', 'refunded'],
        created_at__gte=period_start,
        created_at__lte=period_end,
    )

    total_sales = Decimal('0')
    refund_amount = Decimal('0')
    order_ids = []

    for order in orders:
        if order.status == 'refunded':
            refund_amount += order.final_amount
        else:
            total_sales += order.final_amount
        order_ids.append(order.id)

    # 计算抽佣
    commission_rate = merchant.commission_rate
    # 查找是否有特定类目的抽佣规则
    if merchant.category:
        rule = CommissionRule.objects.filter(
            category=merchant.category,
            is_active=True,
            effective_from__lte=period_end,
        ).filter(effective_to__isnull=True).filter(effective_to__gte=period_start).first()
        if rule:
            commission_rate = rule.rate

    platform_commission = total_sales * commission_rate
    if hasattr(CommissionRule, 'min_amount'):
        # 使用默认最低抽佣
        min_commission = Decimal('0')

    settlement_amount = total_sales - platform_commission - refund_amount

    settlement, created = Settlement.objects.update_or_create(
        merchant=merchant,
        period_start=period_start,
        period_end=period_end,
        defaults={
            'total_sales': total_sales,
            'platform_commission': platform_commission,
            'refund_amount': refund_amount,
            'settlement_amount': settlement_amount,
            'created_by': user,
        }
    )

    # 记录交易流水
    if total_sales > 0:
        Transaction.objects.create(
            merchant=merchant,
            type='income',
            amount=total_sales,
            balance=settlement_amount,
            description=f'结算收入 {period_start}~{period_end}',
        )
    if platform_commission > 0:
        Transaction.objects.create(
            merchant=merchant,
            type='commission',
            amount=-platform_commission,
            balance=settlement_amount,
            description=f'平台抽佣 {commission_rate*100}%',
        )

    serializer = SettlementDetailSerializer(settlement)
    msg = '结算单已创建' if created else '结算单已更新'
    return Response({'message': msg, **serializer.data}, status=201 if created else 200)


# ========== 交易流水 ==========

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def transaction_list(request):
    """交易流水列表"""
    user = request.user
    qs = Transaction.objects.select_related('merchant', 'order').all()

    if not user.is_superuser:
        if hasattr(user, 'owned_merchants') and user.owned_merchants.exists():
            merchant_ids = user.owned_merchants.values_list('id', flat=True)
            qs = qs.filter(merchant_id__in=merchant_ids)
        else:
            qs = qs.none()

    type_filter = request.GET.get('type')
    if type_filter:
        qs = qs.filter(type=type_filter)
    merchant_id = request.GET.get('merchant')
    if merchant_id:
        qs = qs.filter(merchant_id=merchant_id)

    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 50))
    start = (page - 1) * page_size
    end = start + page_size

    total = qs.count()
    transactions = qs[start:end]
    return Response({
        'count': total,
        'page': page,
        'page_size': page_size,
        'results': TransactionSerializer(transactions, many=True).data,
    })


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def settlement_generate(request):
    """批量生成结算单（平台管理员使用）"""
    from merchants.models import Merchant

    period_start = request.GET.get('period_start')
    period_end = request.GET.get('period_end')

    if not all([period_start, period_end]):
        return Response({'error': '请提供 period_start 和 period_end'}, status=400)

    merchants = Merchant.objects.filter(status='approved')
    results = []
    for merchant in merchants:
        response = _generate_settlement(merchant.id, period_start, period_end, request.user)
        results.append(response.data)

    return Response({
        'message': f'已为 {len(results)} 个商户生成结算单',
        'results': results,
    })
