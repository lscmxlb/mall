"""结算服务层（P4-4/D8）：费率解析 → 订单佣金 → 台账留痕 → 结算单聚合。

费率解析优先级：商家级覆盖（Merchant.commission_rate）> 商品类目规则（沿 parent 链命中启用规则）
> 默认规则（category 空）> 0。佣金基数 = 折后实付（final_amount 按商品小计占比分摊逐品计佣；
商家级覆盖时整单单一费率）。
台账在履约单元流转 delivered/refunded 时由 orders.services.transition_order 钩子写入（幂等，
order+type 唯一约束兜底并发）。退款按原销售台账取负冲销；未送达即退款（无销售台账）不记账。
"""
from decimal import Decimal

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from core.services import next_number

from .models import CommissionRule, Settlement, SettlementEntry


class SettlementError(Exception):
    """结算业务校验错误（视图层映射 400）。"""


# ========== 抽佣规则 ==========

def ensure_rule_category_available(category, exclude_pk=None):
    """同一类目（含空=默认规则）仅允许一条规则，重复时报错。"""
    qs = CommissionRule.objects.filter(category=category)
    if exclude_pk is not None:
        qs = qs.exclude(pk=exclude_pk)
    if qs.exists():
        label = category.name if category is not None else '默认'
        raise SettlementError(f'「{label}」的抽佣规则已存在，请直接编辑原规则')


def create_commission_rule(**fields):
    ensure_rule_category_available(fields.get('category'))
    return CommissionRule.objects.create(**fields)


def update_commission_rule(rule, **fields):
    if 'category' in fields:
        ensure_rule_category_available(fields['category'], exclude_pk=rule.pk)
    for key, value in fields.items():
        setattr(rule, key, value)
    rule.save()
    return rule


# ========== 费率解析与佣金计算 ==========

def _category_chain_rate(category, cache):
    """沿类目 parent 链找启用规则（自身优先）；无则 None。cache 缓存各节点自身规则。"""
    node = category
    while node is not None:
        if node.pk in cache:
            rate = cache[node.pk]
            if rate is not None:
                return rate
        else:
            rule = CommissionRule.objects.filter(category=node, is_active=True).order_by('id').first()
            cache[node.pk] = rule.rate if rule else None
            if rule is not None:
                return rule.rate
        node = node.parent
    return None


def resolve_rate(product, merchant=None, _cache=None):
    """费率解析：商家覆盖 → 商品类目链 → 默认规则 → 0。"""
    if merchant is not None and merchant.commission_rate is not None:
        return merchant.commission_rate
    cache = {} if _cache is None else _cache
    for category in product.categories.order_by('id'):
        rate = _category_chain_rate(category, cache)
        if rate is not None:
            return rate
    default_rule = CommissionRule.objects.filter(category__isnull=True, is_active=True).order_by('id').first()
    return default_rule.rate if default_rule else Decimal('0')


def compute_order_commission(order):
    """订单佣金：返回 (佣金, 费率快照)。

    商家级覆盖 → 整单 final_amount × 覆盖费率；否则按商品小计占比分摊折后额逐品计佣，
    费率快照 = 佣金 / final_amount（四位小数）。
    """
    merchant = order.merchant
    final_amount = order.final_amount
    if merchant is not None and merchant.commission_rate is not None:
        rate = merchant.commission_rate
        return (final_amount * rate).quantize(Decimal('0.01')), rate

    items = list(order.items.select_related('product').all())
    if not items or order.total_amount <= 0 or final_amount <= 0:
        return Decimal('0'), Decimal('0')

    cache = {}
    commission = Decimal('0')
    for item in items:
        if item.product is None:
            continue
        share = (final_amount * item.total_price / order.total_amount).quantize(Decimal('0.01'))
        rate = resolve_rate(item.product, _cache=cache)
        commission += (share * rate).quantize(Decimal('0.01'))
    commission = commission.quantize(Decimal('0.01'))
    rate_snapshot = (commission / final_amount).quantize(Decimal('0.0001'))
    return commission, rate_snapshot


