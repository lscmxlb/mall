"""手工凭证与总账（spec §5.3）：借贷平衡、过账、冲销、重过账、总账聚合。"""
from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from accounting import ledger, posting, services
from accounting.models import Account, AcctSchema, Fact, FactLine, Journal, JournalLine, Period
from common_doc.doc_status import DocAction, DocStatus, Posted
from common_doc.exceptions import DocActionError
from common_doc.models import Currency
from core.services import next_number

User = get_user_model()

DOC_DATE = date(2035, 5, 10)


class JournalTestBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.schema = AcctSchema.objects.get(name='主账套')
        cls.cny = Currency.objects.get(code='CNY')
        cls.usd = Currency.objects.get(code='USD')
        cls.cash = Account.objects.get(code='1001')
        cls.bank = Account.objects.get(code='1002')
        cls.revenue = Account.objects.get(code='6001')
        cls.expense = Account.objects.get(code='6602')
        cls.summary = Account.objects.get(code='2202')
        cls.admin = User.objects.create_superuser('journal_admin', 'journal@test.com', 'pwd12345')
        cls.admin_token = Token.objects.create(user=cls.admin)
        cls.plain = User.objects.create_user('journal_plain', 'jplain@test.com', 'pwd12345')
        cls.plain_token = Token.objects.create(user=cls.plain)

    def make_journal(self, lines, doc_date=DOC_DATE, currency=None, rate=Decimal('1')):
        journal = Journal.objects.create(
            doc_no=next_number('journal'),
            doc_date=doc_date,
            schema=self.schema,
            currency=currency or self.cny,
            conversion_rate=rate,
        )
        JournalLine.objects.bulk_create([
            JournalLine(journal=journal, line_no=index + 1, account=account, debit=debit, credit=credit)
            for index, (account, debit, credit) in enumerate(lines)
        ])
        return journal

    def balanced_journal(self, amount=Decimal('100.00'), **kwargs):
        return self.make_journal(
            [(self.cash, amount, Decimal('0')), (self.revenue, Decimal('0'), amount)], **kwargs,
        )


