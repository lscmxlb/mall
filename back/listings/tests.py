"""P4-1 渠道 listing 底座测试：信号自动建 listing、状态机、序列化器写穿、订单门禁。"""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from listings.models import MallListing
from listings.services import ensure_mall_listing, set_shelf_status
from products.models import Product, Sku

User = get_user_model()


def _product(**kwargs):
    defaults = dict(title='测试商品', content='测试内容', status='draft')
    defaults.update(kwargs)
    return Product.objects.create(**defaults)


class MallListingSignalTest(TestCase):
    def test_orm_create_draft_creates_off_sale_listing(self):
        p = _product(status='draft')
        listing = MallListing.objects.get(product=p)
        self.assertEqual(listing.status, 'off_sale')
        self.assertIsNone(listing.on_sale_at)

    def test_orm_create_published_creates_on_sale_listing(self):
        p = _product(status='published', published_at=timezone.now())
        listing = MallListing.objects.get(product=p)
        self.assertEqual(listing.status, 'on_sale')
        self.assertIsNotNone(listing.on_sale_at)

    def test_publish_transition_auto_on_sale(self):
        p = _product(status='draft')
        self.assertEqual(MallListing.objects.get(product=p).status, 'off_sale')
        p.status = 'published'
        p.save()
        self.assertEqual(MallListing.objects.get(product=p).status, 'on_sale')

    def test_republish_after_manual_off_sale_auto_on_sale(self):
        p = _product(status='draft')
        p.status = 'published'
        p.save()
        set_shelf_status(p, 'off_sale')
        p.status = 'draft'
        p.save()
        p.status = 'published'
        p.save()
        self.assertEqual(MallListing.objects.get(product=p).status, 'on_sale')

    def test_edit_published_product_keeps_manual_off_sale(self):
        p = _product(status='draft')
        p.status = 'published'
        p.save()
        set_shelf_status(p, 'off_sale')
        p.title = '改个名字'
        p.save()
        self.assertEqual(MallListing.objects.get(product=p).status, 'off_sale')


class SetShelfStatusTest(TestCase):
    def test_on_sale_requires_published(self):
        p = _product(status='draft')
        with self.assertRaises(ValueError):
            set_shelf_status(p, 'on_sale')

    def test_off_sale_idempotent(self):
        p = _product(status='draft')
        listing = set_shelf_status(p, 'off_sale')
        self.assertEqual(listing.status, 'off_sale')
        listing = set_shelf_status(p, 'off_sale')
        self.assertEqual(listing.status, 'off_sale')

    def test_on_sale_idempotent(self):
        p = _product(status='published')
        set_shelf_status(p, 'off_sale')
        listing = set_shelf_status(p, 'on_sale')
        self.assertEqual(listing.status, 'on_sale')

    def test_invalid_status_rejected(self):
        p = _product(status='published')
        with self.assertRaises(ValueError):
            set_shelf_status(p, 'unknown')

    def test_ensure_creates_listing_for_legacy_product(self):
        p = _product(status='published', published_at=timezone.now())
        MallListing.objects.filter(product=p).delete()
        fresh = Product.objects.get(pk=p.pk)
        listing = ensure_mall_listing(fresh)
        self.assertEqual(listing.status, 'on_sale')


class ProductSerializerListingTest(TestCase):
    def test_read_is_featured_and_listing_status(self):
        from products.serializers import ProductSerializer
        p = _product(status='published')
        MallListing.objects.filter(product=p).update(is_featured=True)
        data = ProductSerializer(Product.objects.get(pk=p.pk)).data
        self.assertTrue(data['is_featured'])
        self.assertEqual(data['listing_status'], 'on_sale')

    def test_create_serializer_writes_is_featured_to_listing(self):
        from products.serializers import ProductCreateSerializer
        ser = ProductCreateSerializer(data={
            'title': '写入推荐位商品', 'content': 'x', 'status': 'published',
            'price': '9.90', 'is_featured': True,
        })
        self.assertTrue(ser.is_valid(), ser.errors)
        product = ser.save()
        self.assertTrue(MallListing.objects.get(product=product).is_featured)

    def test_update_serializer_writes_is_featured_to_listing(self):
        from products.serializers import ProductCreateSerializer
        p = _product(status='published')
        ser = ProductCreateSerializer(p, data={'is_featured': True}, partial=True)
        self.assertTrue(ser.is_valid(), ser.errors)
        ser.save()
        self.assertTrue(MallListing.objects.get(product=p).is_featured)


class OrderListingGateTest(TestCase):
    def _setup_sellable(self):
        p = _product(status='published')
        sku = Sku.objects.create(product=p, price=Decimal('10.00'))
        return p, sku

    def test_off_sale_product_rejected(self):
        from orders.serializers import OrderCreateSerializer
        p, sku = self._setup_sellable()
        set_shelf_status(p, 'off_sale')
        ser = OrderCreateSerializer(data={'items': [{'product_id': p.id, 'sku_id': sku.id, 'quantity': 1}]})
        self.assertFalse(ser.is_valid())
        self.assertIn('已下架', str(ser.errors))

    def test_no_listing_product_rejected(self):
        from orders.serializers import OrderCreateSerializer
        p, sku = self._setup_sellable()
        MallListing.objects.filter(product=p).delete()
        ser = OrderCreateSerializer(data={'items': [{'product_id': p.id, 'sku_id': sku.id, 'quantity': 1}]})
        self.assertFalse(ser.is_valid())
        self.assertIn('已下架', str(ser.errors))
