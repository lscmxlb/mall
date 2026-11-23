"""资产服务（M4-3）：卡片/交付/注册、折旧计提与处置。"""
import calendar
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction
from django.utils import timezone

from core.services import next_number
from roles.data_scope import scope_kwargs

from .models import (
    Asset,
    AssetDelivery,
    AssetGroup,
    AssetRegistration,
    AssetRetirement,
    DepreciationLine,
    DepreciationRun,
)

MONEY = Decimal('0.01')
ZERO = Decimal('0.00')


def _money(value):
    return Decimal(value or 0).quantize(MONEY, rounding=ROUND_HALF_UP)


def _parse_period(period):
    period = (period or '').strip()
    try:
        parsed = datetime.strptime(period, '%Y%m')
    except ValueError:
        raise ValueError('计提期间格式应为 YYYYMM')
    if parsed.year < 2000 or parsed.month < 1:
        raise ValueError('计提期间不合法')
    return parsed.year, parsed.month


def period_end_date(period):
    year, month = _parse_period(period)
    return date(year, month, calendar.monthrange(year, month)[1])


# ---------------------------------------------------------------------------
# 分组 / 资产
# ---------------------------------------------------------------------------

@transaction.atomic
def create_group(*, code, name, method=AssetGroup.Method.STRAIGHT_LINE,
                 useful_life_months=60, salvage_rate=0, note='', operator=None):
    code = (code or '').strip().upper()
    name = (name or '').strip()
    if not code:
        raise ValueError('分组编码不能为空')
    if not name:
        raise ValueError('分组名称不能为空')
    if AssetGroup.objects.filter(code=code).exists():
        raise ValueError('分组编码已存在')
    if method not in AssetGroup.Method.values:
        raise ValueError('折旧方法不合法')
    if int(useful_life_months or 0) <= 0:
        raise ValueError('使用月数必须大于 0')
    rate = Decimal(salvage_rate or 0)
    if rate < 0 or rate > 1:
        raise ValueError('残值率应在 0~1 之间')
    return AssetGroup.objects.create(
        code=code, name=name[:100], method=method,
        useful_life_months=int(useful_life_months), salvage_rate=rate,
        note=(note or '')[:300],
    )


@transaction.atomic
def update_group(group, **fields):
    group = AssetGroup.objects.select_for_update().get(pk=group.pk)
    if 'name' in fields:
        name = (fields['name'] or '').strip()
        if not name:
            raise ValueError('分组名称不能为空')
        group.name = name[:100]
    if 'method' in fields:
        if fields['method'] not in AssetGroup.Method.values:
            raise ValueError('折旧方法不合法')
        group.method = fields['method']
    if 'useful_life_months' in fields:
        if int(fields['useful_life_months'] or 0) <= 0:
            raise ValueError('使用月数必须大于 0')
        group.useful_life_months = int(fields['useful_life_months'])
    if 'salvage_rate' in fields:
        rate = Decimal(fields['salvage_rate'] or 0)
        if rate < 0 or rate > 1:
            raise ValueError('残值率应在 0~1 之间')
        group.salvage_rate = rate
    if 'note' in fields:
        group.note = (fields['note'] or '')[:300]
    if 'is_active' in fields:
        group.is_active = bool(fields['is_active'])
    group.save()
    return group


@transaction.atomic
def delete_group(group):
    if group.assets.exists():
        raise ValueError('分组下存在资产，不能删除')
    group.delete()


@transaction.atomic
def create_asset(*, name, cost, group=None, product=None, method=None,
                 acquisition_date=None, in_service_date=None, salvage_value=None,
                 useful_life_months=None, total_units=0, note='', operator=None,
                 activate=False):
    name = (name or '').strip()
    if not name:
        raise ValueError('资产名称不能为空')
    cost = _money(cost)
    if cost <= 0:
        raise ValueError('资产原值必须大于 0')
    if group is not None:
        method = method or group.method
        useful_life_months = useful_life_months or group.useful_life_months
        if salvage_value is None:
            salvage_value = (cost * Decimal(group.salvage_rate or 0)).quantize(MONEY)
    method = method or AssetGroup.Method.STRAIGHT_LINE
    if method not in AssetGroup.Method.values:
        raise ValueError('折旧方法不合法')
    useful_life_months = int(useful_life_months or 60)
    if useful_life_months <= 0:
        raise ValueError('使用月数必须大于 0')
    salvage_value = _money(salvage_value or 0)
    if salvage_value < 0 or salvage_value >= cost:
        raise ValueError('残值应大于等于 0 且小于原值')
    total_units = Decimal(total_units or 0)
    if method == AssetGroup.Method.UNITS and total_units <= 0:
        raise ValueError('工作量法资产必须填写预计总工作量')
    asset = Asset.objects.create(
        code=next_number('asset'), name=name[:150], group=group, product=product,
        method=method, acquisition_date=acquisition_date,
        in_service_date=in_service_date or timezone.localdate(),
        cost=cost, salvage_value=salvage_value,
        useful_life_months=useful_life_months, total_units=total_units,
        status=Asset.Status.IN_SERVICE if activate else Asset.Status.DRAFT,
        note=(note or '')[:300], created_by=operator,
        **scope_kwargs(Asset, operator),
    )
    return asset


