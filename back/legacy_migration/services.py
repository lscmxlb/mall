"""旧库水业务四本账导入与对账。

迁移原则：只通过服务层写入，不绕过账本约束；重复执行以 LegacyIdMap 去重。
旧水票 type：1=购买 2=买赠 3=核销 4=过期失效，与新枚举含义不同，需显式映射。
"""

from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from products.models import Product
from water.models import (
    BucketCredit,
    BucketDebt,
    BucketDeposit,
    DepositLog,
    DepositLogType,
    DebtStatus,
    TicketAccount,
    TicketLog,
    TicketType,
    WaterProductConfig,
)

from .models import LegacyIdMap
from .sql_dump import load_dump

User = get_user_model()

LEGACY_SOURCE = 99
LEGACY_OPENING = 98
ENTITY_USER = 'legacy.user'
ENTITY_ACCOUNT = 'water.ticket_account'
ENTITY_TICKET_LOG = 'water.ticket_log'
ENTITY_DEPOSIT = 'water.bucket_deposit'
ENTITY_DEPOSIT_LOG = 'water.deposit_log'
ENTITY_CREDIT = 'water.bucket_credit'
ENTITY_DEBT = 'water.bucket_debt'
ENTITY_PRODUCT_CONFIG = 'water.product_config'

TABLES = (
    'eb_water_ticket_account',
    'eb_water_ticket_log',
    'eb_water_bucket_deposit',
    'eb_water_deposit_log',
    'eb_water_bucket_credit',
    'eb_water_bucket_debt',
    'eb_water_product_config',
)

LEGACY_TICKET_TYPES = {
    1: TicketType.BUY,
    2: TicketType.GIFT,
    3: TicketType.VERIFY,
    4: TicketType.REFUND,
    5: TicketType.ADMIN_ADJUST,
    6: TicketType.COUPON_GIFT,
}


def _as_int(value, default=0):
    if value in (None, ''):
        return default
    return int(value)


def _as_decimal(value, default='0'):
    if value in (None, ''):
        return Decimal(default)
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return Decimal(default)


def _as_dt(value):
    if value in (None, ''):
        return None
    if isinstance(value, datetime):
        dt = value
    else:
        text = str(value).strip()
        try:
            dt = datetime.fromisoformat(text)
        except ValueError:
            return None
        if len(text) <= 10:
            dt = datetime.combine(dt.date(), datetime.min.time())
    if timezone.is_naive(dt):
        dt = timezone.make_aware(dt, timezone.get_current_timezone())
    return dt


def _as_date(value):
    if value in (None, ''):
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    text = str(value).strip()[:10]
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


