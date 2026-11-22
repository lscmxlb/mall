"""商品评价（M5-2）：创建校验、待审核、审核展示、商品聚合与我的评价。"""
from django.contrib.auth import get_user_model
from django.test import TestCase, Client
from rest_framework.authtoken.models import Token

from content.models import MediaFile
from merchants.models import Merchant
from orders.models import Channel, Order, OrderItem
from products.models import Product, Sku

from .models import Review

User = get_user_model()


class ReviewAPITest(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(username='buyer', password='pass123')
        self.other = User.objects.create_user(username='other', password='pass123')
        self.admin = User.objects.create_superuser(
            username='review_admin', password='admin123', email='admin@test.com',
        )
        self.user_token = Token.objects.create(user=self.user)
        self.other_token = Token.objects.create(user=self.other)
        self.admin_token = Token.objects.create(user=self.admin)

        self.merchant = Merchant.objects.create(
            code='MT-REVIEW', name='评价测试商户', status='approved',
        )
        self.channel = Channel.objects.get_or_create(code='mall', defaults={'name': '商城'})[0]
        self.product = Product.objects.create(title='评价测试商品', slug='review-product')
        self.product2 = Product.objects.create(title='评价测试商品2', slug='review-product-2')
        self.order = self._order('ORD-REVIEW-001', status='delivered', merchant=self.merchant)
        sku = Sku.objects.create(product=self.product, code='REVIEW-SKU-1', price=100, is_active=True)
        OrderItem.objects.create(
            order=self.order, product=self.product, sku=sku, quantity=1,
            unit_price=100, total_price=100, sku_code=sku.code, product_name=self.product.title,
        )
        self.self_order = self._order('ORD-REVIEW-002', status='delivered', merchant=None)

    def _order(self, number, status='delivered', merchant=None, user=None):
        return Order.objects.create(
            user=user or self.user,
            merchant=merchant,
            channel=self.channel,
            order_number=number,
            status=status,
            total_amount=100,
            final_amount=100,
            payment_method='alipay',
        )

    def _auth(self, token):
        self.client.defaults['HTTP_AUTHORIZATION'] = f'Token {token.key}'

    def _review(self, **kwargs):
        data = {
            'order': self.order,
            'merchant': self.merchant,
            'product': self.product,
            'user': self.user,
            'rating': 5,
            'content': '很好',
            'status': 'published',
        }
        data.update(kwargs)
        return Review.objects.create(**data)

    def test_create_requires_delivered_order(self):
        confirmed = self._order('ORD-REVIEW-CONFIRMED', status='confirmed')
        self._auth(self.user_token)
        resp = self.client.post('/api/reviews/create/', {
            'order': confirmed.id, 'rating': 5, 'content': 'ok',
        }, content_type='application/json')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('order', resp.json())

    def test_create_other_user_order_rejected(self):
        self._auth(self.other_token)
        resp = self.client.post('/api/reviews/create/', {
            'order': self.order.id, 'rating': 5, 'content': 'ok',
        }, content_type='application/json')
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(Review.objects.count(), 0)

    def test_create_pending_duplicate_and_rating(self):
        self._auth(self.user_token)
        payload = {'order': self.order.id, 'rating': 5, 'content': '很快', 'product': self.product.id}
        resp = self.client.post('/api/reviews/create/', payload, content_type='application/json')
        self.assertEqual(resp.status_code, 201, resp.content)
        body = resp.json()
        self.assertEqual(body['status'], 'pending_review')
        self.assertEqual(body['product'], self.product.id)

        # 待审核处于公开列表不可见
        public = self.client.get('/api/reviews/')
        self.assertEqual(public.status_code, 200)
        self.assertEqual(public.json()['count'], 0)

        # 重复评价同一订单
        resp = self.client.post('/api/reviews/create/', payload, content_type='application/json')
        self.assertEqual(resp.status_code, 400)

        # 评分越界
        other_order = self._order('ORD-REVIEW-003')
        resp = self.client.post('/api/reviews/create/', {
            'order': other_order.id, 'rating': 6, 'content': 'x',
        }, content_type='application/json')
        self.assertEqual(resp.status_code, 400)

    def test_create_without_merchant_and_images(self):
        image = MediaFile.objects.create(
            title='凭证', external_url='https://img.example.com/a.jpg', file_type='image',
        )
        self._auth(self.user_token)
        resp = self.client.post('/api/reviews/create/', {
            'order': self.self_order.id, 'rating': 4, 'content': '自营商品',
            'images': [image.id],
        }, content_type='application/json')
        self.assertEqual(resp.status_code, 201, resp.content)
        body = resp.json()
        self.assertEqual(body['merchant_name'], '自营')
        self.assertEqual(body['image_urls'], ['https://img.example.com/a.jpg'])

    def test_moderate_publish_and_permissions(self):
        review = self._review(status='pending_review')
        # 非管理员不可审核
        self._auth(self.user_token)
        resp = self.client.post(f'/api/reviews/{review.id}/moderate/', {'status': 'published'},
                                content_type='application/json')
        self.assertEqual(resp.status_code, 403)

        self._auth(self.admin_token)
        # 管理员列表可见待审核
        listing = self.client.get('/api/reviews/?status=pending_review')
        self.assertEqual(listing.json()['count'], 1)

        resp = self.client.post(f'/api/reviews/{review.id}/moderate/', {'status': 'published'},
                                content_type='application/json')
        self.assertEqual(resp.status_code, 200)
        review.refresh_from_db()
        self.assertEqual(review.status, 'published')

        # 公开列表（无 Token）可见已发布评价
        self.client.defaults.pop('HTTP_AUTHORIZATION', None)
        public = self.client.get('/api/reviews/')
        self.assertEqual(public.json()['count'], 1)

        # 非公开评价对他人不可见
        hidden = self._review(status='hidden', order=self.self_order, product=self.product2)
        resp = self.client.get(f'/api/reviews/{hidden.id}/')
        self.assertIn(resp.status_code, (401, 404))

    def test_product_summary_and_filter(self):
        self._review(rating=5)
        self._review(rating=3, content='一般')
        self._review(rating=1, content='待审', status='pending_review')

        resp = self.client.get(f'/api/reviews/?product={self.product.id}')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()['count'], 2)

        resp = self.client.get(f'/api/reviews/product/{self.product.id}/summary/')
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body['total_reviews'], 2)
        self.assertEqual(body['avg_rating'], 4.0)
        self.assertEqual(body['rating_distribution'], {'5': 1, '3': 1})
        self.assertEqual(len(body['recent']), 2)

    def test_my_reviews_includes_pending(self):
        self._review(status='pending_review')
        self._review(status='published', order=self.self_order, product=self.product2)
        self._auth(self.user_token)
        resp = self.client.get('/api/reviews/mine/')
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body['count'], 2)
        statuses = {item['status'] for item in body['results']}
        self.assertEqual(statuses, {'pending_review', 'published'})

        # 他人无法看到我的待审评价
        self._auth(self.other_token)
        resp = self.client.get('/api/reviews/mine/')
        self.assertEqual(resp.json()['count'], 0)

    def test_update_resets_to_pending(self):
        review = self._review(status='published')
        self._auth(self.user_token)
        resp = self.client.patch(
            f'/api/reviews/{review.id}/update/',
            {'rating': 3, 'content': '改一下'},
            content_type='application/json',
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        review.refresh_from_db()
        self.assertEqual(review.status, 'pending_review')
        self.assertEqual(review.rating, 3)

    def test_order_detail_exposes_review_and_aftersale(self):
        from orders.models import OrderAftersale

        review = self._review(status='pending_review')
        aftersale = OrderAftersale.objects.create(
            order=self.order, user=self.user, type='only_refund',
            amount=10, reason='少件', status='pending',
        )
        self._auth(self.user_token)
        resp = self.client.get(f'/api/orders/{self.order.id}/')
        self.assertEqual(resp.status_code, 200, resp.content)
        body = resp.json()
        self.assertEqual(body['review']['id'], review.id)
        self.assertEqual(body['review']['status'], 'pending_review')
        self.assertEqual(body['aftersale']['id'], aftersale.id)
        self.assertEqual(body['aftersale']['status'], 'pending')
