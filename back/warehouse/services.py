"""仓储域服务：库存聚合与流水写入口（P1-3 补全 record/lock/unlock）。"""
from django.db import transaction
from django.db.models import F, Sum

from roles.data_scope import scope_kwargs

from .models import StockMovement, WarehouseGoods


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


@transaction.atomic
def record_movement(sku, warehouse, biz_type, quantity=0, locked_quantity=0,
                    biz_ref='', unit_cost=None, operator=None, remark=''):
    """库存唯一写入口：行锁更新 WarehouseGoods 缓存并落 StockMovement 流水。

    quantity 为数量变动（+入/−出），locked_quantity 为锁定变动（+锁/−放）。
    数量/锁定均不得为负，且锁定不得超过在库数量；违反抛 ValueError。
    """
    if not quantity and not locked_quantity:
        raise ValueError('数量与锁定变动不能同时为 0')
    if biz_type not in dict(StockMovement.BIZ_TYPE_CHOICES):
        raise ValueError(f'未知业务类型: {biz_type}')

    wg, _ = WarehouseGoods.objects.get_or_create(
        warehouse=warehouse, product=sku.product, sku=sku,
    )
    wg = WarehouseGoods.objects.select_for_update().get(pk=wg.pk)

    before_q, before_l = wg.quantity, wg.locked_quantity
    after_q = before_q + quantity
    after_l = before_l + locked_quantity
    if after_q < 0:
        raise ValueError(f'库存不足：当前 {before_q}，变动 {quantity:+d}')
    if after_l < 0:
        raise ValueError(f'锁定不足：当前锁定 {before_l}，变动 {locked_quantity:+d}')
    if after_l > after_q:
        raise ValueError(f'锁定数量({after_l})不能超过在库数量({after_q})')

    wg.quantity = after_q
    wg.locked_quantity = after_l
    wg.save(update_fields=['quantity', 'locked_quantity', 'updated_at'])

    return StockMovement.objects.create(
        sku=sku, warehouse=warehouse, biz_type=biz_type,
        quantity=quantity, locked_quantity=locked_quantity,
        before_quantity=before_q, after_quantity=after_q,
        before_locked=before_l, after_locked=after_l,
        biz_ref=biz_ref, unit_cost=unit_cost, operator=operator, remark=remark,
        **scope_kwargs(StockMovement, operator),
    )


def lock_stock(sku, warehouse, quantity, biz_ref='', operator=None, remark=''):
    """销售锁定：可用库存减少（数量不动，锁定 +quantity）。"""
    return record_movement(
        sku=sku, warehouse=warehouse, biz_type='sale_lock',
        locked_quantity=quantity, biz_ref=biz_ref, operator=operator, remark=remark,
    )


def unlock_stock(sku, warehouse, quantity, biz_ref='', operator=None, remark=''):
    """取消释放：可用库存恢复（数量不动，锁定 −quantity）。"""
    return record_movement(
        sku=sku, warehouse=warehouse, biz_type='sale_unlock',
        locked_quantity=-quantity, biz_ref=biz_ref, operator=operator, remark=remark,
    )