class ImportContext:
    def __init__(self, *, user_map=None, product_map=None, store_map=None,
                 strict=False, dry_run=False):
        self.user_map = {str(k): int(v) for k, v in (user_map or {}).items()}
        self.product_map = {str(k): int(v) for k, v in (product_map or {}).items()}
        self.store_map = {str(k): int(v) for k, v in (store_map or {}).items()}
        self.strict = strict
        self.dry_run = dry_run
        self.stats = defaultdict(lambda: {'created': 0, 'updated': 0, 'skipped': 0})
        self.errors = []
        self.discrepancies = []
        self._users = {}
        self._products = {}
        self._accounts = {}

    def fail(self, table, legacy_id, reason):
        self.errors.append({'table': table, 'legacy_id': legacy_id, 'reason': reason})
        if self.strict:
            raise ValueError(f'{table}#{legacy_id}: {reason}')

    def bump(self, key, action):
        self.stats[key][action] += 1

    def user(self, legacy_uid):
        uid = str(legacy_uid)
        if uid in self._users:
            return self._users[uid]
        target = self.user_map.get(uid)
        if target is None:
            mapped = LegacyIdMap.objects.filter(entity=ENTITY_USER, legacy_id=uid).first()
            target = mapped.target_id if mapped else None
        user = User.objects.filter(pk=target).first() if target else None
        self._users[uid] = user
        return user

    def product(self, legacy_product_id):
        pid = _as_int(legacy_product_id)
        if pid <= 0:
            return None
        key = str(pid)
        if key in self._products:
            return self._products[key]
        target = self.product_map.get(key)
        if target is None:
            mapped = LegacyIdMap.objects.filter(
                entity='products.product', legacy_id=key,
            ).first()
            target = mapped.target_id if mapped else None
        product = Product.objects.filter(pk=target).first() if target else None
        self._products[key] = product
        return product

    def store(self, legacy_store_id):
        sid = _as_int(legacy_store_id)
        if sid <= 0:
            return None
        target = self.store_map.get(str(sid))
        if target is None:
            mapped = LegacyIdMap.objects.filter(entity='store.store', legacy_id=str(sid)).first()
            target = mapped.target_id if mapped else None
        from store.models import Store
        return Store.objects.filter(pk=target).first() if target else None

    def bind(self, entity, legacy_id, target_id):
        conflict = LegacyIdMap.objects.filter(
            entity=entity, target_id=target_id,
        ).exclude(legacy_id=str(legacy_id)).first()
        if conflict is not None:
            self.fail(
                'id_map', legacy_id,
                f'{entity} 目标 {target_id} 已映射到旧 ID {conflict.legacy_id}',
            )
            return
        LegacyIdMap.objects.update_or_create(
            entity=entity, legacy_id=str(legacy_id),
            defaults={'target_id': target_id},
        )


def _import_accounts(ctx, rows):
    for row in rows:
        legacy_id = row.get('id')
        uid = row.get('uid')
        user = ctx.user(uid)
        if user is None:
            ctx.bump('accounts', 'skipped')
            ctx.fail('water.ticket_account', legacy_id, f'用户 {uid} 未映射')
            continue

        product_id = _as_int(row.get('product_id'))
        product = ctx.product(product_id)
        if product_id > 0 and product is None:
            ctx.bump('accounts', 'skipped')
            ctx.fail('water.ticket_account', legacy_id, f'商品 {product_id} 未映射')
            continue

        total = _as_int(row.get('total_buckets'))
        used = _as_int(row.get('used_buckets'))
        remaining = _as_int(row.get('remaining_buckets'))
        if total != used + remaining:
            ctx.discrepancies.append({
                'table': 'water.ticket_account', 'legacy_id': legacy_id,
                'field': 'total_buckets', 'legacy': total,
                'recomputed': used + remaining,
            })
            total = used + remaining

        defaults = {
            'ticket_no': str(row.get('ticket_no') or ''),
            'total_buckets': total,
            'used_buckets': used,
            'remaining_buckets': remaining,
            'prepaid_delivery_buckets': _as_int(row.get('prepaid_delivery_buckets')),
            'prepaid_delivery_fee': _as_decimal(row.get('prepaid_delivery_fee')),
            'valid_start': _as_date(row.get('valid_start')),
            'valid_end': _as_date(row.get('valid_end')),
            'is_new_customer': bool(_as_int(row.get('is_new_customer'), 1)),
            'deposit_paid': bool(_as_int(row.get('deposit_paid'), 0)),
            'deposit_amount': _as_decimal(row.get('deposit_amount')),
            'status': _as_int(row.get('status'), 1),
            'original_order_id': row.get('original_order_id') or None,
            'water_ticket_amount': _as_decimal(row.get('water_ticket_amount')),
        }
        account, created = TicketAccount.objects.get_or_create(
            user=user, product=product, defaults=defaults,
        )
        if not created:
            for key, value in defaults.items():
                setattr(account, key, value)
            account.save()
            ctx.bump('accounts', 'updated')
        else:
            ctx.bump('accounts', 'created')
        ctx._accounts[str(legacy_id)] = account
        ctx.bind(ENTITY_ACCOUNT, legacy_id, account.pk)
        created_at = _as_dt(row.get('create_time'))
        updated_at = _as_dt(row.get('update_time'))
        payload = {}
        if created_at:
            payload['created_at'] = created_at
        if updated_at:
            payload['updated_at'] = updated_at
        if payload:
            TicketAccount.objects.filter(pk=account.pk).update(**payload)


