"""生产计划服务（M4-1）：独立需求 / 销售预测 / 产能资源排程 / MRP 净需求。

MRP 净需求（超 Compiere 3.02 的增强项）：
    毛需求 = 独立需求（active，需求日期 ≤ 展望期末）
           + 销售预测（active，期间与展望窗有交集）
           + 在制领料需求（confirmed/in_progress 生产单未领数量）
    净需求 = 毛需求 + 安全库存 − 在库 − 在途（采购未收 + 在制未产出）
    净需求 ≤ 0 不出建议；> 0 时按 SKU 是否挂启用 BOM 给出「生产 / 采购」建议。
    数量口径为基本单位整数（向上取整），与库存/过账口径一致。

资源排程：Resource.daily_capacity 为日产能（小时）；ResourceAssignment 按日累计，
同一资源同一天占用工时超过日产能即冲突。
"""
from datetime import timedelta
from decimal import ROUND_CEILING, Decimal

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from core.services import next_number
from roles.data_scope import scope_kwargs
from warehouse.models import Replenish
from warehouse.services import stock_summary
from warehouse.services_docs import compute_in_transit

from .models import (
    Bom,
    Demand,
    DemandLine,
    Forecast,
    ForecastLine,
    ProductionOrder,
    ProductionOrderLine,
    Resource,
    ResourceAssignment,
)

MAX_ASSIGN_DAYS = 366


def _positive_int(value, field):
    try:
        number = int(value)
    except (TypeError, ValueError, ArithmeticError):
        raise ValueError(f'{field}必须是整数')
    if number <= 0:
        raise ValueError(f'{field}必须大于 0')
    return number


def _normalize_lines(lines, *, target_key='sku'):
    """校验并按 SKU 去重；返回 [{'sku','quantity','required_date','note'}]。"""
    if not lines:
        raise ValueError('至少需要一条明细')
    normalized = []
    seen = set()
    for entry in lines:
        sku = entry.get(target_key)
        if sku is None:
            raise ValueError('明细必须指定 SKU')
        if sku.pk in seen:
            raise ValueError(f'同一 SKU 不能重复出现：{sku.code}')
        seen.add(sku.pk)
        quantity = _positive_int(entry.get('quantity'), '数量')
        normalized.append({
            'sku': sku,
            'quantity': quantity,
            'required_date': entry.get('required_date'),
            'note': (entry.get('note') or '')[:300],
        })
    return normalized


def _default_warehouse():
    from warehouse.models import Warehouse
    return Warehouse.objects.filter(is_active=True).order_by('-is_default', 'id').first()


# ---------------------------------------------------------------------------
# 独立需求
# ---------------------------------------------------------------------------

@transaction.atomic
def create_demand(*, lines, demand_date=None, warehouse=None, operator=None, note=''):
    """创建独立需求（草稿）：D20 取号，行缺省需求日期取单头需求日期。"""
    normalized = _normalize_lines(lines)
    head_date = demand_date or timezone.localdate()
    demand = Demand.objects.create(
        code=next_number('demand'), demand_date=head_date,
        warehouse=warehouse, note=(note or '')[:300], created_by=operator,
        **scope_kwargs(Demand, operator),
    )
    for entry in normalized:
        DemandLine.objects.create(
            demand=demand, sku=entry['sku'], quantity=entry['quantity'],
            required_date=entry['required_date'] or head_date, note=entry['note'],
        )
    return demand


@transaction.atomic
def update_demand(demand, *, lines=None, demand_date=None, warehouse=None, note=None):
    """编辑独立需求（仅草稿）：提供 lines 时整体替换。"""
    if demand.status != Demand.Status.DRAFT:
        raise ValueError('仅草稿状态的独立需求可以编辑')
    if demand_date is not None:
        demand.demand_date = demand_date
    if warehouse is not None:
        demand.warehouse = warehouse
    if note is not None:
        demand.note = note[:300]
    if lines is not None:
        normalized = _normalize_lines(lines)
        demand.lines.all().delete()
        for entry in normalized:
            DemandLine.objects.create(
                demand=demand, sku=entry['sku'], quantity=entry['quantity'],
                required_date=entry['required_date'] or demand.demand_date,
                note=entry['note'],
            )
    demand.save()
    return demand


def _transition_demand(demand, allowed, target, message):
    if demand.status not in allowed:
        raise ValueError(f'当前状态（{demand.get_status_display()}）不能{message}')
    demand.status = target
    demand.save(update_fields=['status', 'updated_at'])
    return demand


def activate_demand(demand):
    """生效独立需求：参与 MRP 毛需求（草稿不参与）。"""
    if not demand.lines.exists():
        raise ValueError('空需求单不能生效')
    return _transition_demand(demand, (Demand.Status.DRAFT,), Demand.Status.ACTIVE, '生效')


