"""银行/现金/税（spec §5.6 §5.7）：对账单导入匹配、现金过账、税额行与申报。"""
from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db.models import Sum
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from accounting.models import Account, AcctSchema, Fact, Invoice, InvoiceLine
from common_doc.doc_status import DocAction, DocStatus, Posted
from common_doc.engine import apply_action
from common_doc.models import Currency
from core.services import next_number
from finance.bank_services import (
    BankError,
    auto_match_statement,
    ignore_statement_line,
    import_bank_statement,
    match_statement_line,
    parse_statement_csv,
    unmatch_statement_line,
)
from finance.models import (
    Bank,
    BankAccount,
    BankStatement,
    BankStatementLine,
    Cash,
    CashBook,
    CashLine,
    InvoiceTax,
    Tax,
    TaxDeclaration,
)
from finance.services import CashError, create_cash, create_payment, validate_cash
from finance.tax_services import (
    TaxError,
    file_tax_declaration,
    generate_tax_declaration,
    period_tax_summary,
)
from partners.models import BusinessPartner
from products.models import Product
from products.services import ensure_default_sku

User = get_user_model()

DOC_DATE = date(2035, 7, 10)


class TreasuryTaxBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.schema = AcctSchema.objects.get(name='主账套')
        cls.cny = Currency.objects.get(code='CNY')
        cls.bank_gl = Account.objects.get(code='1002')
        cls.cash_gl = Account.objects.get(code='1001')
        cls.expense_gl = Account.objects.get(code='6602')
        cls.counter_gl = Account.objects.get(code='1122')
        cls.bank = Bank.objects.create(code='BOC', name='中国银行')
        cls.account = BankAccount.objects.create(
            code='BOC-001', name='基本户', bank=cls.bank, account_no='6222000011112222',
            currency=cls.cny, gl_account=cls.bank_gl, opening_balance=Decimal('1000.00'),
        )
        cls.cash_book = CashBook.objects.create(
            code='CASH-001', name='备用金', gl_account=cls.cash_gl, currency=cls.cny,
        )
        cls.partner = BusinessPartner.objects.create(
            name='资金测试往来单位', type=BusinessPartner.Type.BOTH,
        )
        cls.tax = Tax.objects.get(code='vat_13')
        cls.product = Product.objects.create(
            title='税务测试商品', slug='tax-test-product', content='', status='published',
            tax_rate=cls.tax,
        )
        cls.sku = ensure_default_sku(cls.product, price='100.00')
        cls.admin = User.objects.create_superuser('treasury_admin', 'tr@test.com', 'pwd12345')
        cls.admin_token = Token.objects.create(user=cls.admin)
        cls.plain = User.objects.create_user('treasury_plain', 'trp@test.com', 'pwd12345')
        cls.plain_token = Token.objects.create(user=cls.plain)

    def auth(self, token=None):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f'Token {(token or self.admin_token).key}')
        return client

    def receive_payment(self, amount='200.00', day=DOC_DATE):
        return create_payment(
            direction='receive', partner=self.partner, amount=Decimal(amount),
            method='bank', bank_account=self.account, doc_date=day, operator=self.admin,
        )

    def statement(self, *, rows=None, csv_text='', begin='1000.00', end='1200.00'):
        if rows is None and not csv_text:
            rows = [{'value_date': DOC_DATE, 'deposit_amount': '200.00', 'description': '货款'}]
        return import_bank_statement(
            bank_account=self.account, statement_no=f'BS{uuid_suffix()}',
            statement_date=DOC_DATE, begin_balance=begin, end_balance=end,
            rows=rows, csv_text=csv_text, operator=self.admin,
        )

    def invoice(self, direction, price='100.00', tax_rate=Decimal('0.13'), day=DOC_DATE):
        invoice = Invoice.objects.create(
            doc_no=next_number('sales_invoice' if direction == 'sales' else 'purchase_invoice'),
            direction=direction, doc_date=day, schema=self.schema, currency=self.cny,
            conversion_rate=1, partner=self.partner,
        )
        InvoiceLine.objects.create(
            invoice=invoice, line_no=1, product=self.product, sku=self.sku,
            quantity=1, unit_price=Decimal(price), tax_rate=tax_rate,
        )
        apply_action(invoice, DocAction.COMPLETE, operator=self.admin)
        invoice.refresh_from_db()
        return invoice


def uuid_suffix():
    from uuid import uuid4

    return uuid4().hex[:8]


