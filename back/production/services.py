"""BOM 与生产单服务层（D24）：多层展开、防环校验、版本管理、生产单状态机。

BOM 展开规则：仅启用（active）版本的 BOM 参与展开；未挂启用 BOM 的子件视为外购件（叶子）。
需求量 = 上层数量 × 单位用量 × (1 + 损耗率/100)，四舍五入到 4 位小数。
防环校验按「非归档」版本全量检查（草稿随时可能启用，宁严勿漏），创建/编辑/启用三处入口均校验。

生产单：确认时按 BOM 快照生成领料行（直接子件，应领数=产量×含损耗单耗向上取整），
半成品子件自动生成子单（draft）；领料 produce_issue、产出 produce_in 均经
warehouse.services.record_movement 单一写入口；废品仅登记数量不计入完工；
produced_quantity 达标自动结单。

审批（P3-4，D19）：确认经 workflow 审批策略（doc_type=production_order，ctx 含
quantity/sku_id）——未命中策略免审直通落态；命中则保持草稿等待审批，审批通过
回调 _do_confirm 落态、驳回留痕保持草稿；取消/删除时终止或清理审批记录。
审批结果回调经 register_approval_handler（apps.ready 调用）注册。

成本（P3-3，见 costing.py）：产出 produce_in 先打运行单位成本快照，完工结单时
finalize_order_cost 按「（材料+工费）/合格数量」统一回填终值并卷积产出 SKU 成本。
"""
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal

from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from core.services import next_number
from roles.data_scope import scope_kwargs
from warehouse.models import Warehouse
from warehouse.services import record_movement

from . import costing
from .models import (
    Bom,
    BomItem,
    ProductionOrder,
    ProductionOrderLine,
    ProductionOrderLog,
)

MAX_EXPLODE_DEPTH = 20
QTY_QUANT = Decimal('0.0001')


def _to_decimal(value, field):
    try:
        return Decimal(str(value))
    except (TypeError, ValueError, ArithmeticError):
        raise ValueError(f'{field}必须是数字')


def next_bom_version(sku):
    """同一 SKU 内版本号自增：当前最大版本 + 1。"""
    top = Bom.objects.filter(sku=sku).aggregate(top=Max('version'))['top'] or 0
    return top + 1


def _validate_items(target_sku, items):
    """校验并归一化子件明细，返回 [{'sku','quantity','loss_rate'}]。"""
    if not items:
        raise ValueError('BOM 至少需要一条子件明细')
    normalized = []
    seen = set()
    for item in items:
        sku = item.get('sku')
        if sku is None:
            raise ValueError('明细必须指定子件 SKU')
        if sku.pk == target_sku.pk:
            raise ValueError('子件不能是目标 SKU 自身')
        if sku.pk in seen:
            raise ValueError(f'同一子件不能重复出现：{sku.code}')
        seen.add(sku.pk)
        quantity = _to_decimal(item.get('quantity'), '单位用量')
        loss_rate = _to_decimal(item.get('loss_rate') or 0, '损耗率')
        if quantity <= 0:
            raise ValueError(f'{sku.code} 单位用量必须大于 0')
        if loss_rate < 0 or loss_rate > 100:
            raise ValueError(f'{sku.code} 损耗率必须在 0~100 之间')
        normalized.append({'sku': sku, 'quantity': quantity, 'loss_rate': loss_rate})
    return normalized


def _assert_no_cycle(target_sku, child_sku_ids, exclude_bom_pks=()):
    """从子件沿非归档 BOM 向下 DFS，若能回到目标 SKU 则形成循环。"""
    qs = Bom.objects.exclude(status=Bom.Status.ARCHIVED)
    if exclude_bom_pks:
        qs = qs.exclude(pk__in=exclude_bom_pks)
    edges = {}
    for bom in qs.prefetch_related('items'):
        edges.setdefault(bom.sku_id, set()).update(item.sku_id for item in bom.items.all())

    stack = list(child_sku_ids)
    visited = set()
    while stack:
        current = stack.pop()
        if current == target_sku.pk:
            raise ValueError(f'子件展开将回到目标 SKU（{target_sku.code}），形成循环 BOM')
        if current in visited:
            continue
        visited.add(current)
        stack.extend(edges.get(current, ()))


