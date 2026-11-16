"""取价服务（Spec §7.1）：按价目表版本/有效期/客户/数量解析价格与折扣。

定价公式通过注册表扩展：M3 只注册 fixed；floating/pending/locked 留给下一期
大宗交易（BULK_TRADE_SPEC_R1），业务代码不感知具体公式。
"""
from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from django.db.models import F, Q

from .models import DiscountBreak, PriceList, PriceListVersion, ProductPrice

MONEY = Decimal('0.01')
PRICE_PRECISION = Decimal('0.000001')


class PricingError(Exception):
    """取价失败（无价目表/无适用价格/公式未开放）。"""


# ---------------------------------------------------------------------------
# 定价公式注册表（R1）
# ---------------------------------------------------------------------------

FORMULA_RESOLVERS = {}


def register_formula_resolver(mode, resolver):
    """注册定价公式解析器。resolver(price=..., version=..., **ctx) -> Decimal。"""
    if not callable(resolver):
        raise TypeError('定价公式解析器必须可调用')
    FORMULA_RESOLVERS[mode] = resolver


def _fixed_resolver(*, price, version=None, **ctx):
    return Decimal(str(price))


register_formula_resolver(PriceListVersion.PricingMode.FIXED, _fixed_resolver)


def resolve_formula(mode, **context):
    resolver = FORMULA_RESOLVERS.get(mode)
    if resolver is None:
        raise PricingError(f'定价模式「{mode}」尚未开放（大宗交易预留）')
    return Decimal(resolver(**context))


# ---------------------------------------------------------------------------
# 取价
# ---------------------------------------------------------------------------

def _as_decimal(value, default='0'):
    if value is None or value == '':
        return Decimal(default)
    return Decimal(str(value))


def _select_version(price_list, on_date):
    return (
        price_list.versions.filter(
            is_active=True, valid_from__lte=on_date,
        )
        .filter(Q(valid_to__isnull=True) | Q(valid_to__gte=on_date))
        .order_by('-valid_from', '-version_no')
        .first()
    )


def _matching_breaks(schema, sku, partner, qty):
    """返回当前方案下适用的折扣档（按折扣百分比从高到低）。"""
    if schema is None:
        return []
    breaks = list(
        schema.breaks.select_related('category', 'partner').filter(
            Q(category__isnull=True) | Q(category__in=sku.product.categories.all()),
        )
    )
    matched = []
    for brk in breaks:
        if brk.partner_id and (partner is None or brk.partner_id != partner.pk):
            continue
        if brk.category_id and not sku.product.categories.filter(pk=brk.category_id).exists():
            continue
        if qty < brk.min_qty:
            continue
        if brk.max_qty is not None and qty > brk.max_qty:
            continue
        matched.append(brk)
    matched.sort(key=lambda row: (row.discount_percent, -row.seq), reverse=True)
    return matched


def _price_row(version, sku, partner, qty, uom):
    qs = version.prices.filter(sku=sku, is_active=True, min_qty__lte=qty)
    partner_filter = Q(partner__isnull=True)
    if partner is not None:
        partner_filter |= Q(partner=partner)
    qs = qs.filter(partner_filter)
    if uom is not None:
        qs = qs.filter(Q(uom__isnull=True) | Q(uom=uom))
    else:
        qs = qs.filter(uom__isnull=True)
    return (
        qs.select_related('partner', 'uom', 'discount_schema')
        .order_by(F('partner_id').desc(nulls_last=True), '-min_qty', 'id')
        .first()
    )


def resolve_price(
    sku, *, qty=Decimal('1'), list_type=PriceList.ListType.SALES,
    partner=None, on_date=None, currency=None, uom=None, price_list=None,
):
    """解析商品价格。

    返回 dict：price_list / version / price 行、基础价、折扣与最终价。
    找不到适用价格抛 PricingError。指定 price_list 时只在该价目表内取价
    （POS 终端可绑定专用零售价目表）。
    """
    qty = _as_decimal(qty)
    if qty <= 0:
        raise PricingError('取价数量必须大于 0')
    on_date = on_date or date.today()

    lists = (
        PriceList.objects.filter(is_active=True, list_type=list_type)
        .select_related('currency', 'discount_schema')
        .order_by('-priority', 'id')
    )
    if price_list is not None:
        lists = lists.filter(pk=price_list.pk)
    if currency is not None:
        lists = lists.filter(currency=currency)


    for price_list in lists:
        version = _select_version(price_list, on_date)
        if version is None:
            continue
        row = _price_row(version, sku, partner, qty, uom)
        if row is None:
            continue

        base_price = resolve_formula(
            version.pricing_mode, price=row.price, version=version,
            sku=sku, partner=partner, qty=qty, on_date=on_date,
        )
        schema = row.discount_schema or price_list.discount_schema
        breaks = _matching_breaks(schema, sku, partner, qty)
        discount_percent = breaks[0].discount_percent if breaks else Decimal('0')
        final_price = (
            base_price * (Decimal('1') - discount_percent / Decimal('100'))
        ).quantize(PRICE_PRECISION, rounding=ROUND_HALF_UP)

        return {
            'price_list': price_list,
            'version': version,
            'price_row': row,
            'base_price': base_price.quantize(PRICE_PRECISION, rounding=ROUND_HALF_UP),
            'discount_schema': schema,
            'discount_percent': discount_percent,
            'final_price': final_price,
            'currency': price_list.currency,
            'uom': row.uom or getattr(sku.product, 'uom', None),
        }

    raise PricingError('未找到适用价格（检查价目表有效期、客户与起订量）')