class BankStatementTest(TreasuryTaxBase):
    def test_csv_parser_header_and_totals(self):
        statement = self.statement(csv_text=(
            '日期,摘要,流水号,收入,支出\n'
            '2035-07-10,货款,TRX001,200.00,\n'
            '2035-07-11,手续费,TRX002,,5.50\n'
        ))
        self.assertEqual(statement.lines.count(), 2)
        self.assertEqual(statement.deposits_total, Decimal('200.00'))
        self.assertEqual(statement.withdrawals_total, Decimal('5.50'))
        self.assertEqual(statement.status, BankStatement.Status.IMPORTED)

    def test_csv_parser_invalid_row(self):
        with self.assertRaises(BankError):
            parse_statement_csv('2026-13-40,坏行,,1,2')

    def test_auto_match_matches_payment_and_balances(self):
        payment = self.receive_payment()
        statement = self.statement()
        result = auto_match_statement(statement)
        self.assertEqual(result['matched'], 1)
        statement.refresh_from_db()
        line = statement.lines.first()
        self.assertEqual(line.match_status, BankStatementLine.MatchStatus.MATCHED)
        self.assertEqual(line.payment_id, payment.pk)
        self.assertEqual(statement.status, BankStatement.Status.RECONCILED)
        recon = statement.reconciliation()
        self.assertEqual(recon['book_balance'], Decimal('1200.00'))
        self.assertEqual(recon['difference'], Decimal('0'))

    def test_auto_match_leaves_unmatched_and_partial(self):
        self.receive_payment()
        statement = self.statement(rows=[
            {'value_date': DOC_DATE, 'deposit_amount': '200.00', 'description': '货款'},
            {'value_date': DOC_DATE, 'withdrawal_amount': '9.90', 'description': '手续费'},
        ])
        result = auto_match_statement(statement)
        self.assertEqual(result['matched'], 1)
        self.assertEqual(result['unmatched'], 1)
        self.assertEqual(result['status'], BankStatement.Status.PARTIAL)

    def test_manual_match_unmatch_ignore(self):
        payment = self.receive_payment()
        statement = self.statement()
        line = statement.lines.first()
        match_statement_line(line, payment)
        line.refresh_from_db()
        self.assertEqual(line.match_status, BankStatementLine.MatchStatus.MATCHED)
        unmatch_statement_line(line)
        line.refresh_from_db()
        self.assertEqual(line.match_status, BankStatementLine.MatchStatus.UNMATCHED)
        self.assertIsNone(line.payment_id)
        ignore_statement_line(line)
        line.refresh_from_db()
        self.assertEqual(line.match_status, BankStatementLine.MatchStatus.IGNORED)
        self.assertEqual(statement.refresh_status(), BankStatement.Status.RECONCILED)

    def test_match_rejects_amount_or_direction_mismatch(self):
        payment = self.receive_payment('150.00')
        statement = self.statement()
        with self.assertRaises(BankError):
            match_statement_line(statement.lines.first(), payment)

    def test_match_assigns_statement_account_when_payment_lacks_one(self):
        payment = create_payment(
            direction='receive', partner=self.partner, amount=Decimal('200.00'),
            method='bank', doc_date=DOC_DATE, operator=self.admin,
        )
        self.assertIsNone(payment.bank_account_id)
        statement = self.statement()
        result = auto_match_statement(statement)
        self.assertEqual(result['matched'], 1)
        payment.refresh_from_db()
        self.assertEqual(payment.bank_account_id, self.account.pk)
        recon = statement.reconciliation()
        self.assertEqual(recon['book_balance'], Decimal('1200.00'))
        self.assertEqual(recon['difference'], Decimal('0'))

    def test_match_rejects_incompatible_bank_gl(self):
        other = BankAccount.objects.create(
            code='BOC-002', name='其他货币户', bank=self.bank, currency=self.cny,
            gl_account=Account.objects.get(code='1012'), opening_balance=0,
        )
        payment = create_payment(
            direction='receive', partner=self.partner, amount=Decimal('200.00'),
            method='bank', doc_date=DOC_DATE, operator=self.admin,
        )
        statement = import_bank_statement(
            bank_account=other, statement_no=f'BS{uuid_suffix()}',
            statement_date=DOC_DATE, begin_balance='0.00', end_balance='200.00',
            rows=[{'value_date': DOC_DATE, 'deposit_amount': '200.00'}],
            operator=self.admin,
        )
        with self.assertRaises(BankError):
            match_statement_line(statement.lines.first(), payment)
        self.assertEqual(auto_match_statement(statement)['matched'], 0)
        payment.refresh_from_db()
        self.assertIsNone(payment.bank_account_id)

    def test_payment_uses_bank_account_gl(self):
        payment = self.receive_payment()
        fact = Fact.objects.get(doc_type='payment', doc_id=payment.pk, kind=Fact.Kind.ORIGINAL)
        line = fact.lines.get(account=self.bank_gl)
        self.assertEqual(line.amount_source_dr, Decimal('200.00'))

    def test_api_statement_import_and_auto_match(self):
        payment = self.receive_payment()
        client = self.auth()
        res = client.post('/api/finance/bank-statements/', {
            'bank_account': self.account.pk,
            'statement_no': f'BSAPI{uuid_suffix()}',
            'statement_date': DOC_DATE.isoformat(),
            'begin_balance': '1000.00',
            'end_balance': '1200.00',
            'rows': [{'value_date': DOC_DATE.isoformat(), 'deposit_amount': '200.00'}],
        }, format='json')
        self.assertEqual(res.status_code, 201, res.data)
        statement_id = res.data['id']
        self.assertEqual(res.data['lines'][0]['match_status'], 'unmatched')
        res = client.post(
            f'/api/finance/bank-statements/{statement_id}/auto-match/', {}, format='json',
        )
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['matched'], 1)
        self.assertEqual(res.data['statement']['lines'][0]['payment'], payment.pk)
        res = client.post(
            f"/api/finance/bank-statements/{statement_id}/lines/"
            f"{res.data['statement']['lines'][0]['id']}/unmatch/", {}, format='json',
        )
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['lines'][0]['match_status'], 'unmatched')

    def test_api_statement_permissions(self):
        client = APIClient()
        self.assertEqual(client.get('/api/finance/bank-statements/').status_code, 401)
        plain = self.auth(self.plain_token)
        self.assertEqual(plain.get('/api/finance/bank-statements/').status_code, 403)
        self.assertEqual(
            plain.post('/api/finance/bank-statements/', {}, format='json').status_code, 403,
        )

    def test_api_bank_account_create_list(self):
        client = self.auth()
        res = client.post('/api/finance/banks/', {'code': 'ICBC', 'name': '工商银行'}, format='json')
        self.assertEqual(res.status_code, 201, res.data)
        res = client.post('/api/finance/bank-accounts/', {
            'code': 'ICBC-001', 'name': '工商一般户', 'bank': res.data['id'],
            'account_no': '6222000099990000', 'currency': self.cny.pk,
            'gl_account': self.bank_gl.pk, 'opening_balance': '50.00',
        }, format='json')
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data['book_balance'], '50.00')
        res = client.get('/api/finance/bank-accounts/')
        self.assertEqual(res.status_code, 200)
        self.assertGreaterEqual(res.data['count'], 2)