class JournalPostingTest(JournalTestBase):
    def test_complete_posts_fact_with_balanced_lines(self):
        journal = self.balanced_journal()
        result = apply_and_refresh(journal)
        self.assertEqual(result.doc_status, DocStatus.COMPLETED)
        self.assertEqual(result.posted, Posted.POSTED)
        self.assertIsNotNone(result.period_id)

        fact = Fact.objects.get(doc_type='journal', doc_id=journal.pk)
        self.assertEqual(fact.kind, Fact.Kind.ORIGINAL)
        self.assertEqual(fact.date_acct, DOC_DATE)
        self.assertEqual(fact.lines.count(), 2)
        debit_line = fact.lines.get(account=self.cash)
        self.assertEqual(debit_line.amount_acct_dr, Decimal('100.00'))
        self.assertEqual(debit_line.amount_acct_cr, Decimal('0'))
        self.assertEqual(debit_line.amount_source_dr, Decimal('100.00'))
        credit_line = fact.lines.get(account=self.revenue)
        self.assertEqual(credit_line.amount_acct_cr, Decimal('100.00'))

    def test_unbalanced_journal_rejected(self):
        journal = self.make_journal([
            (self.cash, Decimal('100.00'), Decimal('0')),
            (self.revenue, Decimal('0'), Decimal('90.00')),
        ])
        with self.assertRaises(DocActionError) as ctx:
            from common_doc.engine import apply_action
            apply_action(journal, DocAction.COMPLETE)
        self.assertIn('借贷不平衡', ctx.exception.message)
        journal.refresh_from_db()
        self.assertEqual(journal.doc_status, DocStatus.DRAFTED)
        self.assertFalse(Fact.objects.exists())

    def test_same_line_with_both_sides_rejected(self):
        journal = self.make_journal([
            (self.cash, Decimal('50.00'), Decimal('50.00')),
            (self.revenue, Decimal('0'), Decimal('0')),
        ])
        with self.assertRaises(DocActionError):
            apply_and_refresh(journal)

    def test_summary_account_rejected(self):
        journal = self.make_journal([
            (self.summary, Decimal('100.00'), Decimal('0')),
            (self.revenue, Decimal('0'), Decimal('100.00')),
        ])
        with self.assertRaises(DocActionError) as ctx:
            apply_and_refresh(journal)
        self.assertIn('汇总科目', ctx.exception.message)

    def test_closed_period_rejected(self):
        services.ensure_year_periods(DOC_DATE.year)
        period = Period.objects.get(year=DOC_DATE.year, period_no=DOC_DATE.month)
        services.close_period(period)
        journal = self.balanced_journal()
        with self.assertRaises(DocActionError) as ctx:
            apply_and_refresh(journal)
        self.assertIn('已关闭', ctx.exception.message)
        journal.refresh_from_db()
        self.assertEqual(journal.doc_status, DocStatus.DRAFTED)
        self.assertFalse(Fact.objects.exists())

    def test_foreign_currency_conversion(self):
        journal = self.make_journal(
            [(self.cash, Decimal('100.00'), Decimal('0')), (self.revenue, Decimal('0'), Decimal('100.00'))],
            currency=self.usd, rate=Decimal('7.2'),
        )
        apply_and_refresh(journal)
        fact = Fact.objects.get(doc_type='journal', doc_id=journal.pk)
        self.assertEqual(fact.currency, self.usd)
        self.assertEqual(fact.conversion_rate, Decimal('7.20000000'))
        self.assertEqual(fact.lines.get(account=self.cash).amount_acct_dr, Decimal('720.00'))

    def test_foreign_currency_rounding_stays_balanced(self):
        journal = self.make_journal(
            [
                (self.cash, Decimal('33.33'), Decimal('0')),
                (self.expense, Decimal('33.34'), Decimal('0')),
                (self.revenue, Decimal('0'), Decimal('66.67')),
            ],
            currency=self.usd, rate=Decimal('7.1234'),
        )
        apply_and_refresh(journal)
        fact = Fact.objects.get(doc_type='journal', doc_id=journal.pk)
        debit = sum(line.amount_acct_dr for line in fact.lines.all())
        credit = sum(line.amount_acct_cr for line in fact.lines.all())
        self.assertEqual(debit, credit)

    def test_repost_is_idempotent(self):
        journal = self.balanced_journal()
        apply_and_refresh(journal)
        posting.repost_journal(journal)
        self.assertEqual(Fact.objects.filter(doc_type='journal', doc_id=journal.pk).count(), 1)
        self.assertEqual(FactLine.objects.filter(fact__doc_id=journal.pk).count(), 2)
        journal.refresh_from_db()
        self.assertEqual(journal.posted, Posted.POSTED)

    def test_void_after_posting_creates_reversal(self):
        journal = self.balanced_journal()
        apply_and_refresh(journal)
        from common_doc.engine import apply_action
        result = apply_action(journal, DocAction.VOID)
        self.assertEqual(result.doc_status, DocStatus.REVERSED)
        facts = Fact.objects.filter(doc_type='journal', doc_id=journal.pk)
        self.assertEqual(facts.count(), 2)
        reversal = facts.get(kind=Fact.Kind.REVERSAL)
        self.assertEqual(reversal.reversal_of.kind, Fact.Kind.ORIGINAL)
        debit = sum(line.amount_acct_dr for line in FactLine.objects.filter(fact__in=facts))
        credit = sum(line.amount_acct_cr for line in FactLine.objects.filter(fact__in=facts))
        self.assertEqual(debit, credit)
        self.assertEqual(facts.filter(kind=Fact.Kind.REVERSAL).first().lines.get(
            account=self.cash,
        ).amount_acct_cr, Decimal('100.00'))

    def test_reverse_requires_posted(self):
        journal = self.balanced_journal()
        from common_doc.engine import apply_action
        apply_action(journal, DocAction.COMPLETE)
        posting.repost_journal(journal)
        # 模拟未过账：直接清掉 Fact 后重过账会被拦截
        Fact.objects.filter(doc_type='journal', doc_id=journal.pk).delete()
        Journal.objects.filter(pk=journal.pk).update(posted=Posted.NOT_POSTED)
        journal.refresh_from_db()
        with self.assertRaises(DocActionError) as ctx:
            apply_action(journal, DocAction.REVERSE)
        self.assertIn('未过账', ctx.exception.message)

    def test_repost_rejected_when_reversed(self):
        journal = self.balanced_journal()
        apply_and_refresh(journal)
        from common_doc.engine import apply_action
        apply_action(journal, DocAction.VOID)
        with self.assertRaises(services.AccountingError):
            posting.repost_journal(journal)


