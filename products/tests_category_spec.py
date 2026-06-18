"""Tests for Category and Spec management APIs"""
from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework.authtoken.models import Token
from django.contrib.auth import get_user_model
from content.models import Category, Tag
from products.models import Product, GoodsSpecType, GoodsSpecValue, GoodsSpecBase

User = get_user_model()


class CategoryAPITest(TestCase):
    def setUp(self):
        self.public_client = APIClient()
        self.admin = User.objects.create_superuser('admin', 'admin@test.com', 'admin123')
        self.admin_token = Token.objects.create(user=self.admin)
        self.admin_client = APIClient()
        self.admin_client.credentials(HTTP_AUTHORIZATION=f'Token {self.admin_token.key}')

    def test_category_list_empty(self):
        res = self.public_client.get('/api/content/categories/')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['results'], [])

    def test_category_list_with_tree(self):
        parent = Category.objects.create(name='电子产品')
        child = Category.objects.create(name='手机', parent=parent)
        res = self.public_client.get('/api/content/categories/')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(res.data['results']), 1)
        self.assertEqual(len(res.data['results'][0]['children']), 1)

    def test_category_flat(self):
        p = Category.objects.create(name='电子产品')
        Category.objects.create(name='手机', parent=p)
        Category.objects.create(name='服装')
        res = self.public_client.get('/api/content/categories/flat/')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['count'], 3)

    def test_category_create_unauthenticated(self):
        res = self.public_client.post('/api/content/categories/create/', {'name': 'Test'})
        self.assertEqual(res.status_code, 401)

    def test_category_create_as_admin(self):
        res = self.admin_client.post('/api/content/categories/create/', {'name': 'Test', 'slug': 'test'})
        self.assertEqual(res.status_code, 201)
        self.assertTrue(Category.objects.filter(name='Test').exists())

    def test_category_create_without_name(self):
        res = self.admin_client.post('/api/content/categories/create/', {})
        self.assertEqual(res.status_code, 400)

    def test_category_update(self):
        cat = Category.objects.create(name='Old')
        res = self.admin_client.put(f'/api/content/categories/{cat.id}/update/', {'name': 'New'})
        self.assertEqual(res.status_code, 200)
        cat.refresh_from_db()
        self.assertEqual(cat.name, 'New')

    def test_category_delete_with_children(self):
        p = Category.objects.create(name='Parent')
        Category.objects.create(name='Child', parent=p)
        res = self.admin_client.delete(f'/api/content/categories/{p.id}/delete/')
        self.assertEqual(res.status_code, 400)

    def test_category_delete_no_children(self):
        cat = Category.objects.create(name='Solo')
        res = self.admin_client.delete(f'/api/content/categories/{cat.id}/delete/')
        self.assertEqual(res.status_code, 200)
        self.assertFalse(Category.objects.filter(id=cat.id).exists())

    def test_category_self_parent_rejected(self):
        cat = Category.objects.create(name='Test')
        res = self.admin_client.put(f'/api/content/categories/{cat.id}/update/', {'parent_id': cat.id})
        self.assertEqual(res.status_code, 400)


class TagAPITest(TestCase):
    def setUp(self):
        self.public_client = APIClient()
        self.admin = User.objects.create_superuser('admin', 'admin@test.com', 'admin123')
        self.admin_token = Token.objects.create(user=self.admin)
        self.admin_client = APIClient()
        self.admin_client.credentials(HTTP_AUTHORIZATION=f'Token {self.admin_token.key}')

    def test_tag_list_empty(self):
        res = self.public_client.get('/api/content/tags/')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['count'], 0)

    def test_tag_list(self):
        Tag.objects.create(name='热门')
        Tag.objects.create(name='新品')
        res = self.public_client.get('/api/content/tags/')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['count'], 2)

    def test_tag_create_unauthenticated(self):
        res = self.public_client.post('/api/content/tags/create/', {'name': 'New'})
        self.assertEqual(res.status_code, 401)

    def test_tag_create_as_admin(self):
        res = self.admin_client.post('/api/content/tags/create/', {'name': 'New'})
        self.assertEqual(res.status_code, 201)

    def test_tag_duplicate(self):
        Tag.objects.create(name='Existing')
        res = self.admin_client.post('/api/content/tags/create/', {'name': 'Existing'})
        self.assertEqual(res.status_code, 400)

    def test_tag_delete(self):
        tag = Tag.objects.create(name='ToDelete')
        res = self.admin_client.delete(f'/api/content/tags/{tag.id}/delete/')
        self.assertEqual(res.status_code, 200)