def _import_ticket_logs(ctx, rows):
    grouped = defaultdict(list)
    for row in rows:
        grouped[str(row.get('ticket_account_id'))].append(row)

    for legacy_account_id, account_rows in grouped.items():
        account = ctx._accounts.get(legacy_account_id)
        if account is None:
            mapped = LegacyIdMap.objects.filter(
                entity=ENTITY_ACCOUNT, legacy_id=legacy_account_id,
            ).first()
            account = TicketAccount.objects.filter(pk=mapped.target_id).first() if mapped else None
        if account is None:
            for row in account_rows:
                ctx.bump('ticket_logs', 'skipped')
                ctx.fail('water.ticket_log', row.get('id'),
                         f'水票账户 {legacy_account_id} 未导入')
            continue

        ordered = sorted(
            account_rows,
            key=lambda row: (str(row.get('create_time') or ''), _as_int(row.get('id'))),
        )
        changes = []
        for row in ordered:
            legacy_type = _as_int(row.get('type'), 1)
            ticket_type = LEGACY_TICKET_TYPES.get(legacy_type)
            if ticket_type is None:
                ctx.bump('ticket_logs', 'skipped')
                ctx.fail('water.ticket_log', row.get('id'), f'未知水票类型 {legacy_type}')
                continue
            if _as_int(row.get('source_type')) == 1 and ticket_type != TicketType.COUPON_GIFT:
                ticket_type = TicketType.COUPON_GIFT
            changes.append((row, ticket_type, _as_int(row.get('change_buckets'))))

        opening = account.remaining_buckets - sum(change for _, _, change in changes)
        running = opening
        if opening:
            TicketLog.objects.update_or_create(
                source_type=LEGACY_OPENING, source_id=account.pk,
                defaults={
                    'user': account.user,
                    'account': account,
                    'order_id': 0,
                    'change_buckets': opening,
                    'before_buckets': 0,
                    'after_buckets': opening,
                    'type': TicketType.ADMIN_ADJUST,
                    'remark': '迁移期初余额重算',
                },
            )
            opening_log = TicketLog.objects.get(
                source_type=LEGACY_OPENING, source_id=account.pk,
            )
            first_dt = _as_dt(ordered[0].get('create_time')) if ordered else None
            created_at = (first_dt - timedelta(seconds=1)) if first_dt else account.created_at
            TicketLog.objects.filter(pk=opening_log.pk).update(created_at=created_at)
        else:
            TicketLog.objects.filter(
                source_type=LEGACY_OPENING, source_id=account.pk,
            ).delete()

        for row, ticket_type, change in changes:
            before = running
            after = before + change
            remark = str(row.get('remark') or '')
            if _as_int(row.get('type')) == 4 and '退款' not in remark:
                remark = f'[旧类型4] {remark}'.strip()
            defaults = {
                'user': account.user,
                'account': account,
                'order_id': _as_int(row.get('order_id')),
                'change_buckets': change,
                'before_buckets': before,
                'after_buckets': after,
                'type': ticket_type,
                'remark': remark[:255],
            }
            log, created = TicketLog.objects.update_or_create(
                source_type=LEGACY_SOURCE, source_id=_as_int(row.get('id')),
                defaults=defaults,
            )
            ctx.bump('ticket_logs', 'created' if created else 'updated')
            ctx.bind(ENTITY_TICKET_LOG, row.get('id'), log.pk)
            created_at = _as_dt(row.get('create_time'))
            if created_at:
                TicketLog.objects.filter(pk=log.pk).update(created_at=created_at)
            running = after