class LedgerTest(JournalTestBase):
    def post_journal(self, lines, doc_date=DOC_DATE):
        journal = self.make_journal(lines, doc_date=doc_date)
        apply_and_refresh(journal)
        return journal

    def test_summary_aggregates_by_account(self):
        self.post_journal([
            (self.cash, Decimal('100.00'), Decimal('0')),
            (self.revenue, Decimal('0'), Decimal('100.00')),
        ])
        self.post_journal([
            (self.expense, Decimal('40.00'), Decimal('0')),
            (self.cash, Decimal('0'), Decimal('40.00')),
        ])
        rows = ledger.ledger_summary(self.schema, date_from=DOC_DATE, date_to=DOC_DATE)
        by_code = {row['code']: row for row in rows}
        self.assertEqual(by_code['1001']['debit'], '100.00')
        self.assertEqual(by_code['1001']['credit'], '40.00')
        self.assertEqual(by_code['1001']['closing'], '60.00')
        self.assertEqual(by_code['6001']['credit'], '100.00')
        self.assertEqual(by_code['6001']['closing'], '100.00')
        self.assertEqual(by_code['6602']['debit'], '40.00')

    def test_opening_balance_from_prior_period(self):
        self.post_journal([
            (self.cash, Decimal('80.00'), Decimal('0')),
            (self.revenue, Decimal('0'), Decimal('80.00')),
        ], doc_date=date(2035, 5, 1))
        self.post_journal([
            (self.expense, Decimal('30.00'), Decimal('0')),
            (self.cash, Decimal('0'), Decimal('30.00')),
        ], doc_date=date(2035, 6, 1))
        rows = ledger.ledger_summary(
            self.schema, date_from=date(2035, 6, 1), date_to=date(2035, 6, 30),
        )
        cash = next(row for row in rows if row['code'] == '1001')
        self.assertEqual(cash['opening'], '80.00')
        self.assertEqual(cash['debit'], '0.00')
        self.assertEqual(cash['credit'], '30.00')
        self.assertEqual(cash['closing'], '50.00')

    def test_detail_lines_carry_source_document(self):
        journal = self.post_journal([
            (self.cash, Decimal('100.00'), Decimal('0')),
            (self.revenue, Decimal('0'), Decimal('100.00')),
        ])
        rows, total = ledger.ledger_lines(self.schema, date_from=DOC_DATE, date_to=DOC_DATE)
        self.assertEqual(total, 2)
        cash_row = next(row for row in rows if row['account_code'] == '1001')
        self.assertEqual(cash_row['doc_type'], 'journal')
        self.assertEqual(cash_row['doc_id'], journal.pk)
        self.assertEqual(cash_row['doc_no'], journal.doc_no)
        self.assertEqual(cash_row['debit'], '100.00')

    def test_detail_lines_read_product_segment_title(self):
        """BUG-011 回归：明细账必须能带产品段出数。

        Product 继承 content.ContentBase，显示字段是 title 而非 name；
        ledger.py 早期写成 line.product.name，dev（PG）上一有带产品段的分录就 500，
        本地夹具的产品段恒为空所以一直没暴露。
        """
        from products.models import Product

        product = Product.objects.create(title='明细账回归商品', content='')
        journal = self.post_journal([
            (self.cash, Decimal('100.00'), Decimal('0')),
            (self.revenue, Decimal('0'), Decimal('100.00')),
        ])
        fact = Fact.objects.get(doc_type='journal', doc_id=journal.pk)
        line = fact.lines.get(account=self.cash)
        line.product = product
        line.save(update_fields=['product'])

        rows, total = ledger.ledger_lines(self.schema, date_from=DOC_DATE, date_to=DOC_DATE)
        self.assertEqual(total, 2)
        product_row = next(row for row in rows if row['id'] == line.pk)
        self.assertEqual(product_row['product_id'], product.pk)
        self.assertEqual(product_row['product_name'], '明细账回归商品')
        # 无产品段的行回落为空串而不是报错
        other_row = next(row for row in rows if row['id'] != line.pk)
        self.assertEqual(other_row['product_name'], '')


