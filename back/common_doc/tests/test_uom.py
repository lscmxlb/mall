"""计量单位换算与基本单位折算（spec §4.5）。"""
from decimal import Decimal

from django.test import TestCase

from common_doc.models import UOM, UOMConversion
from common_doc.uom import (
    UomError,
    convert_quantity,
    convert_to_base,
    default_uom,
    integral_base_quantity,
    product_base_uom,
    quantize_quantity,
)
from products.models import Product


def ensure_uom(symbol, name, precision=0, is_base=False):
    uom, _ = UOM.objects.get_or_create(
        symbol=symbol,
        defaults={'name': name, 'precision': precision, 'is_base': is_base},
    )
    return uom


class UomConversionTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.pcs = ensure_uom('pcs', '件', is_base=True)
        cls.box = ensure_uom('box', '箱')
        cls.kg = ensure_uom('kg', '千克', precision=3, is_base=True)
        UOMConversion.objects.get_or_create(
            from_uom=cls.box, to_uom=cls.pcs,
            defaults={'multiply': Decimal('12'), 'divide': Decimal('1')},
        )
        cls.product = Product.objects.create(title='UOM 测试物料', uom=cls.pcs)
        cls.product_no_uom = Product.objects.create(title='无单位物料')

    def test_same_unit_passthrough(self):
        self.assertEqual(convert_quantity(Decimal('5'), self.pcs, self.pcs), Decimal('5'))

    def test_direct_conversion(self):
        self.assertEqual(convert_quantity(Decimal('2'), self.box, self.pcs), Decimal('24'))

    def test_inverse_conversion(self):
        self.assertEqual(convert_quantity(Decimal('24'), self.pcs, self.box), Decimal('2'))

    def test_missing_conversion_raises(self):
        with self.assertRaises(UomError):
            convert_quantity(Decimal('1'), self.box, self.kg)

    def test_convert_to_product_base(self):
        self.assertEqual(convert_to_base(Decimal('3'), self.box, self.product), Decimal('36'))

    def test_default_uom_is_pcs(self):
        self.assertEqual(default_uom().symbol, 'pcs')

    def test_product_base_uom_fallback(self):
        self.assertEqual(product_base_uom(self.product).symbol, 'pcs')
        self.assertEqual(product_base_uom(self.product_no_uom).symbol, 'pcs')

    def test_product_base_uom_uses_product_setting(self):
        product = Product.objects.create(title='重量物料', uom=self.kg)
        self.assertEqual(product_base_uom(product).symbol, 'kg')

    def test_integral_base_quantity(self):
        self.assertEqual(integral_base_quantity(Decimal('3'), self.box, self.product), 36)

    def test_integral_rejects_fractional_base(self):
        with self.assertRaises(UomError):
            integral_base_quantity(Decimal('0.5'), self.pcs, self.product)

    def test_integral_rejects_fractional_conversion(self):
        with self.assertRaises(UomError):
            integral_base_quantity(Decimal('0.1'), self.box, self.product)

    def test_quantize_by_uom_precision(self):
        self.assertEqual(quantize_quantity(Decimal('1.5'), self.pcs), Decimal('2'))
        self.assertEqual(quantize_quantity(Decimal('1.23456'), self.kg), Decimal('1.235'))


class UomModelValidationTest(TestCase):
    def test_conversion_rejects_same_unit(self):
        pcs = ensure_uom('pcs', '件', is_base=True)
        conversion = UOMConversion(from_uom=pcs, to_uom=pcs)
        with self.assertRaises(Exception):
            conversion.clean()

    def test_conversion_rejects_non_positive_rate(self):
        pcs = ensure_uom('pcs', '件', is_base=True)
        box = ensure_uom('box', '箱')
        conversion = UOMConversion(
            from_uom=box, to_uom=pcs, multiply=Decimal('0'), divide=Decimal('1'),
        )
        with self.assertRaises(Exception):
            conversion.clean()
