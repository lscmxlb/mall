"""生产成本归集（D24 §7.4）：材料按领料流水 unit_cost 累计；工费费用行录入；完工按合格产出分摊。

产出成本 = 材料 + 工费；产出 produce_in 流水 unit_cost =（材料 + 工费）/ 合格数量。
完工结单时 `finalize_order_cost` 统一回填全部 produce_in 流水为终值单位成本，
并将终值写入产出 SKU 的 cost（分层成本经入库成本卷积：子单完工 → 半成品成本 →
父单领料快照）。工费费用行仅在非完工、非取消状态下可增删（完工即封账）。
"""
from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction
from django.db.models import Sum

from warehouse.models import StockMovement

from .models import ProductionOrder, ProductionOrderCost, ProductionOrderLog

CENT = Decimal('0.01')


def calc_unit_cost(total_cost, produced_quantity):
    """单位成本 = 总成本 / 合格产出数量（2 位小数）；无产出或无成本返回 None。"""
    if total_cost is None or produced_quantity is None or produced_quantity <= 0:
        return None
    total = Decimal(str(total_cost))
    if total <= 0:
        return None
    return (total / produced_quantity).quantize(CENT, rounding=ROUND_HALF_UP)


def issue_movements(order):
    return StockMovement.objects.filter(
        biz_type='produce_issue', biz_ref=order.code,
    ).select_related('sku__product')


def material_cost(order):
    """材料成本 = 实际领料流水成本累计（Σ 出库数量 × unit_cost 快照）。"""
    total = Decimal('0')
    for movement in issue_movements(order):
        if movement.unit_cost is not None:
            total += (-movement.quantity) * movement.unit_cost
    return total.quantize(CENT, rounding=ROUND_HALF_UP)


def labor_cost(order):
    """工费合计 = 费用行金额累计（人工/制造费用/其他）。"""
    total = order.cost_lines.aggregate(total=Sum('amount'))['total'] or Decimal('0')
    return Decimal(total).quantize(CENT, rounding=ROUND_HALF_UP)


def total_cost(order):
    return (material_cost(order) + labor_cost(order)).quantize(CENT, rounding=ROUND_HALF_UP)


def material_breakdown(order):
    """材料成本明细：按物料 SKU 汇总（领料数量/金额/均价/未定价数量）。"""
    rows = {}
    for movement in issue_movements(order):
        quantity = -movement.quantity
        row = rows.setdefault(movement.sku_id, {
            'sku_id': movement.sku_id,
            'sku_code': movement.sku.code,
            'product_title': movement.sku.product.title,
            'issued_quantity': 0,
            'amount': Decimal('0'),
            'unit_cost': None,
            'unpriced_quantity': 0,
        })
        row['issued_quantity'] += quantity
        if movement.unit_cost is None:
            row['unpriced_quantity'] += quantity
        else:
            unit_cost = movement.unit_cost
            row['amount'] += quantity * unit_cost
            row['unit_cost'] = unit_cost
    for row in rows.values():
        row['amount'] = row['amount'].quantize(CENT, rounding=ROUND_HALF_UP)
        if row['issued_quantity'] - row['unpriced_quantity'] > 0:
            priced = row['issued_quantity'] - row['unpriced_quantity']
            row['unit_cost'] = (row['amount'] / priced).quantize(CENT, rounding=ROUND_HALF_UP)
    return sorted(rows.values(), key=lambda row: row['sku_code'])


def cost_summary(order):
    """成本汇总：材料明细 + 工费合计 + 总成本 + 单位成本 + 产出/废品。"""
    materials = material_breakdown(order)
    material = sum((row['amount'] for row in materials), Decimal('0'))
    labor = labor_cost(order)
    produced = order.produced_quantity
    unit = calc_unit_cost(material + labor, produced)
    summary = {
        'order_id': order.pk,
        'order_code': order.code,
        'sku_id': order.sku_id,
        'sku_code': order.sku.code,
        'product_title': order.sku.product.title,
        'status': order.status,
        'quantity': order.quantity,
        'produced_quantity': produced,
        'waste_quantity': order.waste_quantity,
        'materials': materials,
        'material_cost': material,
        'labor_cost': labor,
        'total_cost': material + labor,
        'unit_cost': unit,
        'cost_lines': [
            {
                'id': cost.pk, 'cost_type': cost.cost_type,
                'cost_type_display': cost.get_cost_type_display(),
                'amount': cost.amount, 'remark': cost.remark,
                'username': cost.created_by.username if cost.created_by else '',
                'created_at': cost.created_at,
            }
            for cost in order.cost_lines.select_related('created_by')
        ],
    }
    if order.status == ProductionOrder.Status.COMPLETED and produced > 0 and unit is not None:
        stamped = unit * produced
        summary['rounding_diff'] = (material + labor) - stamped
    return summary


