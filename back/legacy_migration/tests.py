import os
import tempfile
from datetime import datetime

from django.contrib.auth import get_user_model
from django.test import TestCase

from products.models import Product
from store.models import Store
from water.models import (
    BucketCredit,
    BucketDebt,
    BucketDeposit,
    DepositLog,
    TicketAccount,
    TicketLog,
    TicketType,
    WaterProductConfig,
)

from .models import LegacyIdMap
from .services import import_water_ledgers, verify_water_ledgers
from .sql_dump import load_dump

User = get_user_model()

COLUMNS = {
    'eb_water_ticket_account': [
        'id', 'uid', 'ticket_no', 'total_buckets', 'used_buckets',
        'remaining_buckets', 'prepaid_delivery_buckets', 'prepaid_delivery_fee',
        'valid_start', 'valid_end', 'is_new_customer', 'deposit_paid',
        'deposit_amount', 'status', 'create_time', 'update_time', 'product_id',
        'original_order_id', 'water_ticket_amount',
    ],
    'eb_water_ticket_log': [
        'id', 'uid', 'ticket_account_id', 'order_id', 'change_buckets',
        'before_buckets', 'after_buckets', 'type', 'remark', 'create_time',
        'source_type', 'source_id',
    ],
    'eb_water_bucket_deposit': [
        'id', 'uid', 'order_id', 'deposit_count', 'deposit_amount',
        'paid_amount', 'status', 'pay_order_id', 'paid_time', 'remark',
        'create_time', 'update_time', 'pay_order_id_text', 'pay_type',
    ],
    'eb_water_deposit_log': [
        'id', 'uid', 'type', 'bucket_count', 'amount', 'unit_price',
        'order_id', 'pay_type', 'status', 'before_count', 'after_count',
        'operator', 'remark', 'create_time',
    ],
    'eb_water_bucket_credit': [
        'id', 'uid', 'product_id', 'credit_total', 'credit_used', 'update_time',
    ],
    'eb_water_bucket_debt': [
        'id', 'uid', 'order_id', 'delivery_man_id', 'store_id', 'product_id',
        'delivery_buckets', 'deposit_count', 'debt_buckets', 'unit_price',
        'debt_amount', 'status', 'paid_time', 'remark', 'create_time', 'update_time',
    ],
    'eb_water_product_config': [
        'id', 'product_id', 'buy_count', 'give_buckets', 'total_buckets',
        'expire_days', 'sort', 'status', 'create_time', 'update_time',
    ],
}


def _sql_value(value):
    if value is None:
        return 'NULL'
    if isinstance(value, (int, float)):
        return str(value)
    text = str(value).replace('\\', '\\\\').replace("'", "\\'")
    return f"'{text}'"


def _ddl(table):
    body = ',\n'.join(f'  `{column}` text' for column in COLUMNS[table])
    return f'CREATE TABLE `{table}` (\n{body}\n) ENGINE=InnoDB;\n'


def _insert(table, rows):
    values = ',\n'.join(
        '(' + ','.join(_sql_value(value) for value in row) + ')' for row in rows
    )
    return f'INSERT INTO `{table}` VALUES {values};\n'


