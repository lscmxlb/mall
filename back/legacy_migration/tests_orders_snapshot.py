"""历史订单导入兜底：无商品映射仍保留快照行，订单归属默认组织。"""
import json
from decimal import Decimal

from django.test import TestCase

from legacy_migration.full_services import (
    _import_order_item, _import_orders, _link_water_base_products,
)
from legacy_migration.services import ImportContext
from orders.models import Channel, Order, OrderItem
from products.models import Product, Sku
from roles.models import Org
from water.models import WaterProductConfig


class LegacyOrderSnapshotTests(TestCase):
    def setUp(self):
        self.ctx = ImportContext()
        self.org = Org.objects.create(code='LEGACY-ORG', name='旧系统组织', is_default=True)
        self.channel = Channel.objects.create(code='legacy-snapshot', name='旧系统快照')

    def _order(self, number='LEGACY-SNAP-1'):
        return Order.objects.create(
            channel=self.channel, order_number=number, total_amount=Decimal('10.00'),
            final_amount=Decimal('10.00'), payment_method='wechat',
        )

    def _cart_row(self, product_id):
        return {
            'id': 901,
            'product_id': product_id,
            'cart_num': 2,
            'cart_info': json.dumps({
                'pay_price': '8.00',
                'sum_price': '16.00',
                'product_attr_unique': 'attr-1',
                'attrInfo': {
                    'id': 11,
                    'suk': '18.9L',
                    'attr': '18.9L/桶',
                    'image': 'https://old.example.com/water.jpg',
                    'productInfo': {'store_name': '旧系统桶装水'},
                },
            }),
        }

    def test_missing_product_keeps_snapshot_line(self):
        order = self._order()

        item = _import_order_item(self.ctx, order, self._cart_row(168), None)

        self.assertIsNone(item.product)
        self.assertIsNone(item.sku)
        self.assertEqual(item.product_name, '旧系统桶装水')
        self.assertEqual(item.quantity, 2)
        self.assertEqual(item.total_price, Decimal('16.00'))
        self.assertEqual(item.specs_snapshot['legacy_product_id'], 168)
        self.assertTrue(item.product_image.endswith('/water.jpg'))
        self.assertTrue(self.ctx.errors)

    def test_product_without_sku_keeps_snapshot_line(self):
        product = Product.objects.create(
            title='无规格旧商品', status='published', material_type='finished',
        )
        self.ctx.product_map = {'168': product.pk}
        order = self._order()

        item = _import_order_item(self.ctx, order, self._cart_row(168), None)

        self.assertEqual(item.product, product)
        self.assertIsNone(item.sku)
        self.assertEqual(item.sku_code, '')

    def test_link_base_product_sets_package_and_base_types(self):
        base = Product.objects.create(title='基础水', status='published', material_type='finished')
        package = Product.objects.create(title='促销套餐', status='published', material_type='finished')
        self.ctx.product_map = {'1': base.pk, '2': package.pk}

        _link_water_base_products(
            self.ctx,
            [{'id': 2, 'base_product_id': 1}],
            [{'id': 10, 'product_id': 1}, {'id': 11, 'product_id': 2}],
        )

        package_config = WaterProductConfig.objects.get(product=package)
        base_config = WaterProductConfig.objects.get(product=base)
        self.assertEqual(package_config.water_type, 2)
        self.assertEqual(package_config.base_product, base)
        self.assertEqual(base_config.water_type, 1)
        self.assertEqual(self.ctx._base_product_map[package.pk], base)

    def test_imported_order_gets_default_org(self):
        _import_orders(self.ctx, [{
            'id': 1, 'uid': 0, 'order_id': 'LEGACY-ORG-ORDER',
            'total_price': '10.00', 'pay_price': '10.00', 'pay_type': 'wechat',
        }], [])

        order = Order.objects.get(order_number='LEGACY-ORG-ORDER')
        self.assertEqual(order.org, self.org)