def _import_deposits(ctx, rows):
    for row in rows:
        legacy_id = row.get('id')
        uid = row.get('uid')
        user = ctx.user(uid)
        if user is None:
            ctx.bump('deposits', 'skipped')
            ctx.fail('water.bucket_deposit', legacy_id, f'用户 {uid} 未映射')
            continue
        defaults = {
            'user': user,
            'order_id': _as_int(row.get('order_id')),
            'deposit_count': _as_int(row.get('deposit_count')),
            'deposit_amount': _as_decimal(row.get('deposit_amount')),
            'paid_amount': _as_decimal(row.get('paid_amount')),
            'status': _as_int(row.get('status')),
            'pay_order_id': _as_int(row.get('pay_order_id')),
            'pay_order_id_text': str(row.get('pay_order_id_text') or ''),
            'pay_type': str(row.get('pay_type') or ''),
            'paid_time': _as_dt(row.get('paid_time')),
            'remark': str(row.get('remark') or '')[:255],
        }
        mapping = LegacyIdMap.objects.filter(
            entity=ENTITY_DEPOSIT, legacy_id=str(legacy_id),
        ).first()
        deposit = BucketDeposit.objects.filter(pk=mapping.target_id).first() if mapping else None
        if deposit is None:
            deposit = BucketDeposit.objects.create(**defaults)
            ctx.bump('deposits', 'created')
        else:
            for key, value in defaults.items():
                setattr(deposit, key, value)
            deposit.save()
            ctx.bump('deposits', 'updated')
        ctx.bind(ENTITY_DEPOSIT, legacy_id, deposit.pk)
        payload = {}
        if row.get('create_time'):
            payload['created_at'] = _as_dt(row.get('create_time'))
        if row.get('update_time'):
            payload['updated_at'] = _as_dt(row.get('update_time'))
        if payload:
            BucketDeposit.objects.filter(pk=deposit.pk).update(**payload)


def _import_deposit_logs(ctx, rows):
    for row in rows:
        legacy_id = row.get('id')
        uid = row.get('uid')
        user = ctx.user(uid)
        if user is None:
            ctx.bump('deposit_logs', 'skipped')
            ctx.fail('water.deposit_log', legacy_id, f'用户 {uid} 未映射')
            continue
        defaults = {
            'user': user,
            'type': _as_int(row.get('type')),
            'bucket_count': _as_int(row.get('bucket_count')),
            'amount': _as_decimal(row.get('amount')),
            'unit_price': _as_decimal(row.get('unit_price')),
            'order_sn': str(row.get('order_id') or '')[:32],
            'pay_type': str(row.get('pay_type') or '')[:20],
            'status': _as_int(row.get('status')),
            'before_count': _as_int(row.get('before_count')),
            'after_count': _as_int(row.get('after_count')),
            'operator': str(row.get('operator') or '')[:50],
            'remark': str(row.get('remark') or '')[:255],
        }
        mapping = LegacyIdMap.objects.filter(
            entity=ENTITY_DEPOSIT_LOG, legacy_id=str(legacy_id),
        ).first()
        log = DepositLog.objects.filter(pk=mapping.target_id).first() if mapping else None
        if log is None:
            log = DepositLog.objects.create(**defaults)
            ctx.bump('deposit_logs', 'created')
        else:
            for key, value in defaults.items():
                setattr(log, key, value)
            log.save()
            ctx.bump('deposit_logs', 'updated')
        ctx.bind(ENTITY_DEPOSIT_LOG, legacy_id, log.pk)
        created_at = _as_dt(row.get('create_time'))
        if created_at:
            DepositLog.objects.filter(pk=log.pk).update(created_at=created_at)


