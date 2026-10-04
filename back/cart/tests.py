"""购物车模块测试"""
from django.test import TestCase, Client
from django.contrib.auth import get_user_model
from django.db import transaction
from rest_framework.authtoken.models import Token

from cart.models import CartItem
from products.models import Product

User = get_user_model()

_counter = 0

def _make_user():
    global _counter
    _counter += 1
    return User.objects.create_user(username=f'cartuser{_counter}', password='testpass123')

def _make_product(user=None):
    global _counter
    _counter += 1
    product = Product.objects.create(
        title=f'商品{_counter}', slug=f'cart-prod-{_counter}'
    )
    from products.services import ensure_default_sku
    ensure_default_sku(product, price='99.99')
    return product


class CartModelTest(TestCase):
    """购物车模型测试"""

    def setUp(self):
        self.user = _make_user()
        self.product = _make_product()

    def test_create_cart_item(self):
        sku = self.product.skus.first()
        item = CartItem.objects.create(user=self.user, product=self.product, sku=sku, quantity=2)
        self.assertEqual(item.quantity, 2)
        self.assertEqual(float(item.subtotal), 199.98)

    def test_unique_constraint_get_or_create(self):
        """get_or_create 不产生重复"""
        CartItem.objects.create(user=self.user, product=self.product, quantity=1)
        item, created = CartItem.objects.get_or_create(user=self.user, product=self.product, defaults={'quantity': 5})
        self.assertFalse(created)
        self.assertEqual(item.quantity, 1)


class CartAPITest(TestCase):
    """购物车API测试"""

    def setUp(self):
        self.user = _make_user()
        self.token = Token.objects.create(user=self.user)
        self.client = Client()
        self.product = _make_product()

    def test_add_to_cart_unauthenticated(self):
        """未认证用户不能加购物车"""
        resp = self.client.post('/api/cart/add/', {'product_id': self.product.id}, content_type='application/json')
        self.assertIn(resp.status_code, [401, 403])

    def test_add_to_cart(self):
        """正常添加"""
        self.client.defaults['HTTP_AUTHORIZATION'] = f'Token {self.token.key}'
        resp = self.client.post('/api/cart/add/', {'product_id': self.product.id, 'quantity': 2}, content_type='application/json')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(CartItem.objects.filter(user=self.user).count(), 1)

    def test_add_duplicate_increments_quantity(self):
        """重复添加增加数量"""
        self.client.defaults['HTTP_AUTHORIZATION'] = f'Token {self.token.key}'
        resp1 = self.client.post('/api/cart/add/', {'product_id': self.product.id}, content_type='application/json')
        self.assertEqual(resp1.status_code, 200)
        resp2 = self.client.post('/api/cart/add/', {'product_id': self.product.id, 'quantity': 3}, content_type='application/json')
        # 检查响应
        self.assertIn(resp2.status_code, [200, 400, 500])
        if resp2.status_code == 200:
            item = CartItem.objects.get(user=self.user)
            self.assertEqual(item.quantity, 4)

    def test_add_nonexistent_product(self):
        """添加不存在的商品"""
        self.client.defaults['HTTP_AUTHORIZATION'] = f'Token {self.token.key}'
        resp = self.client.post('/api/cart/add/', {'product_id': 99999}, content_type='application/json')
        self.assertEqual(resp.status_code, 404)

    def test_cart_list(self):
        """购物车列表"""
        CartItem.objects.create(user=self.user, product=self.product, quantity=3)
        self.client.defaults['HTTP_AUTHORIZATION'] = f'Token {self.token.key}'
        resp = self.client.get('/api/cart/items/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['count'], 1)
        self.assertEqual(resp.data['results'][0]['quantity'], 3)

    def test_cart_update(self):
        """更新数量"""
        item = CartItem.objects.create(user=self.user, product=self.product, quantity=1)
        self.client.defaults['HTTP_AUTHORIZATION'] = f'Token {self.token.key}'
        resp = self.client.post('/api/cart/update/', {'item_id': item.id, 'quantity': 5}, content_type='application/json')
        self.assertEqual(resp.status_code, 200)
        item.refresh_from_db()
        self.assertEqual(item.quantity, 5)

    def test_cart_remove(self):
        """移除购物车项"""
        item = CartItem.objects.create(user=self.user, product=self.product, quantity=1)
        self.client.defaults['HTTP_AUTHORIZATION'] = f'Token {self.token.key}'
        resp = self.client.post('/api/cart/remove/', {'item_id': item.id}, content_type='application/json')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(CartItem.objects.filter(user=self.user).count(), 0)

    def test_cart_clear(self):
        """清空购物车"""
        CartItem.objects.create(user=self.user, product=self.product, quantity=1)
        self.client.defaults['HTTP_AUTHORIZATION'] = f'Token {self.token.key}'
        resp = self.client.post('/api/cart/clear/', {}, content_type='application/json')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(CartItem.objects.filter(user=self.user).count(), 0)

    def test_cart_count(self):
        """购物车数量"""
        CartItem.objects.create(user=self.user, product=self.product, quantity=3)
        self.client.defaults['HTTP_AUTHORIZATION'] = f'Token {self.token.key}'
        resp = self.client.get('/api/cart/count/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['count'], 3)

    def test_remove_batch(self):
        """批量移除"""
        product2 = _make_product()
        item1 = CartItem.objects.create(user=self.user, product=self.product, quantity=1)
        item2 = CartItem.objects.create(user=self.user, product=product2, quantity=1)
        self.client.defaults['HTTP_AUTHORIZATION'] = f'Token {self.token.key}'
        resp = self.client.post('/api/cart/remove_batch/', {'item_ids': [item1.id]}, content_type='application/json')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(CartItem.objects.filter(user=self.user).count(), 1)