def close_demand(demand):
    return _transition_demand(demand, (Demand.Status.ACTIVE,), Demand.Status.CLOSED, '关闭')


def cancel_demand(demand):
    return _transition_demand(
        demand, (Demand.Status.DRAFT, Demand.Status.ACTIVE), Demand.Status.CANCELLED, '取消',
    )


@transaction.atomic
def delete_demand(demand):
    if demand.status != Demand.Status.DRAFT:
        raise ValueError('仅草稿状态的独立需求可以删除')
    demand.delete()


# ---------------------------------------------------------------------------
# 销售预测
# ---------------------------------------------------------------------------

@transaction.atomic
def create_forecast(*, lines, period_start, period_end, operator=None, note=''):
    """创建销售预测（草稿）：期间校验 + 行按 SKU 去重。"""
    if period_end < period_start:
        raise ValueError('预测结束日期不能早于开始日期')
    normalized = _normalize_lines(lines)
    forecast = Forecast.objects.create(
        code=next_number('forecast'), period_start=period_start, period_end=period_end,
        note=(note or '')[:300], created_by=operator,
        **scope_kwargs(Forecast, operator),
    )
    for entry in normalized:
        ForecastLine.objects.create(
            forecast=forecast, sku=entry['sku'], quantity=entry['quantity'], note=entry['note'],
        )
    return forecast


@transaction.atomic
def update_forecast(forecast, *, lines=None, period_start=None, period_end=None, note=None):
    if forecast.status != Forecast.Status.DRAFT:
        raise ValueError('仅草稿状态的预测可以编辑')
    start = period_start or forecast.period_start
    end = period_end or forecast.period_end
    if end < start:
        raise ValueError('预测结束日期不能早于开始日期')
    forecast.period_start, forecast.period_end = start, end
    if note is not None:
        forecast.note = note[:300]
    if lines is not None:
        normalized = _normalize_lines(lines)
        forecast.lines.all().delete()
        for entry in normalized:
            ForecastLine.objects.create(
                forecast=forecast, sku=entry['sku'],
                quantity=entry['quantity'], note=entry['note'],
            )
    forecast.save()
    return forecast


def _transition_forecast(forecast, allowed, target, message):
    if forecast.status not in allowed:
        raise ValueError(f'当前状态（{forecast.get_status_display()}）不能{message}')
    forecast.status = target
    forecast.save(update_fields=['status', 'updated_at'])
    return forecast


def activate_forecast(forecast):
    if not forecast.lines.exists():
        raise ValueError('空预测不能生效')
    return _transition_forecast(
        forecast, (Forecast.Status.DRAFT,), Forecast.Status.ACTIVE, '生效',
    )


def close_forecast(forecast):
    return _transition_forecast(
        forecast, (Forecast.Status.ACTIVE,), Forecast.Status.CLOSED, '关闭',
    )


@transaction.atomic
def delete_forecast(forecast):
    if forecast.status != Forecast.Status.DRAFT:
        raise ValueError('仅草稿状态的预测可以删除')
    forecast.delete()


# ---------------------------------------------------------------------------
# 产能资源
# ---------------------------------------------------------------------------

@transaction.atomic
def create_resource(*, name, daily_capacity, resource_type='machine', warehouse=None,
                    operator=None, note=''):
    try:
        capacity = Decimal(str(daily_capacity)).quantize(Decimal('0.01'))
    except (ArithmeticError, TypeError, ValueError):
        raise ValueError('日产能必须是数字')
    if capacity <= 0:
        raise ValueError('日产能必须大于 0')
    if resource_type not in dict(Resource.ResourceType.choices):
        raise ValueError('未知资源类型')
    return Resource.objects.create(
        code=next_number('resource'), name=name[:100], resource_type=resource_type,
        daily_capacity=capacity, warehouse=warehouse, note=(note or '')[:300],
    )


def update_resource(resource, *, name=None, daily_capacity=None, resource_type=None,
                    warehouse=None, is_active=None, note=None):
    if daily_capacity is not None:
        try:
            capacity = Decimal(str(daily_capacity)).quantize(Decimal('0.01'))
        except (ArithmeticError, TypeError, ValueError):
            raise ValueError('日产能必须是数字')
        if capacity <= 0:
            raise ValueError('日产能必须大于 0')
        resource.daily_capacity = capacity
    if resource_type is not None:
        if resource_type not in dict(Resource.ResourceType.choices):
            raise ValueError('未知资源类型')
        resource.resource_type = resource_type
    if name is not None:
        resource.name = name[:100]
    if warehouse is not None:
        resource.warehouse = warehouse
    if is_active is not None:
        resource.is_active = is_active
    if note is not None:
        resource.note = note[:300]
    resource.save()
    return resource


