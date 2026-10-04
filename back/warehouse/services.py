"""仓储域服务：库存聚合与流水写入口（P1-3 补全 record/lock/unlock）。"""
from django.db.models import F, Sum

from .models import WarehouseGoods


def available_stock(sku):
    """SKU 可用库存 = 全部启用仓库 (quantity - locked_quantity) 汇总。"""
    agg = WarehouseGoods.objects.filter(
        sku=sku, warehouse__is_active=True,
    ).aggregate(total=Sum(F('quantity') - F('locked_quantity')))
    return agg['total'] or 0


def available_stock_map(sku_ids):
    """批量可用库存 {sku_id: qty}。"""
    rows = (
        WarehouseGoods.objects
        .filter(sku_id__in=list(sku_ids), warehouse__is_active=True)
        .values('sku_id')
        .annotate(total=Sum(F('quantity') - F('locked_quantity')))
    )
    return {row['sku_id']: row['total'] or 0 for row in rows}
