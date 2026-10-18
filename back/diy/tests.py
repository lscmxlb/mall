from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from content.models import Category, Tag
from coupon.models import Coupon
from listings.services import ensure_mall_listing
from products.models import GoodsSpecType, GoodsSpecValue, Product, Sku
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

    def test_menu_products_auto_fills_product_info(self):
        category = Category.objects.create(name='人气Top')
        product = Product.objects.create(
            title='生椰拿铁', summary='累计销量超21亿杯', content='', status='published',
        )
        tag = Tag.objects.create(name='全球销量第一')
        product.tags.add(tag)
        spec_type = GoodsSpecType.objects.create(product=product, name='杯型')
        spec_value = GoodsSpecValue.objects.create(spec_type=spec_type, name='大杯')
        sku = Sku.objects.create(
            product=product, price=Decimal('20.00'), original_price=Decimal('25.00'),
        )
        sku.specs.add(spec_value)
        listing = ensure_mall_listing(product)
        listing.status = 'on_sale'
        listing.save()

        off_sale = Product.objects.create(title='未上架商品', content='', status='published')
        Sku.objects.create(product=off_sale, price=Decimal('9.90'))
        off_sale_listing = ensure_mall_listing(off_sale)
        off_sale_listing.status = 'off_sale'
        off_sale_listing.save()

        components = [{
            'type': 'menu_products',
            'props': {
                'groups': [
                    {
                        'category_id': category.id,
                        'title': '人气Top',
                        'subtitle': '瑞幸必喝爆款',
                        'badge': '2周年上',
                        'icon': '🔥',
                        'product_ids': [product.id, off_sale.id],
                    },
                    {
                        'category_id': None,
                        'title': '其他',
                        'product_ids': [],
                    },
                ],
            },
        }]
        response = self._create_page(components=components)
        self.assertEqual(response.status_code, 201, response.data)
        page = DiyPage.objects.get(page_code='national_day')
        self.client.post(f'/api/diy/admin/pages/{page.id}/publish/')

        response = self.client.get('/api/diy/pages/national_day/')
        self.assertEqual(response.status_code, 200)
        props = response.data['components'][0]['props']
        self.assertEqual(props['height'], 520)
        self.assertTrue(props['show_description'])
        first, second = props['groups']
        self.assertEqual(first['title'], '人气Top')
        self.assertEqual(first['badge'], '2周年上')
        self.assertEqual(second['products'], [])
        self.assertEqual(len(first['products']), 1)
        card = first['products'][0]
        self.assertEqual(card['id'], product.id)
        self.assertEqual(card['title'], '生椰拿铁')
        self.assertEqual(card['summary'], '累计销量超21亿杯')
        self.assertEqual(card['tags'], ['全球销量第一'])
        self.assertEqual(card['spec_display'], '大杯')
        self.assertEqual(card['price_min'], '20.00')
        self.assertEqual(card['original_price'], '25.00')

    def test_menu_products_requires_groups_and_titles(self):
        response = self._create_page(
            components=[{'type': 'menu_products', 'props': {'groups': []}}]
        )
        self.assertEqual(response.status_code, 400)
        response = self._create_page(
            components=[{
                'type': 'menu_products',
                'props': {'groups': [{'title': '', 'product_ids': []}]},
            }]
        )
        self.assertEqual(response.status_code, 400)

    def test_admin_requires_permission(self):
        buyer = User.objects.create_user('diy_buyer', password='pass12345')
        client = _token_client(buyer)
        self.assertEqual(client.get('/api/diy/admin/pages/').status_code, 403)