class JournalApiTest(JournalTestBase):
    def setUp(self):
        self.client = APIClient()
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {self.admin_token.key}')

    def payload(self, debit='100.00', credit='100.00'):
        return {
            'doc_date': DOC_DATE.isoformat(),
            'description': '测试凭证',
            'lines': [
                {'account': self.cash.pk, 'debit': debit, 'description': '收款'},
                {'account': self.revenue.pk, 'credit': credit, 'description': '收入'},
            ],
        }

    def test_unauthenticated_401(self):
        res = APIClient().get('/api/accounting/journals/')
        self.assertEqual(res.status_code, 401)

    def test_missing_permission_403(self):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f'Token {self.plain_token.key}')
        res = client.get('/api/accounting/journals/')
        self.assertEqual(res.status_code, 403)

    def test_create_update_delete_draft(self):
        res = self.client.post('/api/accounting/journals/create/', self.payload(), format='json')
        self.assertEqual(res.status_code, 201, res.data)
        self.assertTrue(res.data['doc_no'].startswith('GL'))
        self.assertEqual(res.data['total_debit'], '100.00')
        self.assertEqual(res.data['doc_status'], DocStatus.DRAFTED)
        pk = res.data['id']

        new_lines = [
            {'account': self.expense.pk, 'debit': '60.00'},
            {'account': self.bank.pk, 'credit': '60.00'},
        ]
        res = self.client.patch(
            f'/api/accounting/journals/{pk}/',
            {'description': '改摘要', 'lines': new_lines}, format='json',
        )
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['total_debit'], '60.00')
        self.assertEqual(len(res.data['lines']), 2)

        res = self.client.delete(f'/api/accounting/journals/{pk}/')
        self.assertEqual(res.status_code, 204)

    def test_complete_then_edit_rejected(self):
        journal = self.balanced_journal()
        res = self.client.post(
            f'/api/accounting/journals/{journal.pk}/action/', {'action': 'complete'}, format='json',
        )
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['posted'], Posted.POSTED)
        self.assertEqual(res.data['doc_status'], DocStatus.COMPLETED)

        res = self.client.patch(
            f'/api/accounting/journals/{journal.pk}/', {'description': 'x'}, format='json',
        )
        self.assertEqual(res.status_code, 400)
        res = self.client.delete(f'/api/accounting/journals/{journal.pk}/')
        self.assertEqual(res.status_code, 400)

    def test_unbalanced_complete_rejected_with_code(self):
        journal = self.make_journal([
            (self.cash, Decimal('100.00'), Decimal('0')),
            (self.revenue, Decimal('0'), Decimal('90.00')),
        ])
        res = self.client.post(
            f'/api/accounting/journals/{journal.pk}/action/', {'action': 'complete'}, format='json',
        )
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.data['code'], 'journal_not_postable')
        journal.refresh_from_db()
        self.assertEqual(journal.doc_status, DocStatus.DRAFTED)

    def test_repost_and_reverse_endpoints(self):
        journal = self.balanced_journal()
        self.client.post(
            f'/api/accounting/journals/{journal.pk}/action/', {'action': 'complete'}, format='json',
        )
        res = self.client.post(f'/api/accounting/journals/{journal.pk}/repost/', format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['posted'], Posted.POSTED)

        res = self.client.post(
            f'/api/accounting/journals/{journal.pk}/action/', {'action': 'reverse'}, format='json',
        )
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['doc_status'], DocStatus.REVERSED)

        res = self.client.post(f'/api/accounting/journals/{journal.pk}/repost/', format='json')
        self.assertEqual(res.status_code, 400)

    def test_journal_list_filters(self):
        draft = self.balanced_journal()
        posted = self.balanced_journal()
        self.client.post(
            f'/api/accounting/journals/{posted.pk}/action/', {'action': 'complete'}, format='json',
        )
        res = self.client.get('/api/accounting/journals/?posted=Y')
        self.assertEqual(res.status_code, 200)
        self.assertEqual([row['id'] for row in res.data['results']], [posted.pk])
        res = self.client.get('/api/accounting/journals/?search=GL')
        self.assertIn(draft.pk, [row['id'] for row in res.data['results']])

    def test_ledger_endpoints(self):
        journal = self.balanced_journal()
        self.client.post(
            f'/api/accounting/journals/{journal.pk}/action/', {'action': 'complete'}, format='json',
        )
        res = self.client.get(
            f'/api/accounting/ledger/summary/?date_from={DOC_DATE}&date_to={DOC_DATE}',
        )
        self.assertEqual(res.status_code, 200, res.data)
        cash = next(row for row in res.data['results'] if row['code'] == '1001')
        self.assertEqual(cash['debit'], '100.00')

        res = self.client.get(
            f'/api/accounting/ledger/lines/?account_code=1001&date_from={DOC_DATE}&date_to={DOC_DATE}',
        )
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['count'], 1)
        self.assertEqual(res.data['results'][0]['doc_no'], journal.doc_no)

    def test_ledger_lines_endpoint_with_product_segment(self):
        """BUG-011 线上回归：明细账接口带产品段不得 500，凭证接口的 product_name 要有值。

        dev 上 Product 有数据后 /api/accounting/ledger/lines/ 直接 500（AttributeError：
        'Product' object has no attribute 'name'）；本地夹具产品段恒空所以未暴露。
        """
        from products.models import Product

        product = Product.objects.create(title='接口回归商品', content='')
        journal = self.balanced_journal()
        apply_and_refresh(journal)
        fact = Fact.objects.get(doc_type='journal', doc_id=journal.pk)
        line = fact.lines.get(account=self.cash)
        line.product = product
        line.save(update_fields=['product'])

        res = self.client.get(f'/api/accounting/ledger/lines/?date_from={DOC_DATE}&date_to={DOC_DATE}')
        self.assertEqual(res.status_code, 200, getattr(res, 'data', None))
        target = next(row for row in res.data['results'] if row['id'] == line.pk)
        self.assertEqual(target['product_id'], product.pk)
        self.assertEqual(target['product_name'], '接口回归商品')

        # 凭证行的 product_name 走 JournalLineSerializer（source='product.title'）：
        # 修复前写 source='product.name'，DRF 会吞掉 AttributeError 并回落 default=''，
        # 表现为「有产品的凭证行产品名恒为空白」，故这里显式落产品段并断言取到 title。
        journal_line = journal.lines.get(account=self.cash)
        journal_line.product = product
        journal_line.save(update_fields=['product'])

        res = self.client.get(f'/api/accounting/journals/{journal.pk}/')
        self.assertEqual(res.status_code, 200, res.data)
        journal_row = next(
            row for row in res.data['lines'] if row['account'] == self.cash.pk
        )
        self.assertEqual(journal_row['product_name'], '接口回归商品')

    def test_batch_create(self):
        res = self.client.post(
            '/api/accounting/journal-batches/create/',
            {'doc_date': DOC_DATE.isoformat(), 'description': '五月凭证批'}, format='json',
        )
        self.assertEqual(res.status_code, 201, res.data)
        self.assertTrue(res.data['doc_no'].startswith('JB'))
        res = self.client.get('/api/accounting/journal-batches/')
        self.assertEqual(res.data['count'], 1)


def apply_and_refresh(journal, action=DocAction.COMPLETE):
    from common_doc.engine import apply_action
    apply_action(journal, action)
    journal.refresh_from_db()
    return journal
