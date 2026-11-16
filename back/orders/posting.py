"""商城订单财务过账（spec §5.4）：支付成功按收款制确认收入，整单退款生成红字。

订单不是 DocumentModel，直接落 Fact；幂等键为 (doc_type='mall_order', doc_id=order.id)。
成本结转（COGS）留到 M2 库存成本落地后再接，此处只记收入与销项税。
"""
from decimal import Decimal, ROUND_HALF_UP

from accounting.engine import Entry, post_external_fact, reverse_external_fact
from accounting.models import Fact, SchemaDefaultAccount
from accounting.services import AccountingError, default_schema, resolve_account

DOC_TYPE = 'mall_order'
MONEY = Decimal('0.01')


def _money(value):
    return Decimal(value or 0).quantize(MONEY, rounding=ROUND_HALF_UP)


def _settlement_key(order):
    return (
        SchemaDefaultAccount.Key.CASH
        if order.payment_method == 'cod'
        else SchemaDefaultAccount.Key.BANK
    )


def _tax_split(order):
    """按含税成交价拆收入与销项税：先按 final_amount 比例分摊，税率取商品级覆盖。"""
    items = list(order.items.select_related('product__tax_rate'))
    gross_total = sum((item.total_price for item in items), Decimal('0'))
    final = _money(order.final_amount)
    tax_total = Decimal('0')
    if gross_total > 0:
        for item in items:
            gross = _money(item.total_price * final / gross_total)
            tax_rate = getattr(getattr(item.product, 'tax_rate', None), 'rate', None) or Decimal('0')
            if tax_rate > 0:
                net = _money(gross / (Decimal('1') + tax_rate))
                tax_total += gross - net
    tax_total = min(_money(tax_total), final)
    return final - tax_total, tax_total


def _cogs_total(order):
    """M2-6：按 sale_out 流水的成本结转 COGS（主单+拆分子单）。"""
    from warehouse.models import StockMovement

    refs = [order.order_number] + list(
        order.sub_orders.values_list('order_number', flat=True))
    total = Decimal('0')
    for row in StockMovement.objects.filter(
        biz_type='sale_out', biz_ref__in=refs,
    ).values('quantity', 'unit_cost'):
        if row['unit_cost'] is None:
            continue
        total += abs(Decimal(row['quantity'])) * Decimal(row['unit_cost'])
    return _money(total)


def _paid_on(order):
    from django.utils import timezone

    payment = (
        order.payments.filter(status='success').order_by('paid_at', 'id').first()
    )
    if payment is not None and payment.paid_at is not None:
        return timezone.localdate(payment.paid_at)
    return timezone.localdate(order.created_at)


def post_mall_order(order):
    """支付成功：借 银行/现金，贷 收入 + 销项税；重复调用幂等重建。"""
    schema = default_schema()
    revenue, tax = _tax_split(order)
    description = f'订单 {order.order_number}'
    entries = [
        Entry(
            account=resolve_account(schema, _settlement_key(order)),
            debit=_money(order.final_amount), description=f'{description} 收款',
            org=order.org,
        ),
        Entry(
            account=resolve_account(schema, SchemaDefaultAccount.Key.REVENUE),
            credit=revenue, description=description, org=order.org,
        ),
    ]
    if tax > 0:
        entries.append(Entry(
            account=resolve_account(schema, SchemaDefaultAccount.Key.TAX_OUTPUT),
            credit=tax, description=f'{description} 销项税', org=order.org,
        ))
    cogs = _cogs_total(order)
    if cogs > 0:
        entries.append(Entry(
            account=resolve_account(schema, SchemaDefaultAccount.Key.COGS),
            debit=cogs, description=f'{description} 成本结转', org=order.org,
        ))
        entries.append(Entry(
            account=resolve_account(schema, SchemaDefaultAccount.Key.INVENTORY),
            credit=cogs, description=f'{description} 库存结转', org=order.org,
        ))
    return post_external_fact(
        doc_type=DOC_TYPE,
        doc_id=order.pk,
        doc_no=order.order_number,
        schema=schema,
        currency=schema.currency,
        conversion_rate=1,
        date_acct=_paid_on(order),
        entries=entries,
        org=order.org,
        created_by=getattr(order, 'user', None),
        description=description,
    )


def reverse_mall_order(order):
    """整单退款：生成红字；没有原始分录（支付时过账失败）时返回 None。"""
    try:
        return reverse_external_fact(
            doc_type=DOC_TYPE, doc_id=order.pk, description=f'退款 {order.order_number}',
        )
    except AccountingError:
        return None


def has_original(order):
    return Fact.objects.filter(
        doc_type=DOC_TYPE, doc_id=order.pk, kind=Fact.Kind.ORIGINAL,
    ).exists()


def has_reversal(order):
    return Fact.objects.filter(
        doc_type=DOC_TYPE, doc_id=order.pk, kind=Fact.Kind.REVERSAL,
    ).exists()
