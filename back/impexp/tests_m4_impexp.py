"""M4-14 数据导入导出：映射、往来/商品/期初库存、导出、OFX、API。"""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from finance.bank_services import BankError, parse_statement_ofx
from partners.models import BusinessPartner
from products.models import Product, Sku
from warehouse.models import StockMovement, Warehouse, WarehouseGoods

from . import services
from .models import ImportFormat, ImportRun

User = get_user_model()

PARTNER_CSV = (
    '编码,名称,类型,税号,联系人,电话,地址,账期\n'
    'IMP-P1,导入供应商甲,供应商,TAX001,张三,13800000001,深圳,15\n'
    'IMP-P2,导入客户乙,客户,TAX002,李四,13800000002,广州,45\n'
)


class ImpexpBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_superuser('imp_admin', 'im@test.com', 'pwd12345')
        cls.admin_token = Token.objects.create(user=cls.admin)
        cls.plain = User.objects.create_user('imp_user', 'im2@test.com', 'pwd12345')
        cls.plain_token = Token.objects.create(user=cls.plain)
        cls.partner_fmt = ImportFormat.objects.create(
            code='T_PARTNER', name='往来单位测试', target='partner',
            mapping={
                'code': '编码', 'name': '名称', 'type': '类型', 'tax_no': '税号',
                'contact_person': '联系人', 'phone': '电话', 'address': '地址',
                'credit_days': '账期',
            },
            defaults={'type': 'supplier'},
        )

    def api(self, token=None):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f'Token {(token or self.admin_token).key}')
        return client


class ParseAndMappingTests(ImpexpBase):
    def test_parse_header_mapping(self):
        rows = services.parse_table(self.partner_fmt, text=PARTNER_CSV)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]['名称'], '导入供应商甲')
        mapped = services.map_row(self.partner_fmt, rows[0])
        self.assertEqual(mapped['name'], '导入供应商甲')
        self.assertEqual(mapped['credit_days'], '15')

    def test_parse_without_header(self):
        fmt = ImportFormat.objects.create(
            code='T_INDEX', name='序号映射', target='partner', has_header=False,
            mapping={'name': '1', 'phone': '2'},
        )
        rows = services.parse_table(fmt, text='无表头甲,13900000001\n无表头乙,13900000002')
        self.assertEqual(len(rows), 2)
        mapped = services.map_row(fmt, rows[1])
        self.assertEqual(mapped['name'], '无表头乙')
        self.assertEqual(mapped['phone'], '13900000002')

    def test_defaults_fill_missing(self):
        fmt = ImportFormat.objects.create(
            code='T_DEFAULT', name='默认值', target='partner',
            mapping={'name': '名称'}, defaults={'type': 'customer', 'credit_days': '7'},
        )
        rows = services.parse_table(fmt, text='名称\n无类型客户')
        mapped = services.map_row(fmt, rows[0])
        self.assertEqual(mapped['type'], 'customer')
        self.assertEqual(mapped['credit_days'], '7')

    def test_empty_file_rejected(self):
        with self.assertRaises(services.ImportFormatError):
            services.parse_table(self.partner_fmt, text='   ')


class PartnerImportTests(ImpexpBase):
    def test_import_partners_and_log(self):
        run = services.run_import(
            self.partner_fmt, text=PARTNER_CSV, file_name='partners.csv',
            operator=self.admin)
        self.assertEqual(run.status, ImportRun.Status.COMPLETED)
        self.assertEqual((run.total_rows, run.success_rows, run.failed_rows), (2, 2, 0))
        self.assertIn('1: OK', run.log)
        supplier = BusinessPartner.objects.get(code='IMP-P1')
        customer = BusinessPartner.objects.get(code='IMP-P2')
        self.assertEqual(supplier.type, 'supplier')
        self.assertEqual(supplier.credit_days, 15)
        self.assertEqual(customer.type, 'customer')
        self.assertEqual(customer.phone, '13800000002')
        self.assertEqual(run.created_by, self.admin)

    def test_bad_row_fails_while_others_succeed(self):
        text = (
            '编码,名称,类型\n'
            'IMP-BAD,,供应商\n'
            'IMP-OK,有效行,客户\n'
        )
        fmt = ImportFormat.objects.create(
            code='T_BAD', name='坏行', target='partner',
            mapping={'code': '编码', 'name': '名称', 'type': '类型'},
        )
        run = services.run_import(fmt, text=text)
        self.assertEqual(run.success_rows, 1)
        self.assertEqual(run.failed_rows, 1)
        self.assertEqual(run.status, ImportRun.Status.COMPLETED)
        self.assertIn('缺少必填字段：name', run.log)
        self.assertTrue(BusinessPartner.objects.filter(code='IMP-OK').exists())

    def test_update_existing_by_code(self):
        BusinessPartner.objects.create(code='IMP-P1', name='旧名称')
        run = services.run_import(self.partner_fmt, text=PARTNER_CSV)
        self.assertEqual(run.success_rows, 2)
        self.assertEqual(BusinessPartner.objects.get(code='IMP-P1').name, '导入供应商甲')
        run2 = services.run_import(self.partner_fmt, text='编码,名称\nIMP-P1,\n')
        self.assertEqual(run2.failed_rows, 1)