@transaction.atomic
def update_asset(asset, **fields):
    asset = Asset.objects.select_for_update().get(pk=asset.pk)
    if asset.status == Asset.Status.RETIRED:
        raise ValueError('已处置资产不能编辑')
    for field in ('name', 'method', 'acquisition_date', 'in_service_date',
                  'note', 'group', 'product'):
        if field in fields:
            setattr(asset, field, fields[field])
    if 'name' in fields and not (fields['name'] or '').strip():
        raise ValueError('资产名称不能为空')
    if 'cost' in fields:
        cost = _money(fields['cost'])
        if cost <= 0:
            raise ValueError('资产原值必须大于 0')
        asset.cost = cost
    if 'salvage_value' in fields:
        salvage = _money(fields['salvage_value'])
        if salvage < 0 or salvage >= asset.cost:
            raise ValueError('残值应大于等于 0 且小于原值')
        asset.salvage_value = salvage
    if 'useful_life_months' in fields:
        if int(fields['useful_life_months'] or 0) <= 0:
            raise ValueError('使用月数必须大于 0')
        asset.useful_life_months = int(fields['useful_life_months'])
    if 'total_units' in fields:
        asset.total_units = Decimal(fields['total_units'] or 0)
    if asset.method not in AssetGroup.Method.values:
        raise ValueError('折旧方法不合法')
    asset.save()
    return asset


@transaction.atomic
def activate_asset(asset):
    asset = Asset.objects.select_for_update().get(pk=asset.pk)
    if asset.status != Asset.Status.DRAFT:
        raise ValueError('仅草稿资产可以启用')
    asset.status = Asset.Status.IN_SERVICE
    asset.in_service_date = asset.in_service_date or timezone.localdate()
    asset.save(update_fields=['status', 'in_service_date', 'updated_at'])
    return asset


@transaction.atomic
def delete_asset(asset):
    asset = Asset.objects.select_for_update().get(pk=asset.pk)
    if asset.status != Asset.Status.DRAFT:
        raise ValueError('仅在用前（草稿）资产可以删除')
    if asset.deliveries.exists() or asset.depreciation_lines.exists():
        raise ValueError('资产已有领用或折旧记录，不能删除')
    asset.delete()


# ---------------------------------------------------------------------------
# 领用 / 注册
# ---------------------------------------------------------------------------

@transaction.atomic
def deliver_asset(asset, *, employee, delivery_date=None, expected_return_date=None,
                  department=None, note=''):
    asset = Asset.objects.select_for_update().get(pk=asset.pk)
    if asset.status != Asset.Status.IN_SERVICE:
        raise ValueError('仅在用资产可以领用')
    if employee is None:
        raise ValueError('领用人不能为空')
    if asset.deliveries.filter(status=AssetDelivery.Status.DELIVERED).exists():
        raise ValueError('资产已领用未归还')
    return AssetDelivery.objects.create(
        code=next_number('asset_delivery'), asset=asset, employee=employee,
        department=department, delivery_date=delivery_date or timezone.localdate(),
        expected_return_date=expected_return_date, note=(note or '')[:300],
    )


@transaction.atomic
def return_asset(delivery, returned_at=None):
    delivery = AssetDelivery.objects.select_for_update().get(pk=delivery.pk)
    if delivery.status != AssetDelivery.Status.DELIVERED:
        raise ValueError('该领用单已归还')
    delivery.status = AssetDelivery.Status.RETURNED
    delivery.returned_at = returned_at or timezone.localdate()
    delivery.save(update_fields=['status', 'returned_at', 'updated_at'])
    return delivery


