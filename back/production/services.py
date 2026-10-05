"""BOM 服务层（D24）：多层展开、防环校验、版本与启用管理。

展开规则：仅启用（active）版本的 BOM 参与展开；未挂启用 BOM 的子件视为外购件（叶子）。
需求量 = 上层数量 × 单位用量 × (1 + 损耗率/100)，四舍五入到 4 位小数。
防环校验按「非归档」版本全量检查（草稿随时可能启用，宁严勿漏），创建/编辑/启用三处入口均校验。
"""
from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from core.services import next_number

from .models import Bom, BomItem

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
