"""M2-1 库存维度底座测试：库位/批次/属性集维度与商品负库存开关。"""
from datetime import date
from decimal import Decimal

from django.test import TestCase

from products.models import Product
from products.services import ensure_default_sku
from warehouse.models import (
    AttributeSet, AttributeSetInstance, Locator, Lot, LotControl, Warehouse,
    WarehouseGoods,
)
from warehouse.services import available_stock, record_movement, stock_summary


def make_warehouse(code='WH-M2-1', **kwargs):
    return Warehouse.objects.create(
        name=f'仓库 {code}', code=code, contact='A', phone='1',
        province='广东', city='深圳', district='南山', address='A', **kwargs
    )


def make_sku(title='M2 商品', slug='m2-product', **kwargs):
    product = Product.objects.create(title=title, slug=slug, **kwargs)
    return ensure_default_sku(product, price='10.00')


class LocatorTest(TestCase):
    def test_default_locator_auto_created(self):
        wh = make_warehouse()
        locator = wh.default_locator()
        self.assertIsNotNone(locator)
        self.assertEqual(locator.code, 'DEFAULT')
        self.assertTrue(locator.is_default)

    def test_default_locator_is_single(self):
        wh = make_warehouse()
        second = Locator.objects.create(warehouse=wh, code='A-01', is_default=True)
        self.assertTrue(second.is_default)
        self.assertEqual(wh.locators.filter(is_default=True).count(), 1)
        self.assertFalse(wh.locators.get(code='DEFAULT').is_default)


class RecordMovementDimensionTest(TestCase):
    def test_movement_fills_locator_and_lot(self):
        sku = make_sku()
        wh = make_warehouse()
        locator = Locator.objects.create(warehouse=wh, code='A-01')
        lot = Lot.objects.create(sku=sku, code='LOT-1', produced_at=date(2030, 1, 1))
        mv = record_movement(
            sku=sku, warehouse=wh, biz_type='purchase_in', quantity=10,
            locator=locator, lot=lot, serial_no='SN-1',
        )
        self.assertEqual(mv.locator_id, locator.id)
        self.assertEqual(mv.lot_id, lot.id)
        self.assertEqual(mv.serial_no, 'SN-1')
        self.assertEqual(mv.after_quantity, 10)

    def test_dimension_rows_split_and_sum(self):
        sku = make_sku()
        wh = make_warehouse()
        lot_a = Lot.objects.create(sku=sku, code='A')
        lot_b = Lot.objects.create(sku=sku, code='B')
        record_movement(sku=sku, warehouse=wh, biz_type='purchase_in', quantity=5, lot=lot_a)
        record_movement(sku=sku, warehouse=wh, biz_type='purchase_in', quantity=7, lot=lot_b)
        self.assertEqual(WarehouseGoods.objects.filter(sku=sku, warehouse=wh).count(), 2)
        self.assertEqual(stock_summary(sku, wh), (12, 0))
        self.assertEqual(available_stock(sku), 12)
        self.assertEqual(WarehouseGoods.objects.get(sku=sku, lot=lot_a).quantity, 5)

    def test_locator_must_belong_to_warehouse(self):
        sku = make_sku()
        wh = make_warehouse()
        other = make_warehouse(code='WH-M2-2')
        locator = Locator.objects.create(warehouse=other, code='X-01')
        with self.assertRaisesMessage(ValueError, '库位不属于该仓库'):
            record_movement(
                sku=sku, warehouse=wh, biz_type='adjust', quantity=1, locator=locator,
            )

    def test_inactive_locator_rejected(self):
        sku = make_sku()
        wh = make_warehouse()
        locator = Locator.objects.create(warehouse=wh, code='X-02', is_active=False)
        with self.assertRaisesMessage(ValueError, '已停用'):
            record_movement(
                sku=sku, warehouse=wh, biz_type='adjust', quantity=1, locator=locator,
            )


