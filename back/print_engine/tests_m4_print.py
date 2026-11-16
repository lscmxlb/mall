"""M4-5 打印引擎：模板/上下文/PDF/HTML/Excel/条码/归档/API。"""
import hashlib
import tempfile
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from partners.models import BusinessPartner
from products.models import Product, Sku
from purchase import services as purchase_services
from warehouse.models import Warehouse

from . import renderer, services
from .models import PrintArchive, PrintFormat
from .sources import build_context

User = get_user_model()


class PrintBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_superuser('prt_admin', 'prt@test.com', 'pwd12345')
        cls.admin_token = Token.objects.create(user=cls.admin)
        cls.plain = User.objects.create_user('prt_user', 'prt2@test.com', 'pwd12345')
        cls.plain_token = Token.objects.create(user=cls.plain)
        cls.partner = BusinessPartner.objects.create(code='P-PRT', name='打印测试供应商')
        cls.warehouse = Warehouse.objects.create(
            name='打印测试仓', code='WH-PRT', contact='李四', phone='13800000001',
            province='广东', city='深圳', district='南山', address='打印地址',
        )
        cls.product = Product.objects.create(title='打印测试商品')
        cls.sku = Sku.objects.create(product=cls.product, code='SKU-PRT', price=Decimal('10'))
        cls.order = purchase_services.create_order(
            partner=cls.partner,
            warehouse=cls.warehouse,
            operator=cls.admin,
            items=[{'sku': cls.sku, 'quantity': 3, 'unit_price': Decimal('12.50')}],
        )

    def api(self, token=None):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f'Token {(token or self.admin_token).key}')
        return client

    def default_format(self, doc_type='purchase_order'):
        return PrintFormat.objects.filter(doc_type=doc_type, is_active=True).first()


class PrintSeedTests(PrintBase):
    def test_seven_preset_formats_with_items(self):
        codes = set(PrintFormat.objects.values_list('code', flat=True))
        self.assertTrue({
            'sales_invoice', 'purchase_order', 'delivery_note', 'stock_count',
            'payment_voucher', 'dunning_letter', 'pos_receipt',
        }.issubset(codes))
        for fmt in PrintFormat.objects.all():
            self.assertTrue(fmt.items.exists(), fmt.code)

    def test_context_from_purchase_order(self):
        ctx = build_context('purchase_order', self.order)
        self.assertEqual(ctx['doc_no'], self.order.code)
        self.assertEqual(ctx['partner'], '打印测试供应商')
        self.assertEqual(ctx['warehouse'], '打印测试仓')
        self.assertEqual(len(ctx['lines']), 1)
        self.assertEqual(ctx['lines'][0]['quantity'], '3')
        self.assertEqual(ctx['lines'][0]['amount'], '37.50')


class PrintRenderTests(PrintBase):
    def test_render_pdf(self):
        fmt = self.default_format()
        ctx = build_context('purchase_order', self.order)
        pdf = renderer.render_pdf(fmt, ctx)
        self.assertTrue(pdf.startswith(b'%PDF'))
        self.assertGreater(len(pdf), 1500)
        self.assertIn(b'%%EOF', pdf[-200:])

    def test_render_pdf_other_paper_sizes(self):
        fmt = self.default_format()
        ctx = build_context('purchase_order', self.order)
        for paper in ('A5', 'R80'):
            fmt.paper_size = paper
            pdf = renderer.render_pdf(fmt, ctx)
            self.assertTrue(pdf.startswith(b'%PDF'), paper)

    def test_render_html(self):
        fmt = self.default_format()
        ctx = build_context('purchase_order', self.order)
        page = renderer.render_html(fmt, ctx)
        self.assertIn(self.order.code, page)
        self.assertIn('打印测试供应商', page)
        self.assertIn('SKU-PRT', page)

    def test_render_excel(self):
        fmt = self.default_format()
        ctx = build_context('purchase_order', self.order)
        content = renderer.render_excel(fmt, ctx)
        self.assertTrue(content.startswith(b'PK'))

    def test_barcode_and_qrcode_png(self):
        self.assertTrue(renderer.barcode_png('PO-001').startswith(b'\x89PNG'))
        self.assertTrue(renderer.qrcode_png('PO-001').startswith(b'\x89PNG'))

    def test_format_without_lines_renders(self):
        fmt = self.default_format('payment_voucher')
        ctx = {
            'doc_no': 'PAY-1', 'doc_date': '2026-11-17', 'partner': '测试',
            'direction': '收款', 'amount': '100.00', 'method': '银行', 'reference': '',
        }
        self.assertTrue(renderer.render_pdf(fmt, ctx).startswith(b'%PDF'))