def _import_credits(ctx, rows):
    for row in rows:
        legacy_id = row.get('id')
        uid = row.get('uid')
        user = ctx.user(uid)
        if user is None:
            ctx.bump('credits', 'skipped')
            ctx.fail('water.bucket_credit', legacy_id, f'用户 {uid} 未映射')
            continue
        product_id = _as_int(row.get('product_id'))
        product = ctx.product(product_id)
        if product_id > 0 and product is None:
            ctx.bump('credits', 'skipped')
            ctx.fail('water.bucket_credit', legacy_id, f'商品 {product_id} 未映射')
            continue
        credit, created = BucketCredit.objects.update_or_create(
            user=user, product=product,
            defaults={
                'credit_total': _as_int(row.get('credit_total')),
                'credit_used': _as_int(row.get('credit_used')),
            },
        )
        ctx.bump('credits', 'created' if created else 'updated')
        ctx.bind(ENTITY_CREDIT, legacy_id, credit.pk)


def _import_debts(ctx, rows):
    for row in rows:
        legacy_id = row.get('id')
        uid = row.get('uid')
        user = ctx.user(uid)
        if user is None:
            ctx.bump('debts', 'skipped')
            ctx.fail('water.bucket_debt', legacy_id, f'用户 {uid} 未映射')
            continue
        product_id = _as_int(row.get('product_id'))
        product = ctx.product(product_id)
        if product_id > 0 and product is None:
            ctx.bump('debts', 'skipped')
            ctx.fail('water.bucket_debt', legacy_id, f'商品 {product_id} 未映射')
            continue
        store = ctx.store(row.get('store_id'))
        if _as_int(row.get('store_id')) > 0 and store is None:
            ctx.fail('water.bucket_debt', legacy_id,
                     f"门店 {row.get('store_id')} 未映射，按空门店导入")
        defaults = {
            'user': user,
            'order_id': _as_int(row.get('order_id')),
            'delivery_man_id': _as_int(row.get('delivery_man_id')),
            'store': store,
            'product': product,
            'delivery_buckets': _as_int(row.get('delivery_buckets')),
            'deposit_count': _as_int(row.get('deposit_count')),
            'debt_buckets': _as_int(row.get('debt_buckets')),
            'unit_price': _as_decimal(row.get('unit_price'), '30'),
            'debt_amount': _as_decimal(row.get('debt_amount')),
            'status': _as_int(row.get('status')),
            'paid_time': _as_dt(row.get('paid_time')),
            'remark': str(row.get('remark') or '')[:255],
        }
        mapping = LegacyIdMap.objects.filter(
            entity=ENTITY_DEBT, legacy_id=str(legacy_id),
        ).first()
        debt = BucketDebt.objects.filter(pk=mapping.target_id).first() if mapping else None
        if debt is None:
            debt = BucketDebt.objects.create(**defaults)
            ctx.bump('debts', 'created')
        else:
            for key, value in defaults.items():
                setattr(debt, key, value)
            debt.save()
            ctx.bump('debts', 'updated')
        ctx.bind(ENTITY_DEBT, legacy_id, debt.pk)
        payload = {}
        if row.get('create_time'):
            payload['created_at'] = _as_dt(row.get('create_time'))
        if row.get('update_time'):
            payload['updated_at'] = _as_dt(row.get('update_time'))
        if payload:
            BucketDebt.objects.filter(pk=debt.pk).update(**payload)


def _import_product_configs(ctx, rows):
    for row in rows:
        legacy_id = row.get('id')
        product_id = _as_int(row.get('product_id'))
        product = ctx.product(product_id)
        if product is None:
            ctx.bump('product_configs', 'skipped')
            ctx.fail('water.product_config', legacy_id, f'商品 {product_id} 未映射')
            continue
        config, created = WaterProductConfig.objects.update_or_create(
            product=product,
            defaults={
                'buy_count': _as_int(row.get('buy_count')),
                'give_buckets': _as_int(row.get('give_buckets')),
                'total_buckets': _as_int(row.get('total_buckets')),
                'expire_days': _as_int(row.get('expire_days'), 365),
                'sort': _as_int(row.get('sort')),
                'status': bool(_as_int(row.get('status'), 1)),
            },
        )
        ctx.bump('product_configs', 'created' if created else 'updated')
        ctx.bind(ENTITY_PRODUCT_CONFIG, legacy_id, config.pk)