class CashTest(TreasuryTaxBase):
    def cash(self, lines):
        return create_cash(
            cash_book=self.cash_book, lines=lines, doc_date=DOC_DATE,
            description='日常报销', operator=self.admin,
        )

    def test_create_and_post_balanced_entries(self):
        cash = self.cash([
            {'kind': 'in', 'account': self.counter_gl, 'amount': '100.00', 'partner': self.partner},
            {'kind': 'out', 'account': self.expense_gl, 'amount': '30.00'},
        ])
        self.assertEqual(cash.doc_status, DocStatus.COMPLETED)
        self.assertEqual(cash.posted, Posted.POSTED)
        self.assertEqual(cash.inflow, Decimal('100.00'))
        self.assertEqual(cash.outflow, Decimal('30.00'))
        fact = Fact.objects.get(doc_type='cash', doc_id=cash.pk, kind=Fact.Kind.ORIGINAL)
        cash_lines = fact.lines.filter(account=self.cash_gl)
        self.assertEqual(
            cash_lines.aggregate(total=Sum('amount_source_dr'))['total'], Decimal('100.00'),
        )
        self.assertEqual(
            cash_lines.aggregate(total=Sum('amount_source_cr'))['total'], Decimal('30.00'),
        )
        self.assertEqual(
            fact.lines.aggregate(total=Sum('amount_source_dr'))['total'],
            fact.lines.aggregate(total=Sum('amount_source_cr'))['total'],
        )

    def test_reverse_cash(self):
        cash = self.cash([{'kind': 'in', 'account': self.counter_gl, 'amount': '50.00'}])
        apply_action(cash, DocAction.REVERSE, operator=self.admin)
        cash.refresh_from_db()
        self.assertEqual(cash.doc_status, DocStatus.REVERSED)
        self.assertTrue(Fact.objects.filter(
            doc_type='cash', doc_id=cash.pk, kind=Fact.Kind.REVERSAL,
        ).exists())

    def test_validate_rejects_empty_and_invalid_lines(self):
        cash = Cash.objects.create(
            doc_no=next_number('cash'), doc_date=DOC_DATE, cash_book=self.cash_book,
        )
        with self.assertRaises(CashError):
            validate_cash(cash)
        CashLine.objects.create(
            cash=cash, line_no=1, kind='out', account=self.expense_gl, amount=0,
        )
        with self.assertRaises(CashError):
            validate_cash(cash)

    def test_api_cash_create_and_list(self):
        client = self.auth()
        res = client.post('/api/finance/cash/', {
            'cash_book': self.cash_book.pk,
            'doc_date': DOC_DATE.isoformat(),
            'description': '差旅报销',
            'lines': [{'kind': 'out', 'account': self.expense_gl.pk, 'amount': '88.00'}],
        }, format='json')
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data['outflow'], '88.00')
        res = client.get('/api/finance/cash/')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['count'], 1)
        res = client.get(f"/api/finance/cash/{res.data['results'][0]['id']}/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['cash_book_name'], self.cash_book.name)


    def test_api_cash_reverse(self):
        client = self.auth()
        res = client.post('/api/finance/cash/', {
            'cash_book': self.cash_book.pk,
            'doc_date': DOC_DATE.isoformat(),
            'lines': [{'kind': 'out', 'account': self.expense_gl.pk, 'amount': '88.00'}],
        }, format='json')
        self.assertEqual(res.status_code, 201, res.data)
        cash_id = res.data['id']
        res = client.post(f'/api/finance/cash/{cash_id}/action/', {'action': 'reverse'}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['doc_status'], DocStatus.REVERSED)
        plain = self.auth(self.plain_token)
        res = plain.post(f'/api/finance/cash/{cash_id}/action/', {'action': 'reverse'}, format='json')
        self.assertEqual(res.status_code, 403)


class TaxTest(TreasuryTaxBase):
    def test_invoice_post_creates_tax_lines(self):
        invoice = self.invoice('sales')
        tax_line = InvoiceTax.objects.get(invoice=invoice)
        self.assertEqual(tax_line.tax, self.tax)
        self.assertEqual(tax_line.base_amount, Decimal('100.00'))
        self.assertEqual(tax_line.tax_amount, Decimal('13.00'))

    def test_invoice_reverse_removes_tax_lines(self):
        invoice = self.invoice('sales')
        apply_action(invoice, DocAction.REVERSE, operator=self.admin)
        self.assertFalse(InvoiceTax.objects.filter(invoice=invoice).exists())

    def test_generate_output_and_input_declarations(self):
        sales = self.invoice('sales')
        self.invoice('purchase')
        period = sales.period
        output = generate_tax_declaration(period, TaxDeclaration.Type.OUTPUT)
        tax_input = generate_tax_declaration(period, TaxDeclaration.Type.INPUT)
        self.assertEqual(output.tax_amount, Decimal('13.00'))
        self.assertEqual(tax_input.tax_amount, Decimal('13.00'))
        self.assertEqual(output.lines.count(), 1)
        summary = period_tax_summary(period)
        self.assertEqual(summary['payable_tax'], Decimal('0.00'))
        self.assertEqual(output.lines.first().tax, self.tax)

    def test_filed_declaration_cannot_regenerate(self):
        invoice = self.invoice('sales')
        declaration = generate_tax_declaration(invoice.period, TaxDeclaration.Type.OUTPUT)
        file_tax_declaration(declaration, operator=self.admin)
        with self.assertRaises(TaxError):
            generate_tax_declaration(invoice.period, TaxDeclaration.Type.OUTPUT)

    def test_generate_without_invoices_has_zero_totals(self):
        from accounting.models import Period

        period = Period.objects.filter(year=2035, period_no=7).first()
        if period is None:
            from accounting.services import ensure_year_periods

            ensure_year_periods(2035)
            period = Period.objects.get(year=2035, period_no=7)
        declaration = generate_tax_declaration(period, TaxDeclaration.Type.OUTPUT)
        self.assertEqual(declaration.taxable_amount, Decimal('0'))
        self.assertEqual(declaration.tax_amount, Decimal('0'))
        with self.assertRaises(TaxError):
            file_tax_declaration(declaration)

    def test_api_tax_and_declaration_flow(self):
        invoice = self.invoice('sales')
        client = self.auth()
        res = client.get('/api/finance/taxes/?tax_type=sales')
        self.assertEqual(res.status_code, 200)
        self.assertTrue(any(row['code'] == 'vat_13' for row in res.data['results']))
        res = client.post('/api/finance/tax-declarations/', {
            'period': invoice.period_id, 'declaration_type': 'output',
        }, format='json')
        self.assertEqual(res.status_code, 201, res.data)
        declaration_id = res.data['declaration']['id']
        self.assertEqual(res.data['declaration']['tax_amount'], '13.00')
        res = client.post(f'/api/finance/tax-declarations/{declaration_id}/file/', {}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['status'], TaxDeclaration.Status.FILED)
        res = client.get('/api/finance/tax-declarations/summary/', {'period': invoice.period_id})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['output_tax'], Decimal('13.00'))

    def test_api_tax_permissions(self):
        client = APIClient()
        self.assertEqual(client.get('/api/finance/taxes/').status_code, 401)
        plain = self.auth(self.plain_token)
        self.assertEqual(plain.get('/api/finance/taxes/').status_code, 403)
        self.assertEqual(plain.get('/api/finance/tax-declarations/').status_code, 403)