def assignment_conflicts(resource, start_date, end_date, hours_per_day,
                         exclude_assignment=None):
    """按日累计检测冲突：返回超额日期列表 [{'date','used','capacity'}]。"""
    hours = Decimal(str(hours_per_day))
    other = resource.assignments.filter(
        start_date__lte=end_date, end_date__gte=start_date,
    ).select_related('order')
    if exclude_assignment is not None:
        other = other.exclude(pk=exclude_assignment.pk)

    conflicts = []
    day = start_date
    guard = 0
    while day <= end_date:
        guard += 1
        if guard > MAX_ASSIGN_DAYS:
            raise ValueError(f'排程区间不能超过 {MAX_ASSIGN_DAYS} 天')
        used = hours
        for row in other:
            if row.start_date <= day <= row.end_date:
                used += row.hours_per_day
        if used > resource.daily_capacity:
            conflicts.append({
                'date': day, 'used': used, 'capacity': resource.daily_capacity,
            })
        day += timedelta(days=1)
    return conflicts


@transaction.atomic
def assign_resource(*, resource, order, start_date, end_date, hours_per_day,
                    operator=None, note=''):
    """占用资源：生产单 × 资源 × 区间 × 日投入工时；超产能拒绝。"""
    if not resource.is_active:
        raise ValueError('资源已停用，不能排程')
    if order.status in (ProductionOrder.Status.COMPLETED, ProductionOrder.Status.CANCELLED):
        raise ValueError(f'当前状态（{order.get_status_display()}）的生产单不能排程')
    if end_date < start_date:
        raise ValueError('结束日期不能早于开始日期')
    try:
        hours = Decimal(str(hours_per_day)).quantize(Decimal('0.01'))
    except (ArithmeticError, TypeError, ValueError):
        raise ValueError('日投入工时必须是数字')
    if hours <= 0:
        raise ValueError('日投入工时必须大于 0')

    conflicts = assignment_conflicts(resource, start_date, end_date, hours)
    if conflicts:
        first = conflicts[0]
        raise ValueError(
            f'资源冲突：{first["date"]} 已占用 {first["used"]} 小时'
            f'，超过日产能 {first["capacity"]} 小时（共 {len(conflicts)} 天冲突）'
        )

    assignment = ResourceAssignment.objects.create(
        resource=resource, order=order, start_date=start_date, end_date=end_date,
        hours_per_day=hours, note=(note or '')[:300], created_by=operator,
    )
    return assignment


def delete_assignment(assignment):
    assignment.delete()
    return True


def resource_schedule(resource, start_date=None, end_date=None):
    """资源排程视图：区间内占用明细 + 每日负荷汇总。"""
    qs = resource.assignments.select_related('order__sku')
    if start_date is not None:
        qs = qs.filter(end_date__gte=start_date)
    if end_date is not None:
        qs = qs.filter(start_date__lte=end_date)
    rows = list(qs.order_by('start_date', 'id'))

    loads = {}
    for row in rows:
        day = row.start_date
        while day <= row.end_date:
            entry = loads.setdefault(day, {
                'date': day, 'used': Decimal('0'), 'orders': [],
            })
            entry['used'] += row.hours_per_day
            entry['orders'].append(row.order.code)
            day += timedelta(days=1)
    return {
        'resource_id': resource.pk, 'code': resource.code, 'name': resource.name,
        'daily_capacity': resource.daily_capacity,
        'assignments': rows,
        'daily_loads': [loads[key] for key in sorted(loads)],
    }


# ---------------------------------------------------------------------------
# MRP 净需求
# ---------------------------------------------------------------------------

def _supply_production_map(warehouse):
    """在制供应：confirmed/in_progress 生产单未产出数量（按 SKU 汇总）。"""
    rows = ProductionOrder.objects.filter(
        warehouse=warehouse,
        status__in=[ProductionOrder.Status.CONFIRMED, ProductionOrder.Status.IN_PROGRESS],
    ).values('sku_id', 'quantity', 'produced_quantity')
    supply = {}
    for row in rows:
        remaining = max(row['quantity'] - row['produced_quantity'], 0)
        supply[row['sku_id']] = supply.get(row['sku_id'], 0) + remaining
    return supply


def _production_component_map(warehouse):
    """在制需求：confirmed/in_progress 生产单未领料数量（按 SKU 汇总）。"""
    rows = ProductionOrderLine.objects.filter(
        order__warehouse=warehouse,
        order__status__in=[ProductionOrder.Status.CONFIRMED, ProductionOrder.Status.IN_PROGRESS],
    ).values('sku_id', 'required_quantity', 'issued_quantity')
    demand = {}
    for row in rows:
        outstanding = max(row['required_quantity'] - row['issued_quantity'], 0)
        demand[row['sku_id']] = demand.get(row['sku_id'], 0) + outstanding
    return demand