class SpecAPITest(TestCase):
    def setUp(self):
        self.public_client = APIClient()
        self.admin = User.objects.create_superuser('admin', 'admin@test.com', 'admin123')
        self.admin_token = Token.objects.create(user=self.admin)
        self.admin_client = APIClient()
        self.admin_client.credentials(HTTP_AUTHORIZATION=f'Token {self.admin_token.key}')
        self.product = Product.objects.create(
            title='测试商品', price=99.9, sku='TEST-001',
            status='published', content='test content',
        )

    def test_spec_type_list_empty(self):
        res = self.public_client.get(f'/api/products/{self.product.id}/spec-types/')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['results'], [])

    def test_spec_type_create_unauthenticated(self):
        res = self.public_client.post(f'/api/products/{self.product.id}/spec-types/create/', {'name': '颜色'})
        self.assertEqual(res.status_code, 401)

    def test_spec_type_create_as_admin(self):
        res = self.admin_client.post(
            f'/api/products/{self.product.id}/spec-types/create/',
            {'name': '颜色', 'values': ['红色', '绿色', '蓝色']},
            format='json'
        )
        self.assertEqual(res.status_code, 201)
        self.assertEqual(GoodsSpecType.objects.filter(product=self.product).count(), 1)
        st = GoodsSpecType.objects.first()
        self.assertEqual(st.values.count(), 3)

    def test_spec_type_delete(self):
        st = GoodsSpecType.objects.create(product=self.product, name='颜色')
        GoodsSpecValue.objects.create(spec_type=st, name='红色')
        res = self.admin_client.delete(f'/api/products/spec-types/{st.id}/delete/')
        self.assertEqual(res.status_code, 200)
        self.assertFalse(GoodsSpecType.objects.filter(id=st.id).exists())

    def test_spec_value_create(self):
        st = GoodsSpecType.objects.create(product=self.product, name='颜色')
        res = self.admin_client.post(f'/api/products/spec-values/{st.id}/create/', {'name': '红色'})
        self.assertEqual(res.status_code, 201)
        self.assertEqual(st.values.count(), 1)

    def test_spec_value_delete(self):
        st = GoodsSpecType.objects.create(product=self.product, name='颜色')
        sv = GoodsSpecValue.objects.create(spec_type=st, name='红色')
        res = self.admin_client.delete(f'/api/products/spec-values/{sv.id}/delete/')
        self.assertEqual(res.status_code, 200)

    def test_sku_list(self):
        res = self.public_client.get(f'/api/products/{self.product.id}/skus/')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['results'], [])

    def test_sku_create(self):
        res = self.admin_client.post(
            f'/api/products/{self.product.id}/skus/save/',
            {'price': '88.00', 'inventory': 100}
        )
        self.assertEqual(res.status_code, 201)
        self.assertEqual(GoodsSpecBase.objects.filter(product=self.product).count(), 1)

    def test_sku_create_without_price(self):
        res = self.admin_client.post(
            f'/api/products/{self.product.id}/skus/save/',
            {'inventory': 100}
        )
        self.assertEqual(res.status_code, 400)

    def test_sku_update(self):
        sku = GoodsSpecBase.objects.create(product=self.product, price=99, inventory=10)
        res = self.admin_client.post(
            f'/api/products/{self.product.id}/skus/save/',
            {'id': sku.id, 'price': '77.00', 'inventory': 50}
        )
        self.assertEqual(res.status_code, 200)
        sku.refresh_from_db()
        self.assertEqual(str(sku.price), '77.00')

    def test_sku_delete(self):
        sku = GoodsSpecBase.objects.create(product=self.product, price=99, inventory=10)
        res = self.admin_client.delete(f'/api/products/skus/{sku.id}/')
        self.assertEqual(res.status_code, 200)
        self.assertFalse(GoodsSpecBase.objects.filter(id=sku.id).exists())

    def test_sku_inventory_update(self):
        sku = GoodsSpecBase.objects.create(product=self.product, price=99, inventory=10)
        res = self.admin_client.post(f'/api/products/skus/{sku.id}/inventory/', {'delta': 5})
        self.assertEqual(res.status_code, 200)
        sku.refresh_from_db()
        self.assertEqual(sku.inventory, 15)

    def test_sku_inventory_update_negative_delta(self):
        sku = GoodsSpecBase.objects.create(product=self.product, price=99, inventory=10)
        res = self.admin_client.post(f'/api/products/skus/{sku.id}/inventory/', {'delta': -3})
        self.assertEqual(res.status_code, 200)
        sku.refresh_from_db()
        self.assertEqual(sku.inventory, 7)
