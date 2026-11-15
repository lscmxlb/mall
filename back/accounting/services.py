"""财务会计主数据服务：期间生成/状态流转、账套默认科目解析（spec §5.2）。"""
import calendar
from datetime import date

from django.db import transaction

from .models import Account, AcctSchema, Period, SchemaDefaultAccount


class AccountingError(Exception):
    pass


def ensure_year_periods(year):
    """生成某年 12 个会计期间（幂等），返回新建列表。"""
    if not isinstance(year, int) or year < 1900 or year > 9999:
        raise AccountingError('会计年度不合法')
    created = []
    for month in range(1, 13):
        last_day = calendar.monthrange(year, month)[1]
        period, is_created = Period.objects.get_or_create(
            year=year,
            period_no=month,
            defaults={
                'start_date': date(year, month, 1),
                'end_date': date(year, month, last_day),
            },
        )
        if is_created:
            created.append(period)
    return created


def period_for_date(business_date):
    """取业务日期所在期间；未建年度期间时自动补建。"""
    if isinstance(business_date, str):
        business_date = date.fromisoformat(business_date)
    period = Period.objects.filter(
        year=business_date.year, period_no=business_date.month,
    ).first()
    if period is None:
        ensure_year_periods(business_date.year)
        period = Period.objects.filter(
            year=business_date.year, period_no=business_date.month,
        ).first()
    if period is None:
        raise AccountingError(f'无法确定 {business_date} 所在会计期间')
    return period


def period_is_open(business_date, doc_type=''):
    period = period_for_date(business_date)
    if not period.is_open_for(doc_type):
        raise AccountingError(f'会计期间 {period} 已关闭，禁止过账')
    return period


@transaction.atomic
def close_period(period):
    if period.status == Period.Status.PERMANENTLY_CLOSED:
        raise AccountingError('期间已永久关闭')
    if period.status == Period.Status.CLOSED:
        raise AccountingError('期间已关闭')
    period.status = Period.Status.CLOSED
    period.save(update_fields=['status', 'updated_at'])
    return period


@transaction.atomic
def reopen_period(period):
    if period.status == Period.Status.PERMANENTLY_CLOSED:
        raise AccountingError('期间已永久关闭，不能重开')
    if period.status == Period.Status.OPEN:
        raise AccountingError('期间已是开放状态')
    period.status = Period.Status.OPEN
    period.save(update_fields=['status', 'updated_at'])
    return period


@transaction.atomic
def permanently_close_period(period):
    if period.status == Period.Status.PERMANENTLY_CLOSED:
        raise AccountingError('期间已永久关闭')
    period.status = Period.Status.PERMANENTLY_CLOSED
    period.save(update_fields=['status', 'updated_at'])
    return period


def default_schema():
    """取主账套；无主账套时退回首个启用账套。"""
    schema = AcctSchema.objects.filter(is_active=True, is_default=True).first()
    if schema is not None:
        return schema
    schema = AcctSchema.objects.filter(is_active=True).order_by('id').first()
    if schema is None:
        raise AccountingError('未配置启用的会计方案')
    return schema


def resolve_account(schema, key):
    """解析账套默认科目，供过账引擎使用；缺失/汇总/停用均报错。"""
    mapping = SchemaDefaultAccount.objects.select_related('account').filter(
        schema=schema, key=key,
    ).first()
    if mapping is None:
        raise AccountingError(f'会计方案「{schema.name}」缺少默认科目：{key}')
    account = mapping.account
    if account.is_summary:
        raise AccountingError(f'默认科目 {account.code} 是汇总科目，不能用于过账')
    if not account.is_active:
        raise AccountingError(f'默认科目 {account.code} 未启用')
    return account


def schema_default_map(schema):
    return {
        row.key: row.account
        for row in SchemaDefaultAccount.objects.select_related('account').filter(schema=schema)
    }


def account_tree(queryset=None):
    """把科目列表组装成树（按 code 排序，父在前）。"""
    rows = list(queryset if queryset is not None else Account.objects.all())
    by_id = {}
    roots = []
    for row in rows:
        node = {
            'id': row.id,
            'code': row.code,
            'name': row.name,
            'account_type': row.account_type,
            'account_type_display': row.get_account_type_display(),
            'direction': row.direction,
            'is_summary': row.is_summary,
            'is_active': row.is_active,
            'parent_id': row.parent_id,
            'children': [],
        }
        by_id[row.id] = node
    for row in rows:
        node = by_id[row.id]
        parent = by_id.get(row.parent_id)
        if parent is None:
            roots.append(node)
        else:
            parent['children'].append(node)
    return roots