@transaction.atomic
def create_bom(*, sku, items, operator=None, remark=''):
    """创建 BOM（草稿）：D20 取号 → 版本自增 → 落子件（创建即做防环校验）。"""
    normalized = _validate_items(sku, items)
    _assert_no_cycle(sku, [entry['sku'].pk for entry in normalized])

    bom = Bom.objects.create(
        code=next_number('bom'), sku=sku, version=next_bom_version(sku),
        remark=remark or '', created_by=operator,
    )
    for entry in normalized:
        BomItem.objects.create(
            bom=bom, sku=entry['sku'],
            quantity=entry['quantity'], loss_rate=entry['loss_rate'],
        )
    return bom


@transaction.atomic
def update_bom(bom, *, items=None, remark=None):
    """编辑 BOM（仅草稿）：remark 单改；items 提供时整体替换。"""
    if bom.status != Bom.Status.DRAFT:
        raise ValueError('仅草稿状态的 BOM 可以编辑')
    if remark is not None:
        bom.remark = remark
    if items is not None:
        normalized = _validate_items(bom.sku, items)
        _assert_no_cycle(
            bom.sku, [entry['sku'].pk for entry in normalized],
            exclude_bom_pks=[bom.pk],
        )
        bom.items.all().delete()
        for entry in normalized:
            BomItem.objects.create(
                bom=bom, sku=entry['sku'],
                quantity=entry['quantity'], loss_rate=entry['loss_rate'],
            )
    bom.save()
    return bom


@transaction.atomic
def activate_bom(bom, operator=None):
    """启用版本：归档同 SKU 旧启用版本；以启用后的 BOM 视图重做防环校验。"""
    if bom.status == Bom.Status.ACTIVE:
        raise ValueError('该版本已是启用状态')
    if bom.status == Bom.Status.ARCHIVED:
        raise ValueError('已归档的版本不能启用，请复制为新版本')

    items = list(bom.items.select_related('sku'))
    if not items:
        raise ValueError('空 BOM 不能启用，请先添加子件')

    old_active = Bom.objects.filter(sku=bom.sku, status=Bom.Status.ACTIVE).first()
    exclude = [old_active.pk] if old_active else []
    _assert_no_cycle(bom.sku, [item.sku_id for item in items], exclude_bom_pks=exclude)

    if old_active is not None:
        old_active.status = Bom.Status.ARCHIVED
        old_active.save(update_fields=['status', 'updated_at'])
    bom.status = Bom.Status.ACTIVE
    bom.activated_at = timezone.now()
    bom.save(update_fields=['status', 'activated_at', 'updated_at'])
    return bom


@transaction.atomic
def delete_bom(bom):
    """删除 BOM：仅草稿（子件随 BOM 级联）。"""
    if bom.status != Bom.Status.DRAFT:
        raise ValueError('仅草稿状态的 BOM 可以删除')
    bom.delete()


def _active_bom_map():
    boms = (
        Bom.objects.filter(status=Bom.Status.ACTIVE)
        .select_related('sku__product')
        .prefetch_related('items__sku__product')
    )
    return {bom.sku_id: bom for bom in boms}


def explode(sku, quantity, max_depth=MAX_EXPLODE_DEPTH):
    """按启用 BOM 多层展开需求，返回分层树（节点需求量已含损耗）。"""
    need = _to_decimal(quantity, '数量')
    if need <= 0:
        raise ValueError('数量必须大于 0')
    need = need.quantize(QTY_QUANT, rounding=ROUND_HALF_UP)
    bom_map = _active_bom_map()

    def build(sku_obj, need_qty, level, path):
        node = {
            'sku_id': sku_obj.pk, 'sku_code': sku_obj.code,
            'product_id': sku_obj.product_id,
            'product_title': sku_obj.product.title,
            'quantity': need_qty, 'level': level,
            'bom_id': None, 'bom_code': '', 'has_bom': False, 'children': [],
        }
        bom = bom_map.get(sku_obj.pk)
        if bom is None:
            return node
        if level >= max_depth:
            raise ValueError(f'BOM 展开层级超过上限（{max_depth}），请检查 BOM 数据')
        node['bom_id'] = bom.pk
        node['bom_code'] = bom.code
        node['has_bom'] = True
        for item in bom.items.all():
            if item.sku_id in path:
                raise ValueError(f'BOM 数据存在循环：{item.sku.code}')
            child_need = (need_qty * item.effective_quantity).quantize(
                QTY_QUANT, rounding=ROUND_HALF_UP,
            )
            node['children'].append(
                build(item.sku, child_need, level + 1, path | {item.sku_id})
            )
        return node

    return build(sku, need, 0, {sku.pk})


