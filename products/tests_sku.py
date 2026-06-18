"""SKU规格模块测试"""
from django.test import TestCase
from django.contrib.auth import get_user_model
from decimal import Decimal

User = get_user_model()

from products.models import Product, GoodsSpecType, GoodsSpecValue, GoodsSpecBase
from content.models import MediaFile


class SKUModelTest(TestCase):
    """SKU模型测试"""

    def setUp(self):
        self.product = Product.objects.create(
            title='测试T恤', slug='test-tshirt', price=99.00, stock=100, sku='TSHIRT-001'
        )

    def test_spec_type_creation(self):
        """规格类型创建"""
        spec_type = GoodsSpecType.objects.create(product=self.product, name='颜色')
        self.assertEqual(spec_type.name, '颜色')
        self.assertEqual(self.product.spec_types.count(), 1)

    def test_spec_value_creation(self):
        """规格值创建"""
        spec_type = GoodsSpecType.objects.create(product=self.product, name='颜色')
        value = GoodsSpecValue.objects.create(spec_type=spec_type, name='红色')
        self.assertEqual(value.name, '红色')
        self.assertEqual(spec_type.values.count(), 1)

    def test_sku_creation(self):
        """SKU创建"""
        spec_type = GoodsSpecType.objects.create(product=self.product, name='颜色')
        red = GoodsSpecValue.objects.create(spec_type=spec_type, name='红色')
        blue = GoodsSpecValue.objects.create(spec_type=spec_type, name='蓝色')

        sku = GoodsSpecBase.objects.create(
            product=self.product,
            coding='TSHIRT-RED-L',
            price=Decimal('99.00'),
            original_price=Decimal('129.00'),
            inventory=50,
            weight=Decimal('0.3'),
            barcode='6901234567890',
        )
        sku.specs.add(red)
        self.assertEqual(sku.price, Decimal('99.00'))
        self.assertEqual(sku.inventory, 50)
        self.assertEqual(sku.specs.count(), 1)

    def test_sku_cascade_delete(self):
        """商品删除时SKU级联删除"""
        spec_type = GoodsSpecType.objects.create(product=self.product, name='颜色')
        red = GoodsSpecValue.objects.create(spec_type=spec_type, name='红色')
        sku = GoodsSpecBase.objects.create(
            product=self.product, coding='RED', price=Decimal('99.00'), inventory=10
        )
        sku_id = sku.id
        self.product.delete()
        self.assertEqual(GoodsSpecBase.objects.filter(id=sku_id).count(), 0)

    def test_product_has_specs_field(self):
        """商品has_specs字段"""
        self.assertFalse(self.product.has_specs)
        self.product.has_specs = True
        self.product.save()
        self.product.refresh_from_db()
        self.assertTrue(self.product.has_specs)

    def test_multiple_spec_types(self):
        """多规格类型"""
        color_type = GoodsSpecType.objects.create(product=self.product, name='颜色', sort_order=1)
        size_type = GoodsSpecType.objects.create(product=self.product, name='尺码', sort_order=2)

        red = GoodsSpecValue.objects.create(spec_type=color_type, name='红色')
        blue = GoodsSpecValue.objects.create(spec_type=color_type, name='蓝色')
        s = GoodsSpecValue.objects.create(spec_type=size_type, name='S')
        m = GoodsSpecValue.objects.create(spec_type=size_type, name='M')

        # 创建4个SKU组合
        sku_red_s = GoodsSpecBase.objects.create(product=self.product, coding='RED-S', price=Decimal('99.00'), inventory=10)
        sku_red_s.specs.add(red, s)

        sku_red_m = GoodsSpecBase.objects.create(product=self.product, coding='RED-M', price=Decimal('99.00'), inventory=20)
        sku_red_m.specs.add(red, m)

        self.assertEqual(self.product.skus.count(), 2)
        self.assertEqual(sku_red_s.specs.count(), 2)

    def test_spec_type_ordering(self):
        """规格类型排序"""
        size = GoodsSpecType.objects.create(product=self.product, name='尺码', sort_order=2)
        color = GoodsSpecType.objects.create(product=self.product, name='颜色', sort_order=1)
        types = list(self.product.spec_types.all())
        self.assertEqual(types[0].name, '颜色')
        self.assertEqual(types[1].name, '尺码')

    def test_sku_string_representation(self):
        """SKU字符串表示"""
        spec_type = GoodsSpecType.objects.create(product=self.product, name='颜色')
        red = GoodsSpecValue.objects.create(spec_type=spec_type, name='红色')
        sku = GoodsSpecBase.objects.create(product=self.product, price=Decimal('99.00'), inventory=10)
        sku.specs.add(red)
        self.assertIn('红色', str(sku))
        self.assertIn('99.00', str(sku))

    def test_bulk_sku_creation_scenario(self):
        """批量SKU场景：3颜色 x 3尺码 = 9个SKU"""
        color_type = GoodsSpecType.objects.create(product=self.product, name='颜色')
        size_type = GoodsSpecType.objects.create(product=self.product, name='尺码')

        colors = [GoodsSpecValue.objects.create(spec_type=color_type, name=c) for c in ['红', '绿', '蓝']]
        sizes = [GoodsSpecValue.objects.create(spec_type=size_type, name=s) for s in ['S', 'M', 'L']]

        skus = []
        for color in colors:
            for size in sizes:
                sku = GoodsSpecBase.objects.create(
                    product=self.product,
                    coding=f'{color.name}-{size.name}',
                    price=Decimal('99.00'),
                    inventory=10,
                )
                sku.specs.add(color, size)
                skus.append(sku)

        self.assertEqual(len(skus), 9)
        self.assertEqual(self.product.skus.count(), 9)