ACCOUNT_ROW = [
    1, 101, 'A,B', 12, 2, 10, 0, '0.00', '2026-01-01', '2026-12-31', 1, 1,
    '60.00', 1, '2026-01-02 10:00:00', '2026-01-02 10:00:00', 23, None, '300.00',
]
TICKET_LOG_ROWS = [
    [1001, 101, 1, 500, 10, 0, 10, 1, '购买充值', '2026-01-02 10:00:00', 0, None],
    [1002, 101, 1, 501, -2, 10, 8, 3, '配送核销', '2026-01-03 10:00:00', 0, None],
    [1003, 101, 1, 502, 3, 8, 11, 2, '券赠送', '2026-01-04 10:00:00', 1, 88],
    [1004, 101, 1, 0, -1, 11, 10, 4, '过期失效', '2026-01-05 10:00:00', 0, None],
]
DEPOSIT_ROW = [
    2001, 101, 500, 2, '60.00', '60.00', 1, 9001, '2026-01-02 10:00:00',
    "O'Reilly", '2026-01-02 10:00:00', '2026-01-02 10:00:00', 'PAY-1', 'weixin',
]
DEPOSIT_LOG_ROW = [
    3001, 101, 1, 2, '60.00', '30.00', '500', 'weixin', 1, 0, 2,
    'admin', '缴纳押金', '2026-01-02 10:00:00',
]
CREDIT_ROW = [4001, 101, 23, 20, 5, '2026-01-06 10:00:00']
DEBT_ROW = [
    5001, 101, 500, 7, 5, 23, 3, 2, 1, '30.00', '30.00', 0, None,
    '欠一桶', '2026-01-03 10:00:00', '2026-01-03 10:00:00',
]
CONFIG_ROW = [
    6001, 23, 10, 2, 12, 365, 0, 1,
    '2026-01-01 10:00:00', '2026-01-01 10:00:00',
]


def build_dump(*, account_rows=None, log_rows=None):
    parts = []
    rows_by_table = {
        'eb_water_ticket_account': account_rows or [ACCOUNT_ROW],
        'eb_water_ticket_log': log_rows or TICKET_LOG_ROWS,
        'eb_water_bucket_deposit': [DEPOSIT_ROW],
        'eb_water_deposit_log': [DEPOSIT_LOG_ROW],
        'eb_water_bucket_credit': [CREDIT_ROW],
        'eb_water_bucket_debt': [DEBT_ROW],
        'eb_water_product_config': [CONFIG_ROW],
    }
    for table, columns in COLUMNS.items():
        parts.append(_ddl(table))
        parts.append(_insert(table, rows_by_table[table]))
    return ''.join(parts)


class SqlDumpParserTests(TestCase):
    def test_parses_ddl_columns_and_extended_inserts(self):
        fd, path = tempfile.mkstemp(suffix='.sql')
        os.close(fd)
        self.addCleanup(os.unlink, path)
        with open(path, 'w', encoding='utf-8') as fh:
            fh.write(build_dump())

        data, columns = load_dump(path, ['eb_water_ticket_account', 'eb_water_ticket_log'])
        self.assertEqual(columns['eb_water_ticket_account'][:3], ['id', 'uid', 'ticket_no'])
        self.assertEqual(len(data['eb_water_ticket_account']), 1)
        account = data['eb_water_ticket_account'][0]
        self.assertEqual(account['ticket_no'], 'A,B')
        self.assertIsNone(account['original_order_id'])
        self.assertEqual(account['water_ticket_amount'], '300.00')
        self.assertEqual(len(data['eb_water_ticket_log']), 4)

    def test_escaped_quote_in_insert(self):
        fd, path = tempfile.mkstemp(suffix='.sql')
        os.close(fd)
        self.addCleanup(os.unlink, path)
        with open(path, 'w', encoding='utf-8') as fh:
            fh.write(build_dump())

        data, _ = load_dump(path, ['eb_water_bucket_deposit'])
        self.assertEqual(data['eb_water_bucket_deposit'][0]['remark'], "O'Reilly")


class LegacyWaterImportTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='legacy101', pk=101)
        self.product = Product.objects.create(title='17L 桶装水', content='test')
        self.store = Store.objects.create(
            name='旧门店', code='S-LEGACY', phone='13800000000',
            province='广东省', city='深圳市', district='南山区', address='科技园1号',
        )
        fd, self.dump_path = tempfile.mkstemp(suffix='.sql')
        os.close(fd)
        self.addCleanup(os.unlink, self.dump_path)
        with open(self.dump_path, 'w', encoding='utf-8') as fh:
            fh.write(build_dump())
        self.maps = {
            'user_map': {'101': self.user.pk},
            'product_map': {'23': self.product.pk},
            'store_map': {'5': self.store.pk},
        }

    def test_imports_four_ledgers_and_idempotent(self):
        result = import_water_ledgers(self.dump_path, **self.maps)
        self.assertEqual(result['errors'], [])
        self.assertTrue(result['stats']['accounts']['created'])

        account = TicketAccount.objects.get(user=self.user, product=self.product)
        self.assertEqual(account.total_buckets, 12)
        self.assertEqual(account.used_buckets, 2)
        self.assertEqual(account.remaining_buckets, 10)
        self.assertEqual(account.ticket_no, 'A,B')
        self.assertEqual(account.created_at.date(), datetime(2026, 1, 2).date())

        logs = TicketLog.objects.filter(account=account).order_by('source_id')
        self.assertEqual(logs.count(), 4)
        self.assertEqual(logs[0].type, TicketType.BUY)
        self.assertEqual(logs[1].type, TicketType.VERIFY)
        self.assertEqual(logs[2].type, TicketType.COUPON_GIFT)
        self.assertEqual(logs[3].type, TicketType.REFUND)
        self.assertIn('过期失效', logs[3].remark)

        deposit = BucketDeposit.objects.get(user=self.user)
        self.assertEqual(deposit.paid_amount, 60)
        self.assertEqual(deposit.remark, "O'Reilly")
        self.assertEqual(DepositLog.objects.get(user=self.user).order_sn, '500')

        credit = BucketCredit.objects.get(user=self.user)
        self.assertEqual((credit.credit_total, credit.credit_used), (20, 5))

        debt = BucketDebt.objects.get(user=self.user)
        self.assertEqual(debt.debt_buckets, 1)
        self.assertEqual(debt.store, self.store)
        self.assertEqual(debt.product, self.product)

        config = WaterProductConfig.objects.get(product=self.product)
        self.assertEqual(config.total_buckets, 12)
        self.assertTrue(LegacyIdMap.objects.filter(entity='water.ticket_account').exists())

        result = import_water_ledgers(self.dump_path, **self.maps)
        self.assertEqual(result['stats']['accounts']['created'], 0)
        self.assertEqual(TicketAccount.objects.count(), 1)
        self.assertEqual(TicketLog.objects.count(), 4)
        self.assertEqual(BucketDeposit.objects.count(), 1)
        self.assertEqual(DepositLog.objects.count(), 1)

    def test_dry_run_rolls_back(self):
        result = import_water_ledgers(self.dump_path, dry_run=True, **self.maps)
        self.assertTrue(result['dry_run'])
        self.assertEqual(TicketAccount.objects.count(), 0)
        self.assertEqual(LegacyIdMap.objects.count(), 0)

    def test_recomputes_opening_balance_when_legacy_flows_incomplete(self):
        row = list(ACCOUNT_ROW)
        row[3], row[5] = 20, 18
        with open(self.dump_path, 'w', encoding='utf-8') as fh:
            fh.write(build_dump(account_rows=[row]))

        import_water_ledgers(self.dump_path, **self.maps)
        account = TicketAccount.objects.get(user=self.user, product=self.product)
        opening = TicketLog.objects.get(account=account, source_type=98)
        self.assertEqual(opening.change_buckets, 8)
        self.assertEqual(opening.after_buckets, 8)
        report = verify_water_ledgers()
        self.assertEqual(report['errors'], [])
        self.assertEqual(report['warnings'], [])

    def test_verify_passes_after_import_and_detects_tampering(self):
        import_water_ledgers(self.dump_path, **self.maps)
        report = verify_water_ledgers(self.dump_path)
        self.assertEqual(report['errors'], [])
        self.assertGreaterEqual(report['accounts_checked'], 1)

        log = TicketLog.objects.order_by('id').first()
        TicketLog.objects.filter(pk=log.pk).update(after_buckets=999)
        report = verify_water_ledgers()
        self.assertTrue(any(row['scope'] == 'ticket_log' for row in report['errors']))