def requirement_plan(sku, quantity, max_depth=MAX_EXPLODE_DEPTH):
    """需求计算：分层展开树 + 外购件（叶子）汇总，供采购/领料参考。"""
    tree = explode(sku, quantity, max_depth=max_depth)

    leaves = {}

    def walk(node):
        if node['has_bom']:
            for child in node['children']:
                walk(child)
            return
        entry = leaves.setdefault(node['sku_id'], {
            'sku_id': node['sku_id'], 'sku_code': node['sku_code'],
            'product_title': node['product_title'], 'quantity': Decimal('0'),
        })
        entry['quantity'] += node['quantity']

    walk(tree)
    return {
        'sku_id': sku.pk, 'sku_code': sku.code, 'product_title': sku.product.title,
        'quantity': tree['quantity'], 'tree': tree,
        'leaves': sorted(leaves.values(), key=lambda e: e['sku_code']),
    }


# ---------------------------------------------------------------- 生产单

def _default_warehouse():
    return Warehouse.objects.filter(is_active=True).order_by('-is_default', 'id').first()


def _log(order, action, description='', operator=None):
    return ProductionOrderLog.objects.create(
        order=order, user=operator, action=action, description=description,
    )


def _active_bom_for(sku):
    return (
        Bom.objects.filter(sku=sku, status=Bom.Status.ACTIVE)
        .order_by('-version').first()
    )


@transaction.atomic
def create_order(*, sku, quantity, operator=None, bom=None, warehouse=None,
                 order_date=None, expected_date=None, note='', parent_order=None):
    """创建生产单（草稿）：D20 取号；BOM 缺省取 SKU 的启用版本。"""
    if not isinstance(quantity, int) or quantity <= 0:
        raise ValueError('计划产量必须为正整数')
    if bom is None:
        bom = _active_bom_for(sku)
        if bom is None:
            raise ValueError(f'{sku.code} 没有启用版本的 BOM，不能开出生产单')
    if bom.sku_id != sku.pk:
        raise ValueError('所选 BOM 与产出 SKU 不匹配')

    warehouse = warehouse or _default_warehouse()
    if warehouse is None:
        raise ValueError('没有可用仓库，请先创建仓库')

    order = ProductionOrder.objects.create(
        code=next_number('production_order'),
        bom=bom, sku=sku, quantity=quantity, warehouse=warehouse,
        order_date=order_date or timezone.localdate(),
        expected_date=expected_date, note=note or '',
        created_by=operator, parent_order=parent_order,
        **scope_kwargs(ProductionOrder, operator),
    )
    _log(order, 'created',
         f'创建生产单 {order.code}（{sku.code} x {quantity}，BOM {bom.code}）', operator)
    return order


@transaction.atomic
def update_order(order, *, operator=None, quantity=None, warehouse=None,
                 order_date=None, expected_date=None, note=None):
    """编辑生产单（仅草稿）。"""
    if order.status != ProductionOrder.Status.DRAFT:
        raise ValueError('仅草稿状态的生产单可以编辑')
    if quantity is not None:
        if not isinstance(quantity, int) or quantity <= 0:
            raise ValueError('计划产量必须为正整数')
        order.quantity = quantity
    if warehouse is not None:
        order.warehouse = warehouse
    if order_date is not None:
        order.order_date = order_date
    if expected_date is not None:
        order.expected_date = expected_date
    if note is not None:
        order.note = note
    order.save()
    _log(order, 'updated', f'编辑生产单 {order.code}', operator)
    return order


@transaction.atomic
def confirm_order(order, operator=None):
    """确认生产单（draft → confirmed）：按 BOM 快照生成领料行 + 半成品自动子单。

    D19：命中审批策略则发起审批、订单保持草稿（返回时 status 仍为 draft，待审批）；
    未命中策略（或审批流全自动节点直通）则直接确认落态。
    """
    if order.status != ProductionOrder.Status.DRAFT:
        raise ValueError(f'当前状态（{order.get_status_display()}）不能确认')
    if not order.bom.items.exists():
        raise ValueError('BOM 没有子件明细，不能确认')

    from workflow.services import request_approval
    record = request_approval(
        'production_order', order, operator=operator,
        ctx={'quantity': str(order.quantity), 'sku_id': order.sku_id},
    )
    if record is not None and record.status == 'pending':
        _log(order, 'approval_requested',
             f'触发审批策略「{record.flow.name}」，等待审批', operator)
        return order
    if record is not None:
        _log(order, 'approval_requested',
             f'审批流「{record.flow.name}」全自动节点直通', operator)
    return _do_confirm(order, operator)