def run_mrp(warehouse=None, horizon_days=30, as_of=None):
    """MRP 净需求：毛需求扣在库/在途/安全库存，输出采购或生产建议。

    返回 {'as_of','horizon_end','horizon_days','warehouse','rows','summary'}；
    rows 按 SKU 汇总，net_qty 为向上取整的建议数量，action 为 purchase/produce/none。
    """
    warehouse = warehouse or _default_warehouse()
    if warehouse is None:
        raise ValueError('没有可用仓库，无法运行 MRP')
    try:
        horizon_days = int(horizon_days)
    except (TypeError, ValueError):
        raise ValueError('展望天数必须是整数')
    if horizon_days <= 0 or horizon_days > 365:
        raise ValueError('展望天数必须在 1~365 之间')

    as_of = as_of or timezone.localdate()
    horizon_end = as_of + timedelta(days=horizon_days)

    gross = {}       # sku_id -> {demand, forecast, production}

    def bump(sku, key, quantity):
        entry = gross.setdefault(sku.pk, {
            'sku': sku, 'demand': 0, 'forecast': 0, 'production': 0,
        })
        entry[key] += quantity

    demand_lines = DemandLine.objects.filter(
        demand__status=Demand.Status.ACTIVE,
        required_date__lte=horizon_end,
    ).select_related('sku__product')
    if warehouse is not None:
        demand_lines = demand_lines.filter(
            Q(demand__warehouse__isnull=True) | Q(demand__warehouse=warehouse),
        )
    residual_demand = {}  # sku_id -> [[required_date, 剩余数量]]，供预测消耗
    for line in demand_lines:
        bump(line.sku, 'demand', line.quantity)
        residual_demand.setdefault(line.sku_id, []).append(
            [line.required_date, line.quantity])

    # 预测消耗：独立需求优先消化预测，仅未消化的预测量计入毛需求
    forecast_lines = ForecastLine.objects.filter(
        forecast__status=Forecast.Status.ACTIVE,
        forecast__period_start__lte=horizon_end,
        forecast__period_end__gte=as_of,
    ).select_related('sku__product', 'forecast').order_by('forecast__period_start', 'id')
    for line in forecast_lines:
        start, end = line.forecast.period_start, line.forecast.period_end
        remaining = line.quantity
        for item in residual_demand.get(line.sku_id, ()):
            if remaining <= 0:
                break
            if start <= item[0] <= end and item[1] > 0:
                take = min(item[1], remaining)
                item[1] -= take
                remaining -= take
        bump(line.sku, 'forecast', remaining)

    component_map = _production_component_map(warehouse)
    if component_map:
        from products.models import Sku

        for sku in Sku.objects.select_related('product').filter(pk__in=component_map):
            bump(sku, 'production', component_map[sku.pk])

    supply_production = _supply_production_map(warehouse)
    bom_sku_ids = set(
        Bom.objects.filter(status=Bom.Status.ACTIVE).values_list('sku_id', flat=True)
    )
    replenish_map = {
        row.sku_id: row.safety_qty
        for row in Replenish.objects.filter(warehouse=warehouse, is_active=True)
    }

    rows = []
    summary = {'total': 0, 'purchase': 0, 'produce': 0, 'none': 0}
    for sku_id, entry in gross.items():
        sku = entry['sku']
        gross_qty = entry['demand'] + entry['forecast'] + entry['production']
        on_hand, locked = stock_summary(sku, warehouse)
        in_transit_purchase = compute_in_transit(warehouse, sku)
        in_transit_production = supply_production.get(sku_id, 0)
        in_transit = in_transit_purchase + in_transit_production
        safety = replenish_map.get(sku_id, 0)

        raw_net = gross_qty + safety - on_hand - in_transit
        net = 0
        if raw_net > 0:
            net = int(Decimal(raw_net).to_integral_value(rounding=ROUND_CEILING))
        if net <= 0:
            action = 'none'
        elif sku_id in bom_sku_ids:
            action = 'produce'
        else:
            action = 'purchase'
        summary['total'] += 1
        summary[action] += 1
        rows.append({
            'sku_id': sku_id,
            'sku_code': sku.code,
            'product_title': sku.product.title,
            'gross_qty': gross_qty,
            'demand_qty': entry['demand'],
            'forecast_qty': entry['forecast'],
            'production_qty': entry['production'],
            'on_hand': on_hand,
            'locked_qty': locked,
            'in_transit': in_transit,
            'in_transit_purchase': in_transit_purchase,
            'in_transit_production': in_transit_production,
            'safety_qty': safety,
            'net_qty': net,
            'action': action,
        })

    rows.sort(key=lambda row: row['sku_code'])
    return {
        'as_of': as_of,
        'horizon_end': horizon_end,
        'horizon_days': horizon_days,
        'warehouse_id': warehouse.pk,
        'warehouse_name': warehouse.name,
        'rows': rows,
        'summary': summary,
    }
