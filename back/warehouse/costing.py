"""成本引擎（M2-3）：移动加权平均与 FIFO 计价，写 CostDetail 台账与 CostQueue 成本层。

库存数量仍只经 warehouse.services.record_movement 变更；本模块由该入口在流水落库后调用，
负责「数量 → 金额」的派生：入库计价、出库结转、成本主档滚动与 FIFO 层消耗。
"""
from decimal import Decimal, ROUND_HALF_UP

from django.db import transaction
from django.db.models import Sum

from .models import Cost, CostDetail, CostQueue

MONEY = Decimal('0.01')
COST_QTY = Decimal('0.0001')
COST_UNIT = Decimal('0.0001')


def money(value):
    return Decimal(value or 0).quantize(MONEY, rounding=ROUND_HALF_UP)


def qty(value):
    return Decimal(value or 0).quantize(COST_QTY, rounding=ROUND_HALF_UP)


def unit(value):
    return Decimal(value or 0).quantize(COST_UNIT, rounding=ROUND_HALF_UP)


def get_costing_method():
    """租户成本计价方法：会计档案优先，未建档时按移动平均。"""
    try:
        from finance.models import AccountingProfile

        profile = AccountingProfile.objects.first()
        if profile is not None and profile.costing_method == AccountingProfile.Costing.FIFO:
            return 'fifo'
    except Exception:  # pragma: no cover - 档案表缺失时退回默认
        pass
    return 'moving_average'


def _sku_fallback_cost(sku):
    return Decimal(getattr(sku, 'cost', 0) or 0)


def _write_sku_cost(sku, value):
    """把当前单位成本回写到 SKU.cost（档案缓存），供订单/领料缺省取价。"""
    value = unit(value)
    if getattr(sku, 'cost', None) == value:
        return
    type(sku).objects.filter(pk=sku.pk).update(cost=value)
    sku.cost = value


def _consume_fifo(cost, out_qty, fallback):
    """按层消耗 FIFO 成本，返回 (金额, 平均单位成本)。"""
    remaining = out_qty
    total = Decimal('0')
    layers = cost.queues.select_for_update().filter(
        remaining_quantity__gt=0,
    ).order_by('created_at', 'id')
    for layer in layers:
        if remaining <= 0:
            break
        take = min(layer.remaining_quantity, remaining)
        total += take * layer.unit_cost
        layer.remaining_quantity = qty(layer.remaining_quantity - take)
        layer.save(update_fields=['remaining_quantity'])
        remaining -= take
    if remaining > 0:
        # 负库存放行/层不足：缺口按当前单位成本兜底
        total += remaining * fallback
    return money(total), unit(total / out_qty) if out_qty else unit(0)


@transaction.atomic
def post_movement(movement):
    """为一条库存流水计算并落成本明细；返回单位成本。锁定流水（quantity=0）不处理。"""
    quantity = int(movement.quantity or 0)
    if quantity == 0:
        return movement.unit_cost

    method = get_costing_method()
    cost, _ = Cost.objects.select_for_update().get_or_create(
        warehouse=movement.warehouse, sku=movement.sku, lot=movement.lot,
        defaults={'method': method},
    )
    before_qty = cost.quantity
    before_value = cost.total_value
    sku = movement.sku

    if quantity > 0:
        inbound_unit = unit(
            movement.unit_cost
            if movement.unit_cost is not None
            else (cost.unit_cost or _sku_fallback_cost(sku))
        )
        amount = money(inbound_unit * quantity)
        cost.quantity = qty(before_qty + quantity)
        cost.total_value = money(before_value + amount)
        cost.unit_cost = unit(cost.total_value / cost.quantity) if cost.quantity else inbound_unit
        cost.method = method
        cost.save(update_fields=['quantity', 'total_value', 'unit_cost', 'method', 'updated_at'])
        if method == 'fifo':
            CostQueue.objects.create(
                cost=cost, lot=movement.lot, quantity=quantity,
                remaining_quantity=quantity, unit_cost=inbound_unit,
            )
        detail_unit = inbound_unit
    else:
        out_qty = Decimal(-quantity)
        fallback = unit(cost.unit_cost or _sku_fallback_cost(sku))
        if method == 'fifo':
            amount, detail_unit = _consume_fifo(cost, out_qty, fallback)
        else:
            detail_unit = fallback
            amount = money(out_qty * detail_unit)
        cost.quantity = qty(before_qty - out_qty)
        cost.total_value = money(before_value - amount)
        if cost.quantity > 0:
            cost.unit_cost = unit(cost.total_value / cost.quantity)
        elif cost.quantity == 0:
            cost.unit_cost = detail_unit
        cost.method = method
        cost.save(update_fields=['quantity', 'total_value', 'unit_cost', 'method', 'updated_at'])

    _write_sku_cost(sku, cost.unit_cost if cost.quantity > 0 else detail_unit)

    CostDetail.objects.create(
        cost=cost, movement=movement,
        direction=CostDetail.Direction.IN if quantity > 0 else CostDetail.Direction.OUT,
        quantity=abs(Decimal(quantity)), unit_cost=detail_unit,
        amount=abs(money(detail_unit * quantity)),
        before_quantity=before_qty, after_quantity=cost.quantity,
        before_value=before_value, after_value=cost.total_value,
        note=movement.get_biz_type_display(),
    )

    if movement.unit_cost != detail_unit:
        movement.unit_cost = detail_unit
        movement.save(update_fields=['unit_cost'])
    return detail_unit


def current_unit_cost(warehouse, sku, lot=None):
    """取当前单位成本：优先成本主档，缺失回退 SKU.cost。"""
    cost = Cost.objects.filter(warehouse=warehouse, sku=sku, lot=lot).first()
    if cost is not None and cost.unit_cost:
        return unit(cost.unit_cost)
    return unit(_sku_fallback_cost(sku))


def inventory_value(warehouse=None, sku=None):
    """库存金额汇总（成本主档口径）。"""
    qs = Cost.objects.all()
    if warehouse is not None:
        qs = qs.filter(warehouse=warehouse)
    if sku is not None:
        qs = qs.filter(sku=sku)
    agg = qs.aggregate(value=Sum('total_value'), quantity=Sum('quantity'))
    return money(agg['value']), qty(agg['quantity'] or 0)


def revalue_movements(movements, new_unit_cost):
    """完工成本回填：把生产入库流水的成本差补进对应成本主档。

    movements 为同仓同 SKU（可多笔）的入库流水；按 (新成本 - 原成本) × 数量调整金额。
    """
    new_unit_cost = unit(new_unit_cost)
    affected = set()
    for movement in movements:
        if not movement.quantity or movement.quantity <= 0:
            continue
        old = unit(movement.unit_cost)
        if old == new_unit_cost:
            continue
        delta = money((new_unit_cost - old) * movement.quantity)
        cost = Cost.objects.filter(
            warehouse=movement.warehouse, sku=movement.sku, lot=movement.lot,
        ).first()
        if cost is None:
            continue
        cost.total_value = money(cost.total_value + delta)
        if cost.quantity:
            cost.unit_cost = unit(cost.total_value / cost.quantity)
        cost.save(update_fields=['total_value', 'unit_cost', 'updated_at'])
        CostDetail.objects.create(
            cost=cost, movement=movement, direction=CostDetail.Direction.IN,
            quantity=movement.quantity, unit_cost=new_unit_cost,
            amount=delta, before_quantity=cost.quantity, after_quantity=cost.quantity,
            before_value=money(cost.total_value - delta), after_value=cost.total_value,
            note='生产完工成本回填',
        )
        affected.add(cost.pk)
    return affected
