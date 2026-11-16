"""银行账户 / 对账单导入 / 自动匹配 / 手工勾对（spec §5.6）。"""
import csv
import io
import re
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from common_doc.doc_status import DocStatus

from .models import BankStatement, BankStatementLine, Payment


class BankError(ValueError):
    pass


DATE_FORMATS = ('%Y-%m-%d', '%Y/%m/%d', '%Y%m%d', '%Y.%m.%d')
DATE_ALIASES = {'日期', '交易日期', 'date', 'value_date', '交易时间'}
DESCRIPTION_ALIASES = {'摘要', 'description', '用途'}
REFERENCE_ALIASES = {'流水号', 'reference', '交易流水号', '备注'}
DEPOSIT_ALIASES = {'收入', '收入金额', 'deposit', '贷方', 'credit'}
WITHDRAWAL_ALIASES = {'支出', '支出金额', 'withdrawal', '借方', 'debit'}


def _parse_date(value):
    text = str(value or '').strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(text[:10], fmt).date()
        except ValueError:
            continue
    raise BankError(f'无法解析交易日期：{text or "空"}')


def _parse_amount(value, label):
    text = str(value or '').strip().replace(',', '').replace('¥', '')
    if not text:
        return Decimal('0')
    try:
        amount = Decimal(text)
    except InvalidOperation as exc:
        raise BankError(f'{label}金额格式不正确：{text}') from exc
    if amount < 0:
        raise BankError(f'{label}金额不能为负数，请用收/支两列区分方向')
    return amount.quantize(Decimal('0.01'))


def _header_map(row):
    headers = [str(cell or '').strip().lower() for cell in row]
    mapping = {}
    for index, header in enumerate(headers):
        if header in {alias.lower() for alias in DATE_ALIASES}:
            mapping['value_date'] = index
        elif header in {alias.lower() for alias in DESCRIPTION_ALIASES}:
            mapping['description'] = index
        elif header in {alias.lower() for alias in REFERENCE_ALIASES}:
            mapping['reference'] = index
        elif header in {alias.lower() for alias in DEPOSIT_ALIASES}:
            mapping['deposit_amount'] = index
        elif header in {alias.lower() for alias in WITHDRAWAL_ALIASES}:
            mapping['withdrawal_amount'] = index
    return mapping if 'value_date' in mapping else None


def parse_statement_csv(text):
    """解析 CSV：默认列序 日期,摘要,流水号,收入,支出；首行含表头时按表头映射。"""
    if not (text or '').strip():
        raise BankError('CSV 内容为空')
    reader = csv.reader(io.StringIO(text.strip()))
    rows = [row for row in reader if any(str(cell).strip() for cell in row)]
    if not rows:
        raise BankError('CSV 内容为空')

    header = _header_map(rows[0])
    data_rows = rows[1:] if header else rows
    parsed = []
    for index, row in enumerate(data_rows, start=1):
        if header:
            get = lambda key: row[header[key]] if key in header and header[key] < len(row) else ''
            value_date = get('value_date')
            description = get('description')
            reference = get('reference')
            deposit = get('deposit_amount')
            withdrawal = get('withdrawal_amount')
        else:
            if len(row) < 3:
                raise BankError(f'第 {index} 行列数不足（至少 3 列）')
            value_date = row[0]
            description = row[1]
            reference = row[2] if len(row) > 2 else ''
            deposit = row[3] if len(row) > 3 else ''
            withdrawal = row[4] if len(row) > 4 else ''
        parsed.append({
            'value_date': _parse_date(value_date),
            'description': str(description or '').strip()[:300],
            'reference': str(reference or '').strip()[:100],
            'deposit_amount': _parse_amount(deposit, '收入'),
            'withdrawal_amount': _parse_amount(withdrawal, '支出'),
        })
    return parsed


def _ofx_tag(block, tag):
    match = re.search(rf'<{tag}>([^<\r\n]*)', block, re.IGNORECASE)
    return match.group(1).strip() if match else ''