def _seed_maps(ctx):
    for legacy_id, target_id in ctx.user_map.items():
        if User.objects.filter(pk=target_id).exists():
            ctx.bind(ENTITY_USER, legacy_id, target_id)
        else:
            ctx.fail('user_map', legacy_id, f'目标用户 {target_id} 不存在')
    for legacy_id, target_id in ctx.product_map.items():
        if Product.objects.filter(pk=target_id).exists():
            ctx.bind('products.product', legacy_id, target_id)
        else:
            ctx.fail('product_map', legacy_id, f'目标商品 {target_id} 不存在')
    from store.models import Store
    for legacy_id, target_id in ctx.store_map.items():
        if Store.objects.filter(pk=target_id).exists():
            ctx.bind('store.store', legacy_id, target_id)
        else:
            ctx.fail('store_map', legacy_id, f'目标门店 {target_id} 不存在')


def import_water_ledgers(dump_path, *, user_map=None, product_map=None,
                         store_map=None, strict=False, dry_run=False):
    """导入四本账；dry_run 在事务内执行后回滚，不落任何数据。"""
    ctx = ImportContext(
        user_map=user_map, product_map=product_map, store_map=store_map,
        strict=strict, dry_run=dry_run,
    )
    data, _ = load_dump(dump_path, TABLES)
    with transaction.atomic():
        _seed_maps(ctx)
        _import_accounts(ctx, data.get('eb_water_ticket_account', []))
        _import_ticket_logs(ctx, data.get('eb_water_ticket_log', []))
        _import_deposits(ctx, data.get('eb_water_bucket_deposit', []))
        _import_deposit_logs(ctx, data.get('eb_water_deposit_log', []))
        _import_credits(ctx, data.get('eb_water_bucket_credit', []))
        _import_debts(ctx, data.get('eb_water_bucket_debt', []))
        _import_product_configs(ctx, data.get('eb_water_product_config', []))
        if dry_run:
            transaction.set_rollback(True)
    return {
        'dry_run': dry_run,
        'stats': dict(ctx.stats),
        'errors': ctx.errors,
        'discrepancies': ctx.discrepancies,
    }


def _resolve_mapped_account(legacy_id, ctx=None):
    if ctx and str(legacy_id) in ctx._accounts:
        return ctx._accounts[str(legacy_id)]
    mapping = LegacyIdMap.objects.filter(
        entity=ENTITY_ACCOUNT, legacy_id=str(legacy_id),
    ).first()
    return TicketAccount.objects.filter(pk=mapping.target_id).first() if mapping else None


