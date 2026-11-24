"""商品详情增强（参数/服务保障/富文本清洗）测试。"""
from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from products.content_safety import contains_base64_image, sanitize_product_html
from products.models import Product
from products.serializers import ProductCreateSerializer
from content.models import MediaFile

User = get_user_model()


def _product_payload(**overrides):
    payload = {
        'title': '测试桶装水',
        'summary': '测试摘要',
        'content': '<p>商品详情</p>',
        'status': 'published',
        'price': '9.90',
        'params': [{'name': '保质期', 'value': '12 个月'}],
        'service_tags': ['正品保证', '快速配送'],
    }
    payload.update(overrides)
    return payload


class ProductDetailContentAPITest(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser('admin', 'admin@test.com', 'admin123')
        self.token = Token.objects.create(user=self.admin)
        self.client = APIClient()
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {self.token.key}')

    def test_create_and_read_params_and_service_tags(self):
        res = self.client.post('/api/products/create/', _product_payload(), format='json')
        self.assertEqual(res.status_code, 201, res.data)
        product_id = res.data['id']
        self.assertEqual(res.data['params'], [{'name': '保质期', 'value': '12 个月'}])
        self.assertEqual(res.data['service_tags'], ['正品保证', '快速配送'])

        detail = self.client.get(f'/api/products/{product_id}/')
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.data['params'], [{'name': '保质期', 'value': '12 个月'}])
        self.assertEqual(detail.data['service_tags'], ['正品保证', '快速配送'])

    def test_update_params_and_service_tags(self):
        product = Product.objects.create(title='旧商品', content='<p>旧</p>', status='published')
        res = self.client.put(
            f'/api/products/{product.id}/update/',
            {'params': [{'name': '产地', 'value': '广东'}], 'service_tags': ['售后无忧']},
            format='json',
        )
        self.assertEqual(res.status_code, 200, res.data)
        product.refresh_from_db()
        self.assertEqual(product.params, [{'name': '产地', 'value': '广东'}])
        self.assertEqual(product.service_tags, ['售后无忧'])

    def test_update_featured_image_accepts_id_and_null(self):
        image = MediaFile.objects.create(title='主图', file_type='image')
        product = Product.objects.create(title='带图商品', status='published', featured_image=image)

        res = self.client.put(
            f'/api/products/{product.id}/update/',
            {'featured_image': image.id},
            format='json',
        )
        self.assertEqual(res.status_code, 200, res.data)
        product.refresh_from_db()
        self.assertEqual(product.featured_image_id, image.id)

        res = self.client.put(
            f'/api/products/{product.id}/update/',
            {'featured_image': None},
            format='json',
        )
        self.assertEqual(res.status_code, 200, res.data)
        product.refresh_from_db()
        self.assertIsNone(product.featured_image_id)

    def test_params_validation(self):
        res = self.client.post(
            '/api/products/create/',
            _product_payload(params=[{'name': '', 'value': 'x'}]),
            format='json',
        )
        self.assertEqual(res.status_code, 400)
        self.assertIn('params', res.data)

        res = self.client.post(
            '/api/products/create/',
            _product_payload(params=[{'name': f'参数{i}', 'value': 'x'} for i in range(31)]),
            format='json',
        )
        self.assertEqual(res.status_code, 400)

        res = self.client.post(
            '/api/products/create/',
            _product_payload(params=[{'name': '参数', 'value': 'x' * 501}]),
            format='json',
        )
        self.assertEqual(res.status_code, 400)

    def test_service_tags_validation_and_dedupe(self):
        res = self.client.post(
            '/api/products/create/',
            _product_payload(service_tags=[f'保障{i}' for i in range(9)]),
            format='json',
        )
        self.assertEqual(res.status_code, 400)

        res = self.client.post(
            '/api/products/create/',
            _product_payload(service_tags=['正品保证', '正品保证', ' 快速配送 ']),
            format='json',
        )
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data['service_tags'], ['正品保证', '快速配送'])

        res = self.client.post(
            '/api/products/create/',
            _product_payload(service_tags=['超' * 21]),
            format='json',
        )
        self.assertEqual(res.status_code, 400)

    def test_content_sanitized_on_write(self):
        dirty = '<p onclick="x()">正文</p><script>alert(1)</script><iframe src="x"></iframe>'
        serializer = ProductCreateSerializer(data=_product_payload(content=dirty))
        self.assertTrue(serializer.is_valid(), serializer.errors)
        product = serializer.save()
        self.assertNotIn('<script', product.content)
        self.assertNotIn('alert(1)', product.content)
        self.assertNotIn('<iframe', product.content)
        self.assertNotIn('onclick', product.content)
        self.assertIn('正文', product.content)

    def test_script_payload_blocked_by_middleware(self):
        res = self.client.post(
            '/api/products/create/',
            _product_payload(content='<script>alert(1)</script>'),
            format='json',
        )
        self.assertEqual(res.status_code, 403)

    def test_content_sanitized_on_read_for_legacy_rows(self):
        product = Product.objects.create(
            title='旧脏数据',
            content='<p>正文</p><script>alert(1)</script><img src="/media/x.png" onerror="x()">',
            status='published',
        )
        res = self.client.get(f'/api/products/{product.id}/')
        self.assertEqual(res.status_code, 200)
        content = res.data['content']
        self.assertNotIn('<script', content)
        self.assertNotIn('alert(1)', content)
        self.assertNotIn('onerror', content)
        self.assertIn('正文', content)

    def test_media_url_absolutized_on_read(self):
        product = Product.objects.create(
            title='图片商品',
            content='<p><img src="/media/products/a.png" /></p>',
            status='published',
        )
        res = self.client.get(f'/api/products/{product.id}/')
        self.assertEqual(res.status_code, 200)
        self.assertIn('http://testserver/media/products/a.png', res.data['content'])

    def test_image_style_normalized(self):
        product = Product.objects.create(
            title='图片商品',
            content='<p><img src="https://cdn.example.com/a.png" width="800" height="600" style="width:800px;text-align:center"></p>',
            status='published',
        )
        res = self.client.get(f'/api/products/{product.id}/')
        content = res.data['content']
        self.assertNotIn('width="800"', content)
        self.assertNotIn('height="600"', content)
        self.assertNotIn('width:800px', content)
        self.assertIn('max-width:100%', content)
        self.assertIn('text-align:center', content)

    def test_base64_image_rejected(self):
        res = self.client.post(
            '/api/products/create/',
            _product_payload(content='<p><img src="data:image/png;base64,AAAA"></p>'),
            format='json',
        )
        self.assertEqual(res.status_code, 400)
        self.assertIn('content', res.data)

    def test_content_length_limit(self):
        res = self.client.post(
            '/api/products/create/',
            _product_payload(content='<p>' + ('字' * 200_001) + '</p>'),
            format='json',
        )
        self.assertEqual(res.status_code, 400)

    def test_detail_returns_extended_fields(self):
        product = Product.objects.create(
            title='扩展字段商品',
            content='<p>详情</p>',
            status='published',
            video_url='https://cdn.example.com/a.mp4',
            origin='广东',
            manufacturer='示例水厂',
            approval_number='粤卫水字(2026)第1号',
            batch_number='B20261124',
            params=[{'name': '包装', 'value': '循环桶'}],
            service_tags=['正品保证'],
        )
        res = self.client.get(f'/api/products/{product.id}/')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['video_url'], 'https://cdn.example.com/a.mp4')
        self.assertEqual(res.data['origin'], '广东')
        self.assertEqual(res.data['manufacturer'], '示例水厂')
        self.assertEqual(res.data['approval_number'], '粤卫水字(2026)第1号')
        self.assertEqual(res.data['batch_number'], 'B20261124')
        self.assertEqual(res.data['params'], [{'name': '包装', 'value': '循环桶'}])

    def test_list_excludes_content_and_params(self):
        Product.objects.create(title='列表商品', content='<p>详情</p>', status='published')
        res = self.client.get('/api/products/')
        self.assertEqual(res.status_code, 200)
        results = res.data['results']
        self.assertTrue(results)
        self.assertNotIn('content', results[0])
        self.assertNotIn('params', results[0])
        self.assertIn('service_tags', results[0])


class ContentSafetyUnitTest(TestCase):
    def test_script_and_style_contents_removed(self):
        html = '<p>正文</p><script>alert(1)</script><style>.x{color:red}</style>'
        cleaned = sanitize_product_html(html)
        self.assertNotIn('alert', cleaned)
        self.assertNotIn('color:red', cleaned)
        self.assertIn('正文', cleaned)

    def test_unknown_tags_stripped(self):
        cleaned = sanitize_product_html('<table><tr><td>参数</td></tr></table><video src="x"></video>')
        self.assertNotIn('<table', cleaned)
        self.assertNotIn('<video', cleaned)
        self.assertIn('参数', cleaned)

    def test_anchor_rel_added(self):
        cleaned = sanitize_product_html('<a href="https://x.test" target="_blank">链接</a>')
        self.assertIn('rel="noopener noreferrer"', cleaned)

    def test_base64_detection(self):
        self.assertTrue(contains_base64_image('<img src="data:image/png;base64,AA">'))
        self.assertFalse(contains_base64_image('<img src="/media/a.png">'))

    def test_empty_input(self):
        self.assertEqual(sanitize_product_html(''), '')