def parse_statement_ofx(text):
    """解析 OFX/OFX SGML 对账单：DTPOSTED/TRNAMT/NAME/MEMO/FITID。

    金额为负记支出、为正记收入；OFX 无摘要时用 MEMO 兜底。
    """
    if not (text or '').strip():
        raise BankError('OFX 内容为空')
    blocks = re.findall(r'<STMTTRN>(.*?)(?:</STMTTRN>|(?=<STMTTRN>))', text,
                        re.IGNORECASE | re.DOTALL)
    if not blocks:
        raise BankError('OFX 中没有交易记录（STMTTRN）')
    parsed = []
    for index, block in enumerate(blocks, start=1):
        posted = _ofx_tag(block, 'DTPOSTED')[:8]
        try:
            value_date = datetime.strptime(posted, '%Y%m%d').date()
        except ValueError as exc:
            raise BankError(f'第 {index} 条 OFX 交易日期无法解析：{posted}') from exc
        amount_text = _ofx_tag(block, 'TRNAMT').replace(',', '')
        try:
            amount = Decimal(amount_text)
        except InvalidOperation as exc:
            raise BankError(f'第 {index} 条 OFX 金额无法解析：{amount_text}') from exc
        if amount == 0:
            continue
        description = _ofx_tag(block, 'NAME') or _ofx_tag(block, 'MEMO')
        parsed.append({
            'value_date': value_date,
            'description': description[:300],
            'reference': _ofx_tag(block, 'FITID')[:100],
            'deposit_amount': amount.quantize(Decimal('0.01')) if amount > 0 else Decimal('0'),
            'withdrawal_amount': (-amount).quantize(Decimal('0.01')) if amount < 0 else Decimal('0'),
        })
    if not parsed:
        raise BankError('OFX 中没有有效的资金交易')
    return parsed


def _normalize_rows(rows):
    normalized = []
    for index, row in enumerate(rows or (), start=1):
        value_date = row.get('value_date')
        if isinstance(value_date, str):
            value_date = _parse_date(value_date)
        if value_date is None:
            raise BankError(f'第 {index} 行缺少交易日期')
        deposit = Decimal(row.get('deposit_amount') or row.get('deposit') or 0)
        withdrawal = Decimal(row.get('withdrawal_amount') or row.get('withdrawal') or 0)
        if deposit < 0 or withdrawal < 0:
            raise BankError(f'第 {index} 行金额不能为负数')
        if not deposit and not withdrawal:
            raise BankError(f'第 {index} 行收入与支出不能同时为空')
        if deposit and withdrawal:
            raise BankError(f'第 {index} 行收入与支出只能填写一项')
        normalized.append({
            'value_date': value_date,
            'description': str(row.get('description') or '')[:300],
            'reference': str(row.get('reference') or '')[:100],
            'deposit_amount': deposit.quantize(Decimal('0.01')),
            'withdrawal_amount': withdrawal.quantize(Decimal('0.01')),
        })
    return normalized


@transaction.atomic
def import_bank_statement(*, bank_account, statement_no, statement_date, begin_balance=0,
                          end_balance=0, rows=None, csv_text='', ofx_text='', operator=None, note=''):
    if BankStatement.objects.filter(statement_no=statement_no).exists():
        raise BankError(f'对账单号 {statement_no} 已存在')
    if rows:
        parsed = _normalize_rows(rows)
    elif (ofx_text or '').strip():
        parsed = parse_statement_ofx(ofx_text)
    else:
        parsed = parse_statement_csv(csv_text)
    if not parsed:
        raise BankError('对账单没有明细行')

    statement = BankStatement.objects.create(
        statement_no=statement_no,
        bank_account=bank_account,
        statement_date=statement_date,
        begin_balance=Decimal(begin_balance or 0),
        end_balance=Decimal(end_balance or 0),
        note=note or '',
        imported_by=operator,
    )
    BankStatementLine.objects.bulk_create([
        BankStatementLine(statement=statement, line_no=index, **row)
        for index, row in enumerate(parsed, start=1)
    ])
    statement.refresh_status()
    return statement


def _match_candidates(line, statement, window_days=7):
    direction = line.direction
    amount = line.deposit_amount or line.withdrawal_amount
    start = line.value_date - timedelta(days=window_days)
    end = line.value_date + timedelta(days=window_days)
    return (
        Payment.objects.filter(
            direction=direction,
            method=Payment.Method.BANK,
            doc_status=DocStatus.COMPLETED,
            amount=amount,
            doc_date__range=(start, end),
            statement_lines__isnull=True,
        )
        .filter(Q(bank_account=statement.bank_account) | Q(bank_account__isnull=True))
        .select_related('partner', 'bank_account')
        .order_by('doc_date', 'id')
    )