def verify_water_ledgers(dump_path=None, *, user_map=None, product_map=None):
    """对账：本库四本账自洽 + 可选与旧 dump 逐账户核对。"""
    report = {
        'errors': [], 'warnings': [],
        'accounts_checked': 0, 'deposits_checked': 0,
        'credits_checked': 0, 'debts_checked': 0,
    }

    for account in TicketAccount.objects.select_related('user', 'product').all():
        report['accounts_checked'] += 1
        if account.remaining_buckets != account.total_buckets - account.used_buckets:
            report['errors'].append({
                'scope': 'account', 'id': account.pk,
                'reason': 'remaining != total - used',
            })
        logs = account.logs.order_by('created_at', 'id')
        previous_after = None
        running = 0
        for log in logs:
            if log.before_buckets + log.change_buckets != log.after_buckets:
                report['errors'].append({
                    'scope': 'ticket_log', 'id': log.pk,
                    'reason': 'before + change != after',
                })
            if previous_after is not None and log.before_buckets != previous_after:
                report['warnings'].append({
                    'scope': 'ticket_log', 'id': log.pk,
                    'reason': 'before 与上一条 after 不连续',
                })
            previous_after = log.after_buckets
            running += log.change_buckets
        if logs and running != account.remaining_buckets:
            report['warnings'].append({
                'scope': 'account', 'id': account.pk,
                'reason': f'流水累计 {running} != 账户剩余 {account.remaining_buckets}',
            })

    deposit_totals = defaultdict(int)
    for log in DepositLog.objects.all():
        report['deposits_checked'] += 1
        signed_ok = (
            log.type in (DepositLogType.PAY, DepositLogType.ADD) and log.bucket_count >= 0
        ) or (log.type == DepositLogType.REFUND and log.bucket_count <= 0) or (
            log.type == DepositLogType.ADJUST
        )
        if not signed_ok:
            report['errors'].append({
                'scope': 'deposit_log', 'id': log.pk,
                'reason': f'类型 {log.type} 与桶数符号 {log.bucket_count} 不一致',
            })
        deposit_totals[log.user_id] += log.bucket_count
    for user_id, outstanding in deposit_totals.items():
        if outstanding < 0:
            report['errors'].append({
                'scope': 'deposit_user', 'id': user_id,
                'reason': f'押金净桶数为负：{outstanding}',
            })

    for credit in BucketCredit.objects.all():
        report['credits_checked'] += 1
        if credit.credit_total < 0 or credit.credit_used < 0:
            report['errors'].append({
                'scope': 'bucket_credit', 'id': credit.pk, 'reason': '信用额度为负',
            })
        elif credit.credit_used > credit.credit_total:
            report['warnings'].append({
                'scope': 'bucket_credit', 'id': credit.pk,
                'reason': f'已占用 {credit.credit_used} 超过总额 {credit.credit_total}',
            })

    for debt in BucketDebt.objects.all():
        report['debts_checked'] += 1
        if debt.debt_buckets * debt.unit_price != debt.debt_amount:
            report['warnings'].append({
                'scope': 'bucket_debt', 'id': debt.pk,
                'reason': f'{debt.debt_buckets}×{debt.unit_price} != {debt.debt_amount}',
            })
        if debt.status == DebtStatus.PAID and debt.paid_time is None:
            report['warnings'].append({
                'scope': 'bucket_debt', 'id': debt.pk, 'reason': '已补缴但缺少补缴时间',
            })

    if dump_path:
        _verify_legacy_dump(report, dump_path, user_map=user_map, product_map=product_map)
    return report