@transaction.atomic
def _do_confirm(order, operator=None):
    """执行确认落态（免审直通 / 审批通过回调共用入口，幂等）。

    重新取行锁读取最新状态：全自动审批节点直通时，回调可能已在本事务内先行落态，
    调用方持有可能过期的内存对象。
    """
    order = ProductionOrder.objects.select_for_update().get(pk=order.pk)
    if order.status != ProductionOrder.Status.DRAFT:
        return order

    items = list(order.bom.items.select_related('sku__product'))
    if not items:
        raise ValueError('BOM 没有子件明细，不能确认')

    lines = []
    sub_orders = []
    for item in items:
        required = int(
            (Decimal(order.quantity) * item.effective_quantity).to_integral_value(
                rounding=ROUND_CEILING)
        )
        line = ProductionOrderLine.objects.create(
            order=order, sku=item.sku, required_quantity=required,
            uom=item.sku.product.uom,
            qty_entered=required, qty_converted=required,
        )
        lines.append(f'{line.sku.code} x{required}')

        sub_bom = _active_bom_for(item.sku)
        if sub_bom is not None:
            sub = create_order(
                sku=item.sku, quantity=required, operator=operator,
                bom=sub_bom, warehouse=order.warehouse,
                expected_date=order.expected_date,
                note=f'自动子单（{order.code}）', parent_order=order,
            )
            sub_orders.append(sub.code)

    order.status = ProductionOrder.Status.CONFIRMED
    order.confirmed_at = timezone.now()
    order.save(update_fields=['status', 'confirmed_at', 'updated_at'])
    _log(order, 'confirmed',
         f'确认生产单，领料需求：{", ".join(lines)}'
         + (f'；自动子单：{", ".join(sub_orders)}' if sub_orders else ''),
         operator)
    return order


def _on_production_approval(action, record, operator):
    """审批结果回调（workflow 调用）：通过 → 确认落态；驳回 → 留痕保持草稿（可改后重新提交）。"""
    order = ProductionOrder.objects.filter(pk=record.object_id).first()
    if order is None:
        return
    if action == 'approved':
        if order.status == ProductionOrder.Status.DRAFT:
            _do_confirm(order, operator)
    elif action == 'rejected':
        _log(order, 'approval_rejected',
             f'审批驳回（{record.flow.name}），生产单保持草稿', operator)


def register_approval_handler():
    from workflow.services import register_handler
    register_handler('production_order', _on_production_approval)


@transaction.atomic
def issue_materials(order, issue_items, operator=None):
    """分批领料：逐行累计并以 produce_issue（负数量）出库，首次领料转 in_progress。

    issue_items: [{'line_id': int, 'quantity': int}]，数量为正整数且不得超过未领数。
    """
    if order.status not in (ProductionOrder.Status.CONFIRMED, ProductionOrder.Status.IN_PROGRESS):
        raise ValueError(f'当前状态（{order.get_status_display()}）不能领料')

    lines_by_id = {line.id: line for line in order.lines.all()}
    if not issue_items:
        raise ValueError('请提供领料明细')

    issued_now = []
    for entry in issue_items:
        line = lines_by_id.get(entry.get('line_id'))
        if line is None:
            raise ValueError(f'领料明细包含不属于本单的条目：{entry.get("line_id")}')
        quantity = entry.get('quantity')
        if not isinstance(quantity, int) or quantity <= 0:
            raise ValueError('领料数量必须为正整数')
        if line.issued_quantity + quantity > line.required_quantity:
            raise ValueError(
                f'{line.sku.code} 领料数量超出未领数'
                f'（未领 {line.outstanding_quantity}，本次 {quantity}）'
            )

        record_movement(
            sku=line.sku, warehouse=order.warehouse, biz_type='produce_issue',
            quantity=-quantity, unit_cost=line.sku.cost, biz_ref=order.code,
            operator=operator, remark=f'生产领料 {order.code}',
        )
        line.issued_quantity += quantity
        line.save(update_fields=['issued_quantity'])
        issued_now.append(f'{line.sku.code} x{quantity}')

    if order.status == ProductionOrder.Status.CONFIRMED:
        order.status = ProductionOrder.Status.IN_PROGRESS
        order.started_at = timezone.now()
        order.save(update_fields=['status', 'started_at', 'updated_at'])
    _log(order, 'issued', f'领料：{", ".join(issued_now)}', operator)
    return order


