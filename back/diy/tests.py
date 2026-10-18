from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from content.models import Category
from coupon.models import Coupon
from listings.services import ensure_mall_listing
from products.models import Product, Sku
from roles.services import invalidate_permissions

from .models import DiyPage

User = get_user_model()


def _token_client(user):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f'Token {Token.objects.create(user=user).key}')
    return client


class DiyPageApiTests(TestCase):
    def setUp(self):
        invalidate_permissions()
        self.admin = User.objects.create_superuser('diy_admin', 'diy@example.com', 'pass12345')
        self.client = _token_client(self.admin)

    def _create_page(self, components=None, **overrides):
        payload = {
            'name': '国庆活动页',
            'page_code': 'national_day',
            'page_type': 'activity',
            'components': components if components is not None else [
                {'type': 'text', 'props': {'content': '欢迎光临'}},
            ],
        }
        payload.update(overrides)
        return self.client.post('/api/diy/admin/pages/create/', payload, format='json')

    def test_create_validates_component_type(self):
        response = self._create_page(components=[{'type': 'unknown', 'props': {}}])
        self.assertEqual(response.status_code, 400)

    def test_rich_text_is_sanitized(self):
        dirty = (
            '<p onclick="steal()">你好</p><script>alert(1)</script>'
            '<a href="javascript:alert(1)">链接</a>'
            '<img src="javascript:alert(1)" onerror="alert(1)">'
        )
        response = self._create_page(components=[{'type': 'rich_text', 'props': {'html': dirty}}])
        self.assertEqual(response.status_code, 201, response.data)
        page = DiyPage.objects.get(page_code='national_day')
        html = page.components[0]['props']['html']
        self.assertNotIn('<script', html)
        self.assertNotIn('onclick', html)
        self.assertNotIn('onerror', html)
        self.assertNotIn('javascript:', html)
        self.assertIn('你好', html)

    def test_publish_and_offline_flow(self):
        self.assertEqual(self._create_page().status_code, 201)
        page = DiyPage.objects.get(page_code='national_day')

        public = self.client.get('/api/diy/pages/national_day/')
        self.assertEqual(public.status_code, 404)

        publish = self.client.post(f'/api/diy/admin/pages/{page.id}/publish/')
        self.assertEqual(publish.status_code, 200, publish.data)
        page.refresh_from_db()
        self.assertEqual(page.status, 'published')
        self.assertEqual(page.published_components, page.components)

        public = self.client.get('/api/diy/pages/national_day/')
        self.assertEqual(public.status_code, 200)
        self.assertEqual(public.data['components'][0]['type'], 'text')

        draft_edit = self.client.put(
            f'/api/diy/admin/pages/{page.id}/update/',
            {'components': [{'type': 'text', 'props': {'content': '修改中的草稿'}}]},
            format='json',
        )
        self.assertEqual(draft_edit.status_code, 200)
        public = self.client.get('/api/diy/pages/national_day/')
        self.assertEqual(public.data['components'][0]['props']['content'], '欢迎光临')

        offline = self.client.post(f'/api/diy/admin/pages/{page.id}/offline/')
        self.assertEqual(offline.status_code, 200)
        self.assertEqual(self.client.get('/api/diy/pages/national_day/').status_code, 404)

    def test_publish_requires_components(self):
        self.assertEqual(self._create_page(components=[]).status_code, 201)
        page = DiyPage.objects.get(page_code='national_day')
        response = self.client.post(f'/api/diy/admin/pages/{page.id}/publish/')
        self.assertEqual(response.status_code, 400)

    def test_public_enrichment_for_product_category_coupon(self):
        category = Category.objects.create(name='当季新品')
        product = Product.objects.create(title='测试商品', content='', status='published')
        Sku.objects.create(product=product, price=Decimal('19.90'))
        listing = ensure_mall_listing(product)
        listing.status = 'on_sale'
        listing.save()
        now = timezone.now()
        coupon = Coupon.objects.create(
            name='满 100 减 20', code='DIY20', type='discount', value=Decimal('20'),
            min_order_amount=Decimal('100'), start_at=now - timedelta(days=1),
            end_at=now + timedelta(days=7),
        )
        components = [
            {'type': 'product_grid', 'props': {'product_ids': [product.id]}},
            {'type': 'category_nav', 'props': {'category_ids': [category.id]}},
            {'type': 'coupon', 'props': {'coupon_ids': [coupon.id]}},
        ]
        self.assertEqual(self._create_page(components=components).status_code, 201)
        page = DiyPage.objects.get(page_code='national_day')
        self.client.post(f'/api/diy/admin/pages/{page.id}/publish/')

        response = self.client.get('/api/diy/pages/national_day/')
        self.assertEqual(response.status_code, 200)
        blocks = response.data['components']
        self.assertEqual(blocks[0]['props']['products'][0]['title'], '测试商品')
        self.assertEqual(blocks[0]['props']['products'][0]['price_min'], '19.90')
        self.assertEqual(blocks[1]['props']['categories'][0]['name'], '当季新品')
        self.assertEqual(blocks[2]['props']['coupons'][0]['name'], '满 100 减 20')

    def test_admin_requires_permission(self):
        buyer = User.objects.create_user('diy_buyer', password='pass12345')
        client = _token_client(buyer)
        self.assertEqual(client.get('/api/diy/admin/pages/').status_code, 403)