@transaction.atomic
def add_registration(asset, *, registration_no, registration_date=None,
                     expiry_date=None, provider='', note=''):
    registration_no = (registration_no or '').strip()
    if not registration_no:
        raise ValueError('注册/保修编号不能为空')
    if AssetRegistration.objects.filter(
        asset=asset, registration_no=registration_no,
    ).exists():
        raise ValueError('该资产已存在相同注册编号')
    return AssetRegistration.objects.create(
        asset=asset, registration_no=registration_no[:80],
        registration_date=registration_date or timezone.localdate(),
        expiry_date=expiry_date, provider=(provider or '')[:100],
        note=(note or '')[:300],
    )


# ---------------------------------------------------------------------------
# 折旧
# ---------------------------------------------------------------------------

def _depreciation_amount(asset, units=None):
    """本期折旧额：直线/工作量/双倍余额递减/年数总和，末期封顶到可折旧余额。"""
    base = asset.depreciable_base
    accumulated = Decimal(asset.accumulated_depreciation or 0)
    remaining = base - accumulated
    if remaining <= 0:
        return ZERO
    life = asset.useful_life_months or 0
    if asset.method == AssetGroup.Method.UNITS:
        if units is None:
            return ZERO
        amount = (asset.unit_depreciation * Decimal(units)).quantize(MONEY)
    elif asset.method == AssetGroup.Method.DOUBLE_DECLINING:
        if not life:
            return ZERO
        months_left = life - (asset.depreciated_months or 0)
        if months_left <= 0:
            return ZERO
        cost = Decimal(asset.cost or 0)
        salvage = Decimal(asset.salvage_value or 0)
        # 双倍余额递减按年初账面净值计提；最后两年改为直线法，保证到期折至残值。
        net_book_value = max(cost - accumulated, salvage)
        if months_left <= 24:
            amount = (net_book_value - salvage) / Decimal(months_left)
        else:
            amount = net_book_value * Decimal('2') / Decimal(life)
    elif asset.method == AssetGroup.Method.SUM_OF_YEARS:
        if not life:
            return ZERO
        elapsed = asset.depreciated_months or 0
        if elapsed >= life:
            return ZERO
        # 年数总和法：年折旧额 = 可折旧基数 × 尚可使用年数 / 年数总和，月摊 12 个月。
        years = max(1, (life + 11) // 12)
        year_index = min(elapsed // 12, years - 1)
        remaining_years = years - year_index
        sum_years = Decimal(years * (years + 1)) / Decimal('2')
        annual = base * Decimal(remaining_years) / sum_years
        year_start = year_index * 12
        months_in_year = max(1, min(12, life - year_start))
        amount = annual / Decimal(months_in_year)
    else:
        amount = asset.monthly_depreciation
    return min(amount, remaining).quantize(MONEY)


def preview_depreciation(period, *, units_by_asset=None):
    """返回本期可计提资产预览（不落库、不更新累计）。"""
    _parse_period(period)
    units_by_asset = units_by_asset or {}
    rows = []
    total = ZERO
    existing_asset_ids = DepreciationLine.objects.filter(
        run__period=period,
    ).exclude(run__doc_status='VO').values_list('asset_id', flat=True)
    assets = Asset.objects.filter(
        status=Asset.Status.IN_SERVICE,
    ).exclude(last_depreciation_period__gte=period).exclude(
        pk__in=existing_asset_ids,
    ).order_by('id')
    for asset in assets:
        units = units_by_asset.get(asset.pk) or units_by_asset.get(str(asset.pk))
        amount = _depreciation_amount(asset, units)
        if amount <= 0:
            continue
        before = _money(asset.accumulated_depreciation)
        rows.append({
            'asset_id': asset.pk, 'asset_code': asset.code, 'asset_name': asset.name,
            'method': asset.method, 'method_display': asset.get_method_display(),
            'units': str(units or 0), 'amount': str(amount),
            'accumulated_before': str(before),
            'accumulated_after': str(before + amount),
        })
        total += amount
    return {'period': period, 'rows': rows, 'total_amount': str(total.quantize(MONEY))}


def create_depreciation_run(period, *, doc_date=None, units_by_asset=None,
                            operator=None, note=''):
    _parse_period(period)
    units_by_asset = units_by_asset or {}
    if DepreciationRun.objects.filter(period=period).exclude(doc_status='VO').exists():
        raise ValueError(f'期间 {period} 已存在折旧计提单')
    assets = Asset.objects.filter(
        status=Asset.Status.IN_SERVICE,
    ).exclude(last_depreciation_period__gte=period).order_by('id')
    run = DepreciationRun.objects.create(
        code=next_number('asset_depreciation'), period=period,
        doc_date=doc_date or period_end_date(period),
        created_by=operator, **scope_kwargs(DepreciationRun, operator),
    )
    total = ZERO
    count = 0
    for asset in assets:
        units = units_by_asset.get(asset.pk) or units_by_asset.get(str(asset.pk))
        amount = _depreciation_amount(asset, units)
        if amount <= 0:
            continue
        before = _money(asset.accumulated_depreciation)
        after = before + amount
        DepreciationLine.objects.create(
            run=run, asset=asset, method=asset.method,
            units=Decimal(units or 0), amount=amount,
            accumulated_before=before, accumulated_after=after,
        )
        total += amount
        count += 1
    if count == 0:
        run.delete()
        raise ValueError(f'期间 {period} 无可计提资产')
    run.total_amount = total.quantize(MONEY)
    run.line_count = count
    run.save(update_fields=['total_amount', 'line_count', 'updated_at'])
    return run


def run_monthly_depreciation(period, *, doc_date=None, units_by_asset=None,
                             operator=None):
    """Celery/命令行入口：生成并直接完成计提单（幂等：已完成的直接返回）。"""
    from common_doc.doc_status import DocAction
    from common_doc.engine import apply_action

    existing = DepreciationRun.objects.filter(period=period).first()
    if existing is not None and existing.doc_status == 'CO':
        return existing
    if existing is not None and existing.doc_status in ('VO', 'RE'):
        existing.delete()
    run = existing or create_depreciation_run(
        period, doc_date=doc_date, units_by_asset=units_by_asset, operator=operator,
    )
    return apply_action(run, DocAction.COMPLETE, operator=operator)


@transaction.atomic
def complete_depreciation_run(run, operator=None):
    from common_doc.doc_status import DocAction
    from common_doc.engine import apply_action

    return apply_action(run, DocAction.COMPLETE, operator=operator)


@transaction.atomic
def void_depreciation_run(run, operator=None):
    from common_doc.doc_status import DocAction
    from common_doc.engine import apply_action

    return apply_action(run, DocAction.VOID, operator=operator)


def delete_depreciation_run(run):
    if run.doc_status != 'DR':
        raise ValueError('仅草稿计提单可以删除')
    run.delete()


# ---------------------------------------------------------------------------
# 处置
# ---------------------------------------------------------------------------

@transaction.atomic
def create_retirement(asset, *, proceeds=0, doc_date=None, reason='', operator=None):
    asset = Asset.objects.select_for_update().get(pk=asset.pk)
    if asset.status != Asset.Status.IN_SERVICE:
        raise ValueError('仅在用资产可以处置')
    proceeds = _money(proceeds)
    if proceeds < 0:
        raise ValueError('处置收入不能为负')
    retired_value = Decimal(asset.accumulated_depreciation or 0)
    gain_loss = (proceeds + retired_value - Decimal(asset.cost or 0)).quantize(MONEY)
    return AssetRetirement.objects.create(
        code=next_number('asset_retirement'), asset=asset,
        doc_date=doc_date or timezone.localdate(), proceeds=proceeds,
        cost_snapshot=_money(asset.cost), accumulated_snapshot=retired_value,
        gain_loss=gain_loss, reason=(reason or '')[:300], created_by=operator,
        **scope_kwargs(AssetRetirement, operator),
    )


@transaction.atomic
def complete_retirement(retirement, operator=None):
    """完成处置：approval_doc_type 命中策略时由引擎转审批中，回调后再过账。"""
    from common_doc.doc_status import DocAction
    from common_doc.engine import apply_action

    return apply_action(retirement, DocAction.COMPLETE, operator=operator)


@transaction.atomic
def void_retirement(retirement, operator=None):
    from common_doc.doc_status import DocAction
    from common_doc.engine import apply_action

    return apply_action(retirement, DocAction.VOID, operator=operator)


def delete_retirement(retirement):
    if retirement.doc_status != 'DR':
        raise ValueError('仅草稿处置单可以删除')
    retirement.delete()
