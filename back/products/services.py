"""商品域服务：默认 SKU 机制（无规格商品恒有且仅有一个默认 SKU）。"""
from .models import Product, Sku


def ensure_default_sku(product, **fields):
    """无规格商品保证有默认 SKU（规格组合为空）；已存在则返回原 SKU。"""
    if product.has_specs:
        raise ValueError('多规格商品不适用默认 SKU')
    sku = product.skus.order_by('id').first()
    if sku:
        return sku
    return Sku.objects.create(product=product, **fields)