def _ensure_payment_account(payment, statement):
    """匹配归属：未指定银行账户的收付款挂到对账单账户上，保证账面余额可对账。"""
    account = statement.bank_account
    if payment.currency_id and payment.currency_id != account.currency_id:
        raise BankError('收付款币种与银行账户币种不一致')
    if payment.bank_account_id:
        if payment.bank_account_id != account.pk:
            raise BankError('收付款账户与对账单账户不一致')
        return payment

    from accounting.models import SchemaDefaultAccount
    from accounting.services import AccountingError, resolve_account

    try:
        posted = resolve_account(payment.schema, SchemaDefaultAccount.Key.BANK)
    except AccountingError as exc:
        raise BankError('收付款未指定银行账户，且无法确定过账的银行存款科目') from exc
    if posted.pk != account.gl_account_id:
        raise BankError(
            '该收付款未指定银行账户，过账科目与对账单账户不一致，'
            '请先补充银行账户并重新过账后再匹配'
        )
    payment.bank_account = account
    payment.save(update_fields=['bank_account', 'updated_at'])
    return payment


def _assign(line, payment):
    line.payment = payment
    line.match_status = BankStatementLine.MatchStatus.MATCHED
    line.matched_at = timezone.now()
    line.save(update_fields=['payment', 'match_status', 'matched_at'])


@transaction.atomic
def auto_match_statement(statement, window_days=7):
    """按方向+金额+日期窗口自动匹配收付款；返回匹配与剩余未匹配数。"""
    statement = BankStatement.objects.select_for_update().get(pk=statement.pk)
    matched = 0
    for line in statement.lines.filter(
        match_status=BankStatementLine.MatchStatus.UNMATCHED,
    ).order_by('line_no', 'id'):
        for payment in _match_candidates(line, statement, window_days):
            try:
                _ensure_payment_account(payment, statement)
            except BankError:
                continue
            _assign(line, payment)
            matched += 1
            break
    statement.refresh_status()
    return {
        'matched': matched,
        'unmatched': statement.lines.filter(
            match_status=BankStatementLine.MatchStatus.UNMATCHED,
        ).count(),
        'status': statement.status,
    }


@transaction.atomic
def match_statement_line(line, payment, operator=None):
    """手工勾对：方向、金额、账户须一致，流水不可重复匹配。"""
    line = BankStatementLine.objects.select_for_update().select_related('statement').get(pk=line.pk)
    if line.match_status == BankStatementLine.MatchStatus.MATCHED and line.payment_id == payment.pk:
        return line
    if payment.direction != line.direction:
        raise BankError('收付款方向与对账单收支方向不一致')
    if Decimal(payment.amount) != (line.deposit_amount or line.withdrawal_amount):
        raise BankError('收付款金额与对账单金额不一致')
    if payment.method != Payment.Method.BANK:
        raise BankError('只有银行转账的收付款可以匹配银行对账单')
    if payment.doc_status != DocStatus.COMPLETED:
        raise BankError('只有已完成的收付款可以匹配银行对账单')
    if payment.statement_lines.exclude(pk=line.pk).exists():
        raise BankError('该收付款已匹配其他对账单流水')
    _ensure_payment_account(payment, line.statement)
    _assign(line, payment)
    line.statement.refresh_status()
    return line


@transaction.atomic
def unmatch_statement_line(line):
    line = BankStatementLine.objects.select_for_update().select_related('statement').get(pk=line.pk)
    line.payment = None
    line.match_status = BankStatementLine.MatchStatus.UNMATCHED
    line.matched_at = None
    line.save(update_fields=['payment', 'match_status', 'matched_at'])
    line.statement.refresh_status()
    return line


@transaction.atomic
def ignore_statement_line(line):
    line = BankStatementLine.objects.select_for_update().select_related('statement').get(pk=line.pk)
    line.payment = None
    line.match_status = BankStatementLine.MatchStatus.IGNORED
    line.matched_at = timezone.now()
    line.save(update_fields=['payment', 'match_status', 'matched_at'])
    line.statement.refresh_status()
    return line
