"""生产过账（M4-1 DocProduction）：完工成本结转会计（借库存 / 贷 WIP）。

分录（每笔均借贷平衡，组织段取生产单 org）：
    借  生产成本—基本生产成本（WIP）        材料成本
    贷  库存商品                            材料成本
    借  生产成本—基本生产成本（WIP）        工费合计
    贷  应付职工薪酬（LABOR_COST）          工费合计
    借  库存商品                            产出价值（单位成本 × 合格数量）
    贷  生产成本—基本生产成本（WIP）        产出价值

WIP 净额 = 材料 + 工费 − 产出价值（通常为分摊尾差），反映未结损失。
完工结单（finalize_order_cost）后自动过账；会计未配置时留痕 posted=error，
可经 /api/production/orders/<pk>/post/ 或异步补偿重试。
"""
from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction
from django.utils import timezone

from accounting.engine import Entry, post_external_fact
from accounting.models import SchemaDefaultAccount
from accounting.services import AccountingError, default_schema, resolve_account
from common_doc.doc_status import Posted

from . import costing
from .models import ProductionOrder, ProductionOrderLog

CENT = Decimal('0.01')


def _money(value):
    return Decimal(value or 0).quantize(CENT, rounding=ROUND_HALF_UP)


def _resolve(schema, key):
    return resolve_account(schema, key)


def build_entries(order, *, material, labor, output_value):
    """构造生产完工分录（仅非零金额参与；材料/工费/产出各自平衡）。"""
    schema = default_schema()
    entries = []
    if material > 0:
        entries.append(Entry(
            account=_resolve(schema, SchemaDefaultAccount.Key.PRODUCTION_WIP),
            debit=material, description=f'生产领料 {order.code}', org=order.org,
        ))
        entries.append(Entry(
            account=_resolve(schema, SchemaDefaultAccount.Key.INVENTORY),
            credit=material, description=f'生产领料 {order.code}', org=order.org,
        ))
    if labor > 0:
        entries.append(Entry(
            account=_resolve(schema, SchemaDefaultAccount.Key.PRODUCTION_WIP),
            debit=labor, description=f'生产工费 {order.code}', org=order.org,
        ))
        entries.append(Entry(
            account=_resolve(schema, SchemaDefaultAccount.Key.LABOR_COST),
            credit=labor, description=f'生产工费 {order.code}', org=order.org,
        ))
    if output_value > 0:
        entries.append(Entry(
            account=_resolve(schema, SchemaDefaultAccount.Key.INVENTORY),
            debit=output_value, description=f'生产完工入库 {order.code}', org=order.org,
        ))
        entries.append(Entry(
            account=_resolve(schema, SchemaDefaultAccount.Key.PRODUCTION_WIP),
            credit=output_value, description=f'生产完工入库 {order.code}', org=order.org,
        ))
    return schema, entries


@transaction.atomic
def post_production(order, operator=None):
    """生产单完工过账（幂等：已过账直接返回）。"""
    order = ProductionOrder.objects.select_for_update().get(pk=order.pk)
    if order.status != ProductionOrder.Status.COMPLETED:
        raise ValueError('仅已完工的生产单可以过账')
    if order.posted == Posted.POSTED:
        return order

    material = costing.material_cost(order)
    labor = costing.labor_cost(order)
    unit = costing.calc_unit_cost(material + labor, order.produced_quantity)
    output_value = _money((unit or Decimal('0.00')) * order.produced_quantity)
    if material <= 0 and labor <= 0:
        raise ValueError('生产单无材料/工费成本，无需过账')

    schema, entries = build_entries(
        order, material=material, labor=labor, output_value=output_value,
    )
    if not entries:
        raise ValueError('生产单无有效分录，无需过账')

    date_acct = order.completed_at.date() if order.completed_at else order.order_date
    post_external_fact(
        doc_type='production',
        doc_id=order.pk,
        doc_no=order.code,
        schema=schema,
        currency=schema.currency,
        conversion_rate=Decimal('1'),
        date_acct=date_acct,
        entries=entries,
        org=order.org,
        created_by=operator or order.created_by,
        description=f'生产完工结转 {order.code}',
    )

    order.posted = Posted.POSTED
    order.posting_note = ''
    order.save(update_fields=['posted', 'posting_note', 'updated_at'])
    ProductionOrderLog.objects.create(
        order=order, user=operator, action='posted',
        description=(
            f'生产过账：材料 ¥{material} + 工费 ¥{labor} = ¥{material + labor}，'
            f'完工入库 ¥{output_value}'
        ),
    )
    return order


def try_post_production(order, operator=None):
    """完工后自动过账的容错入口：会计未就绪时留痕，不阻断结单。"""
    try:
        return post_production(order, operator=operator)
    except (AccountingError, ValueError) as exc:
        order.posted = Posted.ERROR
        order.posting_note = str(exc)[:2000]
        order.save(update_fields=['posted', 'posting_note', 'updated_at'])
        ProductionOrderLog.objects.create(
            order=order, user=operator, action='posting_failed',
            description=f'生产过账失败，待重试：{exc}'[:300],
        )
        return order


class ProductionPostingAdapter:
    """register_posting_adapter('production', ...) 适配器（异步补偿使用）。"""

    def post(self, doc):
        return post_production(doc)


def reverse_production(order, description=''):
    """红冲生产分录（如需人工撤销，保留接口）。"""
    from accounting.engine import reverse_external_fact

    return reverse_external_fact(
        doc_type='production', doc_id=order.pk,
        description=description or f'冲销生产 {order.code}',
    )