# ========== 台账留痕（订单流转钩子） ==========

def record_sale_entries(order):
    """销售台账：履约单元到达 delivered 时留痕（幂等）。

    仅入驻商履约单元（order.merchant 非空）记账；自营与拆单主单（容器）不记。
    """
    if order.merchant_id is None:
        return None
    commission, rate_snapshot = compute_order_commission(order)
    entry, created = SettlementEntry.objects.get_or_create(
        order=order,
        type='sale',
        defaults={
            'merchant_id': order.merchant_id,
            'order_number': order.order_number,
            'amount': order.final_amount,
            'commission': commission,
            'rate_snapshot': rate_snapshot,
            'description': f'订单 {order.order_number} 完成销售',
        },
    )
    return entry if created else None


def record_refund_entries(order):
    """退款冲销：履约单元到达 refunded 时按原销售台账取负（幂等）。

    未送达即退款（无销售台账）不记账；若原销售台账已结算，冲销滚入其发生期（不重开已结算周期）。
    """
    if order.merchant_id is None:
        return None
    sale = SettlementEntry.objects.filter(order=order, type='sale').first()
    if sale is None:
        return None
    entry, created = SettlementEntry.objects.get_or_create(
        order=order,
        type='refund',
        defaults={
            'merchant_id': order.merchant_id,
            'order_number': order.order_number,
            'amount': -sale.amount,
            'commission': -sale.commission,
            'rate_snapshot': sale.rate_snapshot,
            'description': f'订单 {order.order_number} 退款冲销',
        },
    )
    return entry if created else None


# ========== 结算单聚合与状态机 ==========

@transaction.atomic
def generate_settlement(merchant, period_start, period_end, operator=None, notes=''):
    """生成结算单：聚合区间内未结算台账并 attach；同商家同周期重复生成报错。"""
    if period_start > period_end:
        raise SettlementError('结算周期起止日期不合法')
    if Settlement.objects.filter(merchant=merchant, period_start=period_start, period_end=period_end).exists():
        raise SettlementError('该入驻商在所选周期已存在结算单')

    entries = SettlementEntry.objects.filter(
        merchant=merchant, settlement__isnull=True,
        created_at__date__gte=period_start, created_at__date__lte=period_end,
    )
    entry_ids = list(entries.values_list('id', flat=True))
    if not entry_ids:
        raise SettlementError('所选周期没有未结算台账')

    total_sales = entries.filter(type='sale').aggregate(s=Sum('amount'))['s'] or Decimal('0')
    refund_amount = -(entries.filter(type='refund').aggregate(s=Sum('amount'))['s'] or Decimal('0'))
    platform_commission = entries.aggregate(s=Sum('commission'))['s'] or Decimal('0')
    settlement_amount = total_sales - platform_commission - refund_amount

    settlement = Settlement.objects.create(
        number=next_number('settlement'),
        merchant=merchant,
        period_start=period_start,
        period_end=period_end,
        total_sales=total_sales,
        platform_commission=platform_commission,
        refund_amount=refund_amount,
        settlement_amount=settlement_amount,
        created_by=operator if getattr(operator, 'is_authenticated', False) else None,
        notes=notes,
    )
    SettlementEntry.objects.filter(id__in=entry_ids).update(settlement=settlement)
    return settlement


def confirm_settlement(settlement, operator=None):
    if settlement.status != 'pending':
        raise SettlementError('只有待确认的结算单可以确认')
    settlement.status = 'confirmed'
    settlement.confirmed_at = timezone.now()
    settlement.save(update_fields=['status', 'confirmed_at', 'updated_at'])
    return settlement


def pay_settlement(settlement, operator=None):
    if settlement.status != 'confirmed':
        raise SettlementError('只有已确认的结算单可以打款')
    settlement.status = 'paid'
    settlement.paid_at = timezone.now()
    settlement.save(update_fields=['status', 'paid_at', 'updated_at'])
    return settlement