class ProductImportTests(ImpexpBase):
    def test_product_import_creates_spu_and_sku(self):
        fmt = ImportFormat.objects.create(
            code='T_PROD', name='商品', target='product',
            mapping={
                'title': '名称', 'sku_code': 'SKU编码', 'price': '价格',
                'cost': '成本', 'material_type': '物料类型',
            },
            defaults={'material_type': 'finished'},
        )
        text = '名称,SKU编码,价格,成本,物料类型\n导入商品甲,IMP-SKU1,99.50,60,成品\n'
        run = services.run_import(fmt, text=text)
        self.assertEqual(run.status, ImportRun.Status.COMPLETED, run.log)
        product = Product.objects.get(title='导入商品甲')
        sku = Sku.objects.get(product=product)
        self.assertEqual(sku.code, 'IMP-SKU1')
        self.assertEqual(sku.price, Decimal('99.50'))
        self.assertEqual(sku.cost, Decimal('60'))
        self.assertEqual(product.material_type, 'finished')

    def test_invalid_material_type_row_fails(self):
        fmt = ImportFormat.objects.create(
            code='T_PROD_BAD', name='商品', target='product',
            mapping={'title': '名称', 'price': '价格', 'material_type': '类型'},
        )
        run = services.run_import(fmt, text='名称,价格,类型\n坏商品,10,未知类型\n')
        self.assertEqual(run.status, ImportRun.Status.FAILED)
        self.assertIn('物料类型不合法', run.log)
        self.assertIn('全部行导入失败', run.error)


class OpeningStockTests(ImpexpBase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.warehouse = Warehouse.objects.create(
            name='导入仓', code='IMP-WH', type='self', contact='A', phone='1',
            province='广东', city='深圳', district='南山', address='科技园',
        )
        cls.product = Product.objects.create(title='期初商品', content='')
        cls.sku = Sku.objects.create(product=cls.product, code='IMP-STK1', price=10)

    def test_opening_stock_movement(self):
        fmt = ImportFormat.objects.create(
            code='T_STOCK', name='期初', target='opening_stock',
            mapping={
                'sku_code': 'SKU编码', 'warehouse_code': '仓库编码',
                'quantity': '数量', 'unit_cost': '单位成本',
            },
        )
        run = services.run_import(
            fmt, text='SKU编码,仓库编码,数量,单位成本\nIMP-STK1,IMP-WH,12,5.5\n')
        self.assertEqual(run.status, ImportRun.Status.COMPLETED, run.log)
        goods = WarehouseGoods.objects.get(sku=self.sku, warehouse=self.warehouse)
        self.assertEqual(goods.quantity, 12)
        movement = StockMovement.objects.get(sku=self.sku, biz_type='opening')
        self.assertEqual(movement.quantity, 12)
        self.assertEqual(movement.unit_cost, Decimal('5.5'))
        self.assertIn(f'IMPORT-{run.id}', movement.biz_ref)

    def test_unknown_sku_and_nonpositive_quantity(self):
        fmt = ImportFormat.objects.create(
            code='T_STOCK_BAD', name='期初', target='opening_stock',
            mapping={
                'sku_code': 'SKU编码', 'warehouse_code': '仓库编码', 'quantity': '数量',
            },
        )
        run = services.run_import(
            fmt, text='SKU编码,仓库编码,数量\nNOPE,IMP-WH,5\nIMP-STK1,IMP-WH,0\n')
        self.assertEqual(run.failed_rows, 2)
        self.assertIn('SKU 不存在', run.log)
        self.assertIn('必须大于 0', run.log)


class ExportTests(ImpexpBase):
    def test_export_partners_and_stock(self):
        services.run_import(self.partner_fmt, text=PARTNER_CSV)
        content = services.export_csv('partner')
        self.assertIn('code,name,type', content.splitlines()[0])
        self.assertIn('IMP-P1', content)
        self.assertIn('IMP-P2', content)
        headers, rows = services.export_rows('stock')
        self.assertEqual(headers[:3], ['warehouse_code', 'sku_code', 'product_title'])
        self.assertIsInstance(rows, list)

    def test_unknown_export_target(self):
        with self.assertRaises(services.ImportFormatError):
            services.export_csv('nope')


class OfxTests(TestCase):
    OFX = """OFXHEADER:100
<OFX><BANKMSGSRSV1><STMTTRNRS><STMTRS>
<BANKTRANLIST>
<STMTTRN>
<TRNTYPE>CREDIT
<DTPOSTED>20260105120000[+8:CST]
<TRNAMT>1200.00
<FITID>TX001
<NAME>客户回款
</STMTTRN>
<STMTTRN>
<TRNTYPE>DEBIT
<DTPOSTED>20260106
<TRNAMT>-300.50
<FITID>TX002
<MEMO>供应商付款
</STMTTRN>
</BANKTRANLIST></STMTRS></STMTTRNRS></BANKMSGSRSV1></OFX>
"""

    def test_parse_ofx_signed_amounts(self):
        rows = parse_statement_ofx(self.OFX)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]['deposit_amount'], Decimal('1200.00'))
        self.assertEqual(rows[0]['withdrawal_amount'], Decimal('0'))
        self.assertEqual(rows[0]['reference'], 'TX001')
        self.assertEqual(rows[1]['withdrawal_amount'], Decimal('300.50'))
        self.assertEqual(rows[1]['description'], '供应商付款')
        self.assertEqual(rows[1]['value_date'].isoformat(), '2026-01-06')

    def test_invalid_ofx(self):
        with self.assertRaises(BankError):
            parse_statement_ofx('')
        with self.assertRaises(BankError):
            parse_statement_ofx('<OFX></OFX>')