def _verify_legacy_dump(report, dump_path, *, user_map=None, product_map=None):
    ctx = ImportContext(user_map=user_map, product_map=product_map)
    data, _ = load_dump(dump_path, TABLES)

    for row in data.get('eb_water_ticket_account', []):
        legacy_id = row.get('id')
        target = _resolve_mapped_account(legacy_id, ctx)
        if target is None:
            report['errors'].append({
                'scope': 'legacy_account', 'id': legacy_id,
                'reason': '目标账户不存在，未迁移',
            })
            continue
        expected = {
            'total_buckets': _as_int(row.get('total_buckets')),
            'used_buckets': _as_int(row.get('used_buckets')),
            'remaining_buckets': _as_int(row.get('remaining_buckets')),
        }
        for field, value in expected.items():
            actual = getattr(target, field)
            if field == 'total_buckets' and actual == (
                _as_int(row.get('used_buckets')) + _as_int(row.get('remaining_buckets'))
            ):
                continue
            if actual != value:
                report['warnings'].append({
                    'scope': 'legacy_account', 'id': legacy_id,
                    'reason': f'{field} 旧库 {value} / 新库 {actual}',
                })
        expected_logs = sum(
            1 for log in data.get('eb_water_ticket_log', [])
            if _as_int(log.get('ticket_account_id')) == _as_int(legacy_id)
        )
        actual_logs = TicketLog.objects.filter(
            account=target, source_type=LEGACY_SOURCE,
        ).count()
        if expected_logs != actual_logs:
            report['errors'].append({
                'scope': 'legacy_account', 'id': legacy_id,
                'reason': f'流水数旧库 {expected_logs} / 新库 {actual_logs}',
            })

    for row in data.get('eb_water_bucket_deposit', []):
        legacy_id = row.get('id')
        mapped = LegacyIdMap.objects.filter(
            entity=ENTITY_DEPOSIT, legacy_id=str(legacy_id),
        ).first()
        target = BucketDeposit.objects.filter(pk=mapped.target_id).first() if mapped else None
        if target is None:
            report['errors'].append({
                'scope': 'legacy_deposit', 'id': legacy_id, 'reason': '押金记录未迁移',
            })
            continue
        for field, value in (
            ('deposit_count', _as_int(row.get('deposit_count'))),
            ('paid_amount', _as_decimal(row.get('paid_amount'))),
            ('status', _as_int(row.get('status'))),
        ):
            if getattr(target, field) != value:
                report['warnings'].append({
                    'scope': 'legacy_deposit', 'id': legacy_id,
                    'reason': f'{field} 旧库 {value} / 新库 {getattr(target, field)}',
                })

    for row in data.get('eb_water_deposit_log', []):
        legacy_id = row.get('id')
        mapped = LegacyIdMap.objects.filter(
            entity=ENTITY_DEPOSIT_LOG, legacy_id=str(legacy_id),
        ).first()
        target = DepositLog.objects.filter(pk=mapped.target_id).first() if mapped else None
        if target is None:
            report['errors'].append({
                'scope': 'legacy_deposit_log', 'id': legacy_id, 'reason': '押金流水未迁移',
            })
            continue
        for field, value in (
            ('type', _as_int(row.get('type'))),
            ('bucket_count', _as_int(row.get('bucket_count'))),
            ('amount', _as_decimal(row.get('amount'))),
        ):
            if getattr(target, field) != value:
                report['warnings'].append({
                    'scope': 'legacy_deposit_log', 'id': legacy_id,
                    'reason': f'{field} 旧库 {value} / 新库 {getattr(target, field)}',
                })

    for row in data.get('eb_water_bucket_credit', []):
        legacy_id = row.get('id')
        user = ctx.user(row.get('uid'))
        product = ctx.product(row.get('product_id'))
        target = BucketCredit.objects.filter(user=user, product=product).first() if user else None
        if target is None:
            report['errors'].append({
                'scope': 'legacy_credit', 'id': legacy_id, 'reason': '信用池未迁移',
            })
            continue
        for field, value in (
            ('credit_total', _as_int(row.get('credit_total'))),
            ('credit_used', _as_int(row.get('credit_used'))),
        ):
            if getattr(target, field) != value:
                report['warnings'].append({
                    'scope': 'legacy_credit', 'id': legacy_id,
                    'reason': f'{field} 旧库 {value} / 新库 {getattr(target, field)}',
                })

    for row in data.get('eb_water_bucket_debt', []):
        legacy_id = row.get('id')
        mapped = LegacyIdMap.objects.filter(
            entity=ENTITY_DEBT, legacy_id=str(legacy_id),
        ).first()
        target = BucketDebt.objects.filter(pk=mapped.target_id).first() if mapped else None
        if target is None:
            report['errors'].append({
                'scope': 'legacy_debt', 'id': legacy_id, 'reason': '欠桶记录未迁移',
            })
            continue
        for field, value in (
            ('debt_buckets', _as_int(row.get('debt_buckets'))),
            ('debt_amount', _as_decimal(row.get('debt_amount'))),
            ('status', _as_int(row.get('status'))),
        ):
            if getattr(target, field) != value:
                report['warnings'].append({
                    'scope': 'legacy_debt', 'id': legacy_id,
                    'reason': f'{field} 旧库 {value} / 新库 {getattr(target, field)}',
                })