def _write_log(order, action, description, operator=None):
    return ProductionOrderLog.objects.create(
        order=order, user=operator, action=action, description=description,
    )


@transaction.atomic
def add_cost_line(order, *, cost_type, amount, operator=None, remark=''):
    """录入工费费用行（非完工、非取消状态）。"""
    if order.status == ProductionOrder.Status.CANCELLED:
        raise ValueError('已取消的生产单不能录入费用')
    if order.status == ProductionOrder.Status.COMPLETED:
        raise ValueError('已完工的生产单成本已封账，不能录入费用')
    if cost_type not in dict(ProductionOrderCost.CostType.choices):
        raise ValueError('未知费用类型')
    try:
        amount = Decimal(str(amount)).quantize(CENT, rounding=ROUND_HALF_UP)
    except (ArithmeticError, TypeError, ValueError):
        raise ValueError('金额必须是数字')
    if amount <= 0:
        raise ValueError('金额必须大于 0')

    cost = ProductionOrderCost.objects.create(
        order=order, cost_type=cost_type, amount=amount,
        remark=remark or '', created_by=operator,
    )
    _write_log(
        order, 'cost_added',
        f'录入{cost.get_cost_type_display()} ¥{amount}' + (f'（{remark}）' if remark else ''),
        operator,
    )
    return cost


@transaction.atomic
def delete_cost_line(order, cost):
    """删除工费费用行（非完工、非取消状态）。"""
    if order.status == ProductionOrder.Status.CANCELLED:
        raise ValueError('已取消的生产单不能调整费用')
    if order.status == ProductionOrder.Status.COMPLETED:
        raise ValueError('已完工的生产单成本已封账，不能调整费用')
    if cost.order_id != order.pk:
        raise ValueError('费用行不属于该生产单')
    description = f'删除{cost.get_cost_type_display()} ¥{cost.amount}' + (
        f'（{cost.remark}）' if cost.remark else '')
    cost.delete()
    _write_log(order, 'cost_removed', description)
    return True


@transaction.atomic
def finalize_order_cost(order, operator=None):
    """完工结单结算：按合格产出分摊（材料+工费）。

    1. 单位成本 =（材料 + 工费）/ 合格产出数量（2 位小数）；
    2. 该单全部 produce_in 流水 unit_cost 回填为终值（分批产出统一口径）；
    3. 终值写入产出 SKU 的 cost（半成品向下卷积供父单领料快照）。
    """
    if order.status != ProductionOrder.Status.COMPLETED:
        raise ValueError('仅已完工的生产单可以办理成本结算')
    produced = order.produced_quantity
    if produced <= 0:
        raise ValueError('合格产出为 0，无法分摊成本')

    material = material_cost(order)
    labor = labor_cost(order)
    unit = calc_unit_cost(material + labor, produced)
    if unit is None:
        unit = Decimal('0.00')

    movements = list(StockMovement.objects.filter(
        biz_type='produce_in', biz_ref=order.code,
    ))
    # M2-3：完工成本回填库存成本主档（材料/工费卷积结果落到 Cost.total_value）
    from warehouse.costing import revalue_movements

    revalue_movements(movements, unit)
    StockMovement.objects.filter(
        biz_type='produce_in', biz_ref=order.code,
    ).update(unit_cost=unit)

    if order.sku.cost != unit:
        order.sku.cost = unit
        order.sku.save(update_fields=['cost', 'updated_at'])

    _write_log(
        order, 'cost_finalized',
        f'成本结算：材料 ¥{material} + 工费 ¥{labor} = ¥{material + labor}，'
        f'合格产出 {produced} 件，单位成本 ¥{unit}',
        operator,
    )

    # M4-1：完工成本结转会计（会计未就绪时留痕待重试，不阻断结单）
    from . import posting as production_posting

    production_posting.try_post_production(order, operator=operator)

    return {
        'material_cost': material,
        'labor_cost': labor,
        'total_cost': material + labor,
        'produced_quantity': produced,
        'unit_cost': unit,
    }