class OfxImportStatementTests(TestCase):
    def test_import_statement_from_ofx(self):
        from datetime import date

        from accounting.models import Account
        from common_doc.models import Currency
        from finance.bank_services import import_bank_statement
        from finance.models import Bank, BankAccount, BankStatement

        bank = Bank.objects.create(code='OFX-BANK', name='OFX 银行')
        account = BankAccount.objects.create(
            code='OFX-001', name='OFX 账户', bank=bank,
            currency=Currency.objects.get(code='CNY'),
            gl_account=Account.objects.get(code='1002'),
        )
        statement = import_bank_statement(
            bank_account=account, statement_no='OFX-IMP-1',
            statement_date=date(2026, 1, 31), ofx_text=OfxTests.OFX,
        )
        self.assertEqual(BankStatement.objects.count(), 1)
        self.assertEqual(statement.lines.count(), 2)
        self.assertEqual(statement.deposits_total, Decimal('1200.00'))
        self.assertEqual(statement.withdrawals_total, Decimal('300.50'))


class ImpexpApiTests(ImpexpBase):
    def test_permissions(self):
        self.assertEqual(
            self.api(self.plain_token).get('/api/impexp/formats/').status_code, 403)
        client = self.api()
        created = client.post('/api/impexp/formats/', {
            'code': 'api_fmt', 'name': 'API 格式', 'target': 'partner',
            'mapping': {'name': '名称', 'phone': '电话'},
        }, format='json')
        self.assertEqual(created.status_code, 201, created.content)
        self.assertEqual(created.json()['code'], 'API_FMT')
        fmt_id = created.json()['id']

        run = client.post('/api/impexp/runs/create/', {
            'format_id': fmt_id, 'file_name': 'api.csv',
            'text': '名称,电话\nAPI导入,13700000000\n',
        }, format='json')
        self.assertEqual(run.status_code, 201, run.content)
        self.assertEqual(run.json()['success_rows'], 1)
        self.assertTrue(BusinessPartner.objects.filter(name='API导入').exists())

        runs = client.get('/api/impexp/runs/')
        self.assertEqual(runs.json()['count'], 1)
        stats = client.get('/api/impexp/stats/')
        self.assertEqual(stats.json()['success_rows'], 1)

        exported = client.get('/api/impexp/export/?target=partner')
        self.assertEqual(exported.status_code, 200)
        self.assertIn('text/csv', exported['Content-Type'])
        self.assertIn('API导入', exported.content.decode('utf-8-sig'))

    def test_bad_format_and_export(self):
        client = self.api()
        bad = client.post('/api/impexp/formats/', {
            'code': 'bad', 'name': '错', 'target': 'nope',
        }, format='json')
        self.assertEqual(bad.status_code, 400)
        self.assertEqual(
            client.get('/api/impexp/export/?target=nope').status_code, 400)
