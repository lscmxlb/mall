"""仓储域服务：库存聚合与流水写入口（P1-3 补全 record/lock/unlock；M2-1 维度扩展）。"""
from django.db import transaction
from django.db.models import F, Sum

from roles.data_scope import scope_kwargs

from .models import Locator, StockMovement, Warehouse, WarehouseGoods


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


def resolve_locator(warehouse, locator=None):
    """解析库存维度库位：缺省取仓库默认库位；停用或跨仓报错。"""
    if locator is None:
        locator = warehouse.default_locator()
        if locator is None:
            locator = Locator.objects.create(
                warehouse=warehouse, code='DEFAULT', name='默认库位', is_default=True,
            )
    else:
        if locator.warehouse_id != warehouse.id:
            raise ValueError('库位不属于该仓库')
    if not locator.is_active:
        raise ValueError(f'库位 {locator.code} 已停用')
    return locator


def stock_summary(sku, warehouse):
    """某 SKU 在某仓库的 (在库数量, 锁定数量)，跨库位/批次汇总。"""
    agg = WarehouseGoods.objects.filter(sku=sku, warehouse=warehouse).aggregate(
        quantity=Sum('quantity'), locked=Sum('locked_quantity'),
    )
    return agg['quantity'] or 0, agg['locked'] or 0


def _validate_dimensions(sku, lot, attribute_instance):
    product = sku.product
    if product.track_lot and lot is None:
        raise ValueError('该商品启用批次管理，必须指定批次')
    if lot is not None and lot.sku_id != sku.id:
        raise ValueError('批次不属于该 SKU')
    if attribute_instance is not None and attribute_instance.sku_id not in (None, sku.id):
        raise ValueError('属性集实例不属于该 SKU')


@transaction.atomic
def record_movement(sku, warehouse, biz_type, quantity=0, locked_quantity=0,
                    biz_ref='', unit_cost=None, operator=None, remark='',
                    locator=None, lot=None, attribute_instance=None, serial_no=''):
    """库存唯一写入口：行锁更新 WarehouseGoods 缓存并落 StockMovement 流水。

    quantity 为数量变动（+入/−出），locked_quantity 为锁定变动（+锁/−放）。
    M2-1：库存维度为 仓×库位×SKU×批次×属性集；库位缺省取仓库默认库位。
    负库存：仅当 Product.allow_negative_stock=True 时允许出库为负；默认严格拦截。
    """
    if not quantity and not locked_quantity:
        raise ValueError('数量与锁定变动不能同时为 0')
    if biz_type not in dict(StockMovement.BIZ_TYPE_CHOICES):
        raise ValueError(f'未知业务类型: {biz_type}')

    product = sku.product
    _validate_dimensions(sku, lot, attribute_instance)
    locator = resolve_locator(warehouse, locator)

    # 同仓串行化：批次/属性集为空时数据库唯一键对 NULL 不去重，靠行锁保证补建不重复
    Warehouse.objects.select_for_update().get(pk=warehouse.pk)

    wg, _ = WarehouseGoods.objects.get_or_create(
        warehouse=warehouse, locator=locator, product=product, sku=sku,
        lot=lot, attribute_instance=attribute_instance,
    )
    wg = WarehouseGoods.objects.select_for_update().get(pk=wg.pk)

    before_q, before_l = wg.quantity, wg.locked_quantity
    after_q = before_q + quantity
    after_l = before_l + locked_quantity
    allow_negative = bool(product.allow_negative_stock)
    if after_q < 0 and not allow_negative:
        raise ValueError(f'库存不足：当前 {before_q}，变动 {quantity:+d}')
    if after_l < 0:
        raise ValueError(f'锁定不足：当前锁定 {before_l}，变动 {locked_quantity:+d}')
    if after_l > after_q and not allow_negative:
        raise ValueError(f'锁定数量({after_l})不能超过在库数量({after_q})')

    wg.quantity = after_q
    wg.locked_quantity = after_l
    wg.save(update_fields=['quantity', 'locked_quantity', 'updated_at'])

    movement = StockMovement.objects.create(
        sku=sku, warehouse=warehouse, biz_type=biz_type,
        locator=locator, lot=lot, attribute_instance=attribute_instance,
        serial_no=serial_no,
        quantity=quantity, locked_quantity=locked_quantity,
        before_quantity=before_q, after_quantity=after_q,
        before_locked=before_l, after_locked=after_l,
        biz_ref=biz_ref, unit_cost=unit_cost, operator=operator, remark=remark,
        **scope_kwargs(StockMovement, operator),
    )
    # M2-3：数量落库后由成本引擎派生金额/成本层（出库可能回填 unit_cost）
    from . import costing

    costing.post_movement(movement)
    return movement


def lock_stock(sku, warehouse, quantity, biz_ref='', operator=None, remark='',
               locator=None, lot=None, attribute_instance=None):
    """销售锁定：可用库存减少（数量不动，锁定 +quantity）。"""
    return record_movement(
        sku=sku, warehouse=warehouse, biz_type='sale_lock',
        locked_quantity=quantity, biz_ref=biz_ref, operator=operator, remark=remark,
        locator=locator, lot=lot, attribute_instance=attribute_instance,
    )


def unlock_stock(sku, warehouse, quantity, biz_ref='', operator=None, remark='',
                 locator=None, lot=None, attribute_instance=None):
    """取消释放：可用库存恢复（数量不动，锁定 −quantity）。"""
    return record_movement(
        sku=sku, warehouse=warehouse, biz_type='sale_unlock',
        locked_quantity=-quantity, biz_ref=biz_ref, operator=operator, remark=remark,
        locator=locator, lot=lot, attribute_instance=attribute_instance,
    )
