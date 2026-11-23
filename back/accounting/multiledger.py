"""多账套：复制凭证到税务/管理账套 + 调整分录支撑。

业务单据只入主账套；税务/管理账套的数据来源为：
- 从主账套已过账凭证复制（按准则映射科目，幂等，记录 copied_from）；
- 在目标账套直接录入调整分录（普通 Journal，科目须属于该账套准则）。
"""
from django.db import transaction

from common_doc.doc_status import DocAction, DocStatus, Posted
from common_doc.engine import apply_action
from core.services import next_number

from .models import Account, AcctSchema, Journal, JournalLine


class LedgerError(Exception):
    pass


def map_account(account, schema):
    """把源科目映射到目标账套准则下的科目：编码优先，名称兜底。"""
    if account.standard == schema.standard:
        return account
    mapped = Account.objects.filter(
        standard=schema.standard, code=account.code,
    ).first()
    if mapped is not None:
        return mapped
    return Account.objects.filter(
        standard=schema.standard, name=account.name,
    ).first()


@transaction.atomic
def copy_journal(journal, target_schema, *, operator=None, post=False):
    """复制已过账凭证到目标账套；同源同账套幂等返回已有副本。"""
    if journal.schema_id == target_schema.id:
        raise LedgerError('源凭证与目标账套相同，无需复制')
    if target_schema.purpose == AcctSchema.Purpose.PRIMARY:
        raise LedgerError('目标账套必须是税务或管理账套')
    if not target_schema.is_active:
        raise LedgerError('目标账套未启用')
    if journal.doc_status != DocStatus.COMPLETED or journal.posted != Posted.POSTED:
        raise LedgerError('只有已过账的凭证可以复制')

    existing = Journal.objects.filter(
        copied_from=journal, schema=target_schema,
    ).first()
    if existing is not None:
        return existing, False

    lines = list(journal.lines.select_related('account'))
    mapped_lines = []
    missing = []
    for line in lines:
        account = map_account(line.account, target_schema)
        if account is None:
            missing.append(f'{line.account.code} {line.account.name}')
        else:
            mapped_lines.append((line, account))
    if missing:
        raise LedgerError(
            f'目标账套（{target_schema.get_standard_display()}）缺少对应科目：'
            f'{"、".join(missing[:8])}'
        )

    description = f'[复制自 {journal.doc_no}] {journal.description or ""}'.strip()
    copy = Journal.objects.create(
        doc_no=next_number('journal'),
        doc_date=journal.doc_date,
        period=journal.period,
        schema=target_schema,
        currency=journal.currency,
        conversion_rate=journal.conversion_rate,
        description=description[:300],
        copied_from=journal,
        created_by=operator,
        org=journal.org,
    )
    JournalLine.objects.bulk_create([
        JournalLine(
            journal=copy,
            line_no=index + 1,
            account=account,
            description=line.description,
            debit=line.debit,
            credit=line.credit,
            partner=line.partner,
            product=line.product,
            org=line.org,
        )
        for index, (line, account) in enumerate(mapped_lines)
    ])
    if post:
        apply_action(copy, DocAction.COMPLETE, operator=operator)
        copy.refresh_from_db()
    return copy, True


def ensure_secondary_schema(name, standard, purpose, currency):
    """创建或更新税务/管理账套（幂等，供种子/测试使用）。"""
    if purpose not in (AcctSchema.Purpose.TAX, AcctSchema.Purpose.MANAGEMENT):
        raise LedgerError('purpose 只能是 tax / management')
    schema, _ = AcctSchema.objects.update_or_create(
        name=name,
        defaults={
            'standard': standard,
            'purpose': purpose,
            'currency': currency,
            'is_default': False,
            'is_active': True,
        },
    )
    return schema
