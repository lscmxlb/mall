"""计量单位换算服务（spec §4.5）：单据行数量按单位折算到物料基本单位。"""
from decimal import Decimal, ROUND_HALF_UP

from .models import UOM, UOMConversion


class UomError(ValueError):
    """单位缺失/未配置换算/折算结果非法。"""


def coerce_uom(value):
    if isinstance(value, UOM):
        return value
    if value in (None, ''):
        raise UomError('计量单位不能为空')
    uom = UOM.objects.filter(pk=value).first()
    if uom is None:
        raise UomError(f'计量单位不存在: {value}')
    return uom


def default_uom():
    """物料默认单位：优先「件(pcs)」，其次任一基准单位。"""
    uom = UOM.objects.filter(symbol='pcs', is_active=True).first()
    if uom is not None:
        return uom
    return UOM.objects.filter(is_base=True, is_active=True).order_by('id').first()


def product_base_uom(product):
    """物料基本单位：Product.uom 即库存/过账口径，未配置时回退默认单位。"""
    uom = getattr(product, 'uom', None)
    return uom if uom is not None else default_uom()


def convert_quantity(quantity, from_uom, to_uom):
    """数量换算：to = from * multiply / divide；同向记录缺失时用反向记录取倒数。"""
    quantity = Decimal(quantity)
    src = coerce_uom(from_uom)
    dst = coerce_uom(to_uom)
    if src.pk == dst.pk:
        return quantity
    row = UOMConversion.objects.filter(from_uom=src, to_uom=dst).first()
    if row is not None:
        return quantity * row.multiply / row.divide
    row = UOMConversion.objects.filter(from_uom=dst, to_uom=src).first()
    if row is not None:
        return quantity * row.divide / row.multiply
    raise UomError(f'未配置单位换算: {src.symbol} -> {dst.symbol}')


def quantize_quantity(quantity, uom):
    precision = getattr(uom, 'precision', None)
    precision = 2 if precision is None else precision
    return Decimal(quantity).quantize(Decimal(1).scaleb(-precision), rounding=ROUND_HALF_UP)


def convert_to_base(quantity, from_uom, product):
    """按物料基本单位折算（不取整）。"""
    return convert_quantity(quantity, from_uom, product_base_uom(product))


def integral_base_quantity(quantity, from_uom, product):
    """折算到基本单位并校验为整数（库存数量为整数口径）。"""
    base = convert_to_base(quantity, from_uom, product)
    if base != base.to_integral_value():
        base_uom = product_base_uom(product)
        raise UomError(
            f'折算后的基本单位数量必须为整数: {quantity} {getattr(from_uom, "symbol", "")}'
            f' = {base} {getattr(base_uom, "symbol", "")}'
        )
    return int(base)