class PrintArchiveTests(PrintBase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._override = override_settings(MEDIA_ROOT=self._tmp.name)
        self._override.enable()

    def tearDown(self):
        self._override.disable()
        self._tmp.cleanup()

    def test_archive_pdf_with_checksum(self):
        fmt = self.default_format()
        ctx = build_context('purchase_order', self.order)
        archive = services.archive_document(fmt, 'purchase_order', self.order.pk, ctx, self.admin)
        self.assertTrue(archive.archive_no.startswith('PA'))
        self.assertTrue(archive.file.name.endswith('.pdf'))
        with archive.file.open('rb') as handle:
            raw = handle.read()
        self.assertEqual(archive.file_size, len(raw))
        self.assertEqual(archive.checksum, hashlib.sha256(raw).hexdigest())
        self.assertEqual(archive.doc_no, self.order.code)

    def test_archive_api_and_download(self):
        client = self.api()
        fmt = self.default_format()
        response = client.post('/api/print/archives/create/', {
            'doc_type': 'purchase_order', 'object_id': self.order.pk, 'format_id': fmt.pk,
        }, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        archive_id = response.data['id']
        self.assertTrue(PrintArchive.objects.filter(pk=archive_id).exists())
        listed = client.get('/api/print/archives/', {'doc_type': 'purchase_order'})
        self.assertEqual(listed.data['count'], 1)
        downloaded = client.get(f'/api/print/archives/{archive_id}/download/')
        self.assertEqual(downloaded.status_code, 200)
        self.assertTrue(b''.join(downloaded.streaming_content).startswith(b'%PDF'))


class PrintApiTests(PrintBase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._override = override_settings(MEDIA_ROOT=self._tmp.name)
        self._override.enable()

    def tearDown(self):
        self._override.disable()
        self._tmp.cleanup()

    def test_render_pdf_api(self):
        client = self.api()
        response = client.post('/api/print/render/pdf/', {
            'doc_type': 'purchase_order', 'object_id': self.order.pk,
        }, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        self.assertTrue(response.content.startswith(b'%PDF'))

    def test_render_html_and_excel_api(self):
        client = self.api()
        html_resp = client.post('/api/print/render/html/', {
            'doc_type': 'purchase_order', 'object_id': self.order.pk,
        }, format='json')
        self.assertEqual(html_resp.status_code, 200)
        self.assertIn(self.order.code, html_resp.data['html'])
        excel_resp = client.post('/api/print/render/excel/', {
            'doc_type': 'purchase_order', 'object_id': self.order.pk,
        }, format='json')
        self.assertEqual(excel_resp.status_code, 200)
        self.assertTrue(excel_resp.content.startswith(b'PK'))

    def test_render_permissions(self):
        anonymous = APIClient().post('/api/print/render/pdf/', {
            'doc_type': 'purchase_order', 'object_id': self.order.pk,
        }, format='json')
        self.assertEqual(anonymous.status_code, 401)
        forbidden = self.api(self.plain_token).post('/api/print/render/pdf/', {
            'doc_type': 'purchase_order', 'object_id': self.order.pk,
        }, format='json')
        self.assertEqual(forbidden.status_code, 403)

    def test_render_validation(self):
        client = self.api()
        missing = client.post('/api/print/render/pdf/', {'doc_type': 'purchase_order'}, format='json')
        self.assertEqual(missing.status_code, 400)
        unknown_doc = client.post('/api/print/render/pdf/', {
            'doc_type': 'unknown', 'object_id': 1,
        }, format='json')
        self.assertEqual(unknown_doc.status_code, 404)
        unknown_object = client.post('/api/print/render/pdf/', {
            'doc_type': 'purchase_order', 'object_id': 999999,
        }, format='json')
        self.assertEqual(unknown_object.status_code, 404)

    def test_format_crud(self):
        client = self.api()
        payload = {
            'code': 'custom-a5', 'name': '自定义 A5', 'doc_type': 'generic',
            'title': '自定义单据', 'paper_size': 'A5', 'is_default': False,
            'items': [
                {'section': 'header', 'seq': 1, 'label': '单号', 'field': 'doc_no'},
                {'section': 'line', 'seq': 1, 'label': '名称', 'field': 'item'},
            ],
        }
        created = client.post('/api/print/formats/create/', payload, format='json')
        self.assertEqual(created.status_code, 201, created.data)
        fmt_id = created.data['id']
        self.assertEqual(len(created.data['items']), 2)
        duplicate = client.post('/api/print/formats/create/', payload, format='json')
        self.assertEqual(duplicate.status_code, 400)

        listed = client.get('/api/print/formats/', {'doc_type': 'generic'})
        self.assertGreaterEqual(listed.data['count'], 1)

        payload['name'] = '自定义 A5 改'
        payload['items'] = [{'section': 'header', 'seq': 1, 'label': '单号', 'field': 'doc_no'}]
        updated = client.put(f'/api/print/formats/{fmt_id}/update/', payload, format='json')
        self.assertEqual(updated.status_code, 200, updated.data)
        self.assertEqual(updated.data['name'], '自定义 A5 改')
        self.assertEqual(len(updated.data['items']), 1)

        deleted = client.delete(f'/api/print/formats/{fmt_id}/delete/')
        self.assertEqual(deleted.status_code, 204)
        self.assertFalse(PrintFormat.objects.filter(pk=fmt_id).exists())