class LotDimensionTest(TestCase):
    def test_track_lot_requires_lot(self):
        sku = make_sku(track_lot=True)
        wh = make_warehouse()
        with self.assertRaisesMessage(ValueError, '必须指定批次'):
            record_movement(sku=sku, warehouse=wh, biz_type='purchase_in', quantity=1)

    def test_lot_must_match_sku(self):
        sku = make_sku(track_lot=True)
        other = make_sku(title='另一商品', slug='m2-other')
        wh = make_warehouse()
        wrong_lot = Lot.objects.create(sku=other, code='LOT-X')
        with self.assertRaisesMessage(ValueError, '批次不属于该 SKU'):
            record_movement(
                sku=sku, warehouse=wh, biz_type='purchase_in', quantity=1, lot=wrong_lot,
            )

    def test_track_lot_with_lot_passes(self):
        sku = make_sku(track_lot=True, slug='m2-lot')
        wh = make_warehouse(code='WH-M2-LOT')
        lot = Lot.objects.create(sku=sku, code='LOT-OK', expiry_date=date(2031, 12, 31))
        mv = record_movement(
            sku=sku, warehouse=wh, biz_type='purchase_in', quantity=3, lot=lot,
        )
        self.assertEqual(mv.lot, lot)
        self.assertEqual(available_stock(sku), 3)

    def test_lot_control_next_code(self):
        sku = make_sku(slug='m2-lotctrl')
        ctrl = LotControl.objects.create(product=sku.product, prefix='B')
        self.assertEqual(ctrl.next_code(), 'B000001')
        self.assertEqual(ctrl.next_code(), 'B000002')
        ctrl.refresh_from_db()
        self.assertEqual(ctrl.next_seq, 3)


class AttributeDimensionTest(TestCase):
    def test_attribute_instance_dimension(self):
        sku = make_sku()
        wh = make_warehouse()
        aset = AttributeSet.objects.create(
            code='AS-COLOR', name='颜色', attributes=['颜色', '尺码'],
        )
        red = AttributeSetInstance.objects.create(
            sku=sku, attribute_set=aset, code='RED-M',
            attributes={'颜色': '红', '尺码': 'M'},
        )
        record_movement(
            sku=sku, warehouse=wh, biz_type='purchase_in', quantity=2,
            attribute_instance=red,
        )
        self.assertEqual(WarehouseGoods.objects.get(sku=sku, attribute_instance=red).quantity, 2)

    def test_attribute_instance_must_match_sku(self):
        sku = make_sku()
        other = make_sku(title='属性他商品', slug='m2-attr-other')
        wh = make_warehouse()
        inst = AttributeSetInstance.objects.create(sku=other, code='X')
        with self.assertRaisesMessage(ValueError, '属性集实例不属于该 SKU'):
            record_movement(
                sku=sku, warehouse=wh, biz_type='purchase_in', quantity=1,
                attribute_instance=inst,
            )


class NegativeStockSwitchTest(TestCase):
    def test_default_blocks_negative(self):
        sku = make_sku(slug='m2-neg-default')
        self.assertFalse(sku.product.allow_negative_stock)
        wh = make_warehouse()
        with self.assertRaisesMessage(ValueError, '库存不足'):
            record_movement(sku=sku, warehouse=wh, biz_type='sale_out', quantity=-1)

    def test_allowed_negative(self):
        sku = make_sku(slug='m2-neg-allowed')
        sku.product.allow_negative_stock = True
        sku.product.save(update_fields=['allow_negative_stock'])
        wh = make_warehouse()
        record_movement(sku=sku, warehouse=wh, biz_type='purchase_in', quantity=2)
        mv = record_movement(sku=sku, warehouse=wh, biz_type='sale_out', quantity=-5)
        self.assertEqual(mv.after_quantity, -3)
        self.assertEqual(available_stock(sku), -3)

    def test_negative_allowed_skips_lock_ceiling(self):
        sku = make_sku(slug='m2-neg-lock')
        sku.product.allow_negative_stock = True
        sku.product.save(update_fields=['allow_negative_stock'])
        wh = make_warehouse()
        record_movement(sku=sku, warehouse=wh, biz_type='sale_lock', locked_quantity=3)
        quantity, locked = stock_summary(sku, wh)
        self.assertEqual((quantity, locked), (0, 3))

    def test_lock_ceiling_still_enforced_when_not_allowed(self):
        sku = make_sku(slug='m2-lock-strict')
        wh = make_warehouse()
        with self.assertRaisesMessage(ValueError, '不能超过在库数量'):
            record_movement(sku=sku, warehouse=wh, biz_type='sale_lock', locked_quantity=1)

    def test_negative_quantity_aggregate_price(self):
        sku = make_sku(slug='m2-cost-hint')
        wh = make_warehouse()
        mv = record_movement(
            sku=sku, warehouse=wh, biz_type='purchase_in', quantity=4,
            unit_cost=Decimal('2.50'),
        )
        self.assertEqual(mv.unit_cost, Decimal('2.50'))