@transaction.atomic
def produce_output(order, quantity=0, waste_quantity=0, operator=None, remark=''):
    """分批产出：合格品 produce_in 入库；废品仅登记；产量达标自动结单。

    quantity 为合格品数量（>=0），waste_quantity 为废品数量（>=0），至少一项为正。
    合格品数量不得超过剩余计划量（quantity 上限为计划口径，废品不占计划）。
    """
    if order.status not in (ProductionOrder.Status.CONFIRMED, ProductionOrder.Status.IN_PROGRESS):
        raise ValueError(f'当前状态（{order.get_status_display()}）不能登记产出')
    if not isinstance(quantity, int) or not isinstance(waste_quantity, int) or quantity < 0 or waste_quantity < 0:
        raise ValueError('产出数量必须为非负整数')
    if quantity == 0 and waste_quantity == 0:
        raise ValueError('合格品与废品数量不能同时为 0')
    if order.produced_quantity + quantity > order.quantity:
        raise ValueError(
            f'合格品数量超出剩余计划量（剩余 {order.remaining_quantity}，本次 {quantity}）'
        )

    if quantity > 0:
        running_unit = costing.calc_unit_cost(
            costing.total_cost(order), order.produced_quantity + quantity)
        record_movement(
            sku=order.sku, warehouse=order.warehouse, biz_type='produce_in',
            quantity=quantity, unit_cost=running_unit, biz_ref=order.code,
            operator=operator, remark=f'生产入库 {order.code}',
        )
    order.produced_quantity += quantity
    order.waste_quantity += waste_quantity

    parts = []
    if quantity:
        parts.append(f'合格品 x{quantity}')
    if waste_quantity:
        parts.append(f'废品 x{waste_quantity}')
    description = '产出：' + '，'.join(parts) + (f'（{remark}）' if remark else '')

    if order.produced_quantity >= order.quantity:
        order.status = ProductionOrder.Status.COMPLETED
        order.completed_at = timezone.now()
        order.save(update_fields=[
            'produced_quantity', 'waste_quantity', 'status', 'completed_at', 'updated_at'])
        _log(order, 'completed', description + '，产量达标自动结单', operator)
        costing.finalize_order_cost(order, operator=operator)
    else:
        if order.status == ProductionOrder.Status.CONFIRMED:
            order.status = ProductionOrder.Status.IN_PROGRESS
            order.started_at = timezone.now()
        order.save(update_fields=[
            'produced_quantity', 'waste_quantity', 'status', 'started_at', 'updated_at'])
        _log(order, 'produced', description, operator)
    return order


@transaction.atomic
def cancel_order(order, operator=None, reason=''):
    """取消生产单：仅 draft/confirmed（未领料未产出）；连带取消未开始的子单。"""
    if order.status not in (ProductionOrder.Status.DRAFT, ProductionOrder.Status.CONFIRMED):
        raise ValueError(f'当前状态（{order.get_status_display()}）不能取消')

    cancelled_subs = []
    for sub in order.sub_orders.filter(
        status__in=[ProductionOrder.Status.DRAFT, ProductionOrder.Status.CONFIRMED],
    ):
        sub.status = ProductionOrder.Status.CANCELLED
        sub.cancelled_at = timezone.now()
        sub.save(update_fields=['status', 'cancelled_at', 'updated_at'])
        _log(sub, 'cancelled', f'随父单 {order.code} 取消', operator)
        cancelled_subs.append(sub.code)

    order.status = ProductionOrder.Status.CANCELLED
    order.cancelled_at = timezone.now()
    order.save(update_fields=['status', 'cancelled_at', 'updated_at'])
    _log(order, 'cancelled',
         f'取消生产单 {order.code}' + (f'：{reason}' if reason else '')
         + (f'；连带子单：{", ".join(cancelled_subs)}' if cancelled_subs else ''),
         operator)

    from workflow.services import cancel_pending_approvals
    cancel_pending_approvals(order, operator)
    return order


@transaction.atomic
def delete_order(order):
    """删除生产单：仅草稿（领料行与日志级联，无库存影响）。"""
    if order.status != ProductionOrder.Status.DRAFT:
        raise ValueError('仅草稿状态的生产单可以删除')
    from workflow.services import purge_approvals
    purge_approvals(order)
    order.delete()
