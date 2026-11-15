"""采购单 UOM 录入与基本单位折算（spec §4.5）。"""
from decimal import Decimal

from django.test import TestCase

from common_doc.models import UOM, UOMConversion
from partners.models import BusinessPartner
from products.models import Product, Sku
from purchase import services
from warehouse.models import Warehouse


class PurchaseUomOrderTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.partner = BusinessPartner.objects.create(code='P-UOM-TEST', name='UOM 测试供应商')
        cls.warehouse = Warehouse.objects.create(
            name='UOM 测试仓', code='WH-UOM-TEST', contact='张三', phone='13800000000',
            province='广东', city='深圳', district='南山', address='测试地址',
        )
        cls.pcs = UOM.objects.get_or_create(
            symbol='pcs', defaults={'name': '件', 'precision': 0, 'is_base': True},
        )[0]
        cls.box = UOM.objects.get_or_create(
            symbol='box', defaults={'name': '箱', 'precision': 0},
        )[0]
        UOMConversion.objects.get_or_create(
            from_uom=cls.box, to_uom=cls.pcs,
            defaults={'multiply': Decimal('12'), 'divide': Decimal('1')},
        )
        cls.product = Product.objects.create(title='UOM 采购物料', uom=cls.pcs)
        cls.sku = Sku.objects.create(product=cls.product, code='SKU-UOM-TEST', price=Decimal('10'))

    def _create(self, item):
        return services.create_order(
            partner=self.partner, items=[item], warehouse=self.warehouse,
        )

    def test_create_order_converts_entered_qty_to_base(self):
        order = self._create({
            'sku': self.sku, 'unit_price': Decimal('10'),
            'uom': self.box, 'qty_entered': Decimal('2'),
        })
        item = order.items.get()
        self.assertEqual(item.quantity, 24)
        self.assertEqual(item.qty_entered, Decimal('2'))
        self.assertEqual(item.qty_converted, Decimal('24'))
        self.assertEqual(item.uom_id, self.box.id)
        self.assertEqual(order.total_amount, Decimal('240'))

    def test_create_order_backward_compatible_quantity(self):
        order = self._create({'sku': self.sku, 'unit_price': Decimal('5'), 'quantity': 3})
        item = order.items.get()
        self.assertEqual(item.quantity, 3)
        self.assertEqual(item.qty_entered, Decimal('3'))
        self.assertEqual(item.uom_id, self.pcs.id)

    def test_create_order_rejects_fractional_base_quantity(self):
        with self.assertRaises(ValueError):
            self._create({
                'sku': self.sku, 'unit_price': Decimal('10'),
                'uom': self.box, 'qty_entered': Decimal('0.1'),
            })
