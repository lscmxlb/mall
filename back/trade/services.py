"""M6-1 大宗交易 T1 服务层：合同状态机、价格解析、付款节点、定金与授信。

合同生命周期（BULK_TRADE_SPEC §4）：
draft → pending_approval → active → executing → completed → closed，terminated 为例外终态。
审批沿用 workflow 注册回调；complete/close/void 走 common_doc.engine.apply_action。
"""
import calendar
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from django.db import transaction
from django.utils import timezone

from common_doc.doc_status import DocAction, DocStatus
from common_doc.engine import apply_action
from common_doc.uom import convert_quantity, convert_to_base
from core.services import next_number
from partners.models import BusinessPartner
from products.models import Sku
from roles.data_scope import scope_kwargs
from workflow.services import cancel_pending_approvals, request_approval

from .models import (
    DELIVERY_DOC_STATUS,
    STATUS_DOC_STATUS,
    TRANSPORT_DOC_STATUS,
    Auction,
    AuctionBid,
    AuctionDeposit,
    AuctionLot,
    AuctionResult,
    CreditLimit,
    CustomerPriceAgreement,
    DeliveryOrder,
    DeliveryPlan,
    Deposit,
    Driver,
    FreightSettlement,
    PriceAdjustment,
    PriceAdjustmentLine,
    PriceIndex,
    PriceLock,
    PriceQuote,
    QualityInspection,
    QualityStandard,
    Settlement,
    SettlementLine,
    TradeContract,
    TradeContractLine,
    TradePaymentNode,
    TransportOrder,
    Vehicle,
    WeighbridgeDevice,
    WeighTicket,
)

MONEY = Decimal('0.0001')
PRICE = Decimal('0.000001')
PERCENT = Decimal('0.0001')


def dec(value, default='0'):
    if value is None or value == '':
        return Decimal(default)
    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError(f'非法数值：{value!r}')


def q_money(value):
    return dec(value).quantize(MONEY, rounding=ROUND_HALF_UP)


def q_price(value):
    return dec(value).quantize(PRICE, rounding=ROUND_HALF_UP)


def q_qty(value):
    return dec(value).quantize(MONEY, rounding=ROUND_HALF_UP)


# ---------------------------------------------------------------------------
# 合同
# ---------------------------------------------------------------------------

def _line_uom(line, contract):
    return line.get('uom') or line.get('uom_id') or contract.uom


def _normalize_lines(contract, rows):
    """把请求行转成模型可写入的数据，并按物料基本单位折算数量。"""
    if not rows:
        raise ValueError('合同至少需要一行明细')
    prepared = []
    for seq, row in enumerate(rows, start=1):
        sku = row.get('sku')
        if sku is None:
            raise ValueError(f'第 {seq} 行缺少物料')
        qty = dec(row.get('qty'))
        if qty <= 0:
            raise ValueError(f'第 {seq} 行数量必须大于 0')
        uom = _line_uom(row, contract)
        if uom is None:
            raise ValueError(f'第 {seq} 行缺少计量单位')
        fixed_price = dec(row.get('fixed_price'))
        if fixed_price < 0:
            raise ValueError(f'第 {seq} 行固定价不能为负')
        qty_base = q_qty(convert_to_base(qty, uom, sku.product))
        prepared.append({
            'line_no': row.get('line_no') or seq,
            'sku': sku,
            'qty': q_qty(qty),
            'uom': uom,
            'qty_base': qty_base,
            'pricing_mode': row.get('pricing_mode') or '',
            'price_index': row.get('price_index'),
            'premium': dec(row.get('premium')),
            'fixed_price': q_price(fixed_price),
            'quality_standard': row.get('quality_standard') or '',
            'delivery_period': row.get('delivery_period') or '',
            'tolerance_pct': row.get('tolerance_pct'),
            'min_order_qty': row.get('min_order_qty'),
            'order_multiple': row.get('order_multiple'),
        })
    line_nos = [row['line_no'] for row in prepared]
    if len(set(line_nos)) != len(line_nos):
        raise ValueError('合同行号不能重复')
    return prepared


def effective_value(line, attr, contract):
    """行级覆盖：行上显式设置了定价模式即视为覆盖，否则继承合同。"""
    if getattr(line, 'pricing_mode', ''):
        value = getattr(line, attr)
        return value if value is not None else getattr(contract, attr)
    if attr == 'premium' and line.premium is not None and line.premium != 0:
        return line.premium
    value = getattr(line, attr, None)
    if value in (None, '', 0) and attr in ('premium', 'price_index'):
        return getattr(contract, attr)
    return value if value not in (None, '') else getattr(contract, attr)


def effective_mode(line, contract):
    return line.pricing_mode or contract.pricing_mode


def agreement_price(partner, sku, on_date, qty, currency):
    """客户协议价：有效期覆盖、起订量满足，按生效日取最新一条。"""
    row = (
        CustomerPriceAgreement.objects
        .filter(
            partner=partner, sku=sku, currency=currency, is_active=True,
            valid_from__lte=on_date,
        )
        .filter(min_qty__lte=qty)
        .filter(models_q(valid_to=None) | models_q(valid_to__gte=on_date))
        .order_by('-valid_from', '-id')
        .first()
    )
    return row.price if row is not None else None


def models_q(**kwargs):
    from django.db.models import Q

    return Q(**kwargs)


def _estimated_price(contract, line):
    mode = effective_mode(line, contract)
    if mode != TradeContract.PricingMode.FIXED:
        return Decimal('0')
    price = dec(line.fixed_price)
    if price <= 0:
        price = agreement_price(
            contract.partner, line.sku, contract.sign_date, line.qty, contract.currency,
        ) or Decimal('0')
    return q_price(price)


@transaction.atomic
def recalc_contract_amount(contract, save=True):
    total = Decimal('0')
    lines = list(contract.lines.all())
    for line in lines:
        price = _estimated_price(contract, line)
        line.amount = q_money(line.qty * price)
        if save:
            line.save(update_fields=['amount', 'updated_at'])
        total += line.amount
    if save:
        contract.total_amount = q_money(total)
        if contract.total_qty == 0:
            contract.total_qty = q_qty(sum((line.qty for line in lines), Decimal('0')))
        contract.save(update_fields=['total_amount', 'total_qty', 'updated_at'])
    return q_money(total)


def _validate_contract_scalars(contract):
    if contract.partner.type not in ('customer', 'both'):
        raise ValueError('合同客户必须是客户或既供又客类型')
    if contract.tolerance_pct is not None and not (0 <= contract.tolerance_pct <= 100):
        raise ValueError('溢短装比例须在 0–100 之间')
    if contract.total_qty is not None and contract.total_qty < 0:
        raise ValueError('合同总量不能为负')
    if contract.valid_from and contract.valid_to and contract.valid_to < contract.valid_from:
        raise ValueError('失效日期不能早于生效日期')
    if contract.pricing_mode == TradeContract.PricingMode.FLOATING and contract.price_index is None:
        raise ValueError('浮动价合同必须指定基准价指数')


def validate_contract_for_activation(contract):
    lines = list(contract.lines.all())
    if not lines:
        raise ValueError('合同至少需要一行明细')
    if contract.total_qty <= 0:
        raise ValueError('合同总量必须大于 0')
    mode = contract.pricing_mode
    for line in lines:
        line_mode = effective_mode(line, contract)
        if line_mode == TradeContract.PricingMode.FLOATING:
            index = effective_value(line, 'price_index', contract)
            if index is None:
                raise ValueError(f'行 {line.line_no} 为浮动价但未指定基准价指数')
        if line_mode == TradeContract.PricingMode.FIXED:
            if _estimated_price(contract, line) <= 0:
                raise ValueError(f'行 {line.line_no} 未定价，请填写固定价或配置客户协议价')
        if line_mode == TradeContract.PricingMode.LOCKED:
            if not PriceLock.objects.filter(contract=contract).filter(
                models_q(contract_line=line) | models_q(contract_line__isnull=True),
            ).exists():
                raise ValueError(f'行 {line.line_no} 为锁价但尚无锁价记录')
    if contract.deposit_required and contract.deposit_amount <= 0:
        if not contract.deposits.exists():
            raise ValueError('需缴定金的合同必须填写定金金额或录入定金')
    _validate_contract_scalars(contract)


@transaction.atomic
def create_contract(*, partner, contract_type, sign_date, currency, uom, lines,
                    valid_from=None, valid_to=None, total_qty=None, tolerance_pct=0,
                    min_order_qty=0, order_multiple=0, pricing_mode='fixed',
                    price_index=None, premium=0, payment_term=None,
                    deposit_required=False, deposit_amount=0, delivery_mode='road',
                    freight_bearer='buyer', load_place='', unload_place='',
                    quality_standard='', owner=None, note='', conversion_rate=1,
                    operator=None):
    contract = TradeContract(
        doc_no=next_number('trade_contract'),
        partner=partner,
        contract_type=contract_type,
        sign_date=sign_date,
        valid_from=valid_from,
        valid_to=valid_to,
        currency=currency,
        conversion_rate=conversion_rate,
        uom=uom,
        total_qty=dec(total_qty),
        tolerance_pct=dec(tolerance_pct),
        min_order_qty=dec(min_order_qty),
        order_multiple=dec(order_multiple),
        pricing_mode=pricing_mode,
        price_index=price_index,
        premium=dec(premium),
        payment_term=payment_term,
        deposit_required=deposit_required,
        deposit_amount=dec(deposit_amount),
        delivery_mode=delivery_mode,
        freight_bearer=freight_bearer,
        load_place=load_place,
        unload_place=unload_place,
        quality_standard=quality_standard,
        status=TradeContract.Status.DRAFT,
        doc_status=DocStatus.DRAFTED,
        owner=owner,
        note=note,
        created_by=operator,
        **scope_kwargs(TradeContract, operator),
    )
    _validate_contract_scalars(contract)
    contract.save()

    rows = _normalize_lines(contract, lines)
    for row in rows:
        TradeContractLine.objects.create(contract=contract, **row)
    if contract.total_qty == 0:
        contract.total_qty = q_qty(sum((row['qty'] for row in rows), Decimal('0')))
        contract.save(update_fields=['total_qty', 'updated_at'])
    recalc_contract_amount(contract)
    return contract


@transaction.atomic
def update_contract(contract, *, lines=None, **fields):
    locked = TradeContract.objects.select_for_update().get(pk=contract.pk)
    if not locked.is_editable:
        raise ValueError('只有草稿合同可以编辑')
    for name, value in fields.items():
        if value is not None and hasattr(locked, name):
            setattr(locked, name, value)
    _validate_contract_scalars(locked)
    locked.save()
    if lines is not None:
        rows = _normalize_lines(locked, lines)
        locked.lines.all().delete()
        for row in rows:
            TradeContractLine.objects.create(contract=locked, **row)
        locked.total_qty = q_qty(sum((row['qty'] for row in rows), Decimal('0')))
        locked.save(update_fields=['total_qty', 'updated_at'])
    recalc_contract_amount(locked)
    return locked


@transaction.atomic
def delete_contract(contract):
    locked = TradeContract.objects.select_for_update().get(pk=contract.pk)
    if not locked.is_editable:
        raise ValueError('只有草稿合同可以删除')
    from workflow.services import purge_approvals

    purge_approvals(locked)
    locked.delete()


# ---------------------------------------------------------------------------
# 授信
# ---------------------------------------------------------------------------

def credit_usage(partner, currency, exclude_pk=None):
    qs = TradeContract.objects.filter(
        partner=partner, currency=currency,
        status__in=[TradeContract.Status.ACTIVE, TradeContract.Status.EXECUTING],
    )
    if exclude_pk:
        qs = qs.exclude(pk=exclude_pk)
    total = qs.aggregate(models_sum('total_amount'))['total_amount__sum']
    return q_money(total or 0)


def models_sum(field):
    from django.db.models import Sum

    return Sum(field)


@transaction.atomic
def sync_credit_usage(partner, currency, operator=None):
    limit = CreditLimit.objects.select_for_update().filter(
        partner=partner, currency=currency,
    ).first()
    if limit is None:
        return None
    limit.used_amount = credit_usage(partner, currency)
    if operator is not None:
        limit.updated_by = operator
    limit.save(update_fields=['used_amount', 'updated_by', 'updated_at'])
    return limit


def check_credit(contract):
    limit = CreditLimit.objects.filter(
        partner=contract.partner, currency=contract.currency,
        status=CreditLimit.Status.ACTIVE,
    ).first()
    if limit is None:
        return
    used = credit_usage(contract.partner, contract.currency, exclude_pk=contract.pk)
    if used + contract.total_amount > limit.limit_amount:
        raise ValueError(
            f'授信额度不足：额度 {limit.limit_amount}，已用 {used}，'
            f'本合同 {contract.total_amount}'
        )


@transaction.atomic
def set_credit_limit(partner, currency, limit_amount, status='active', operator=None):
    limit, _ = CreditLimit.objects.update_or_create(
        partner=partner, currency=currency,
        defaults={
            'limit_amount': q_money(limit_amount),
            'status': status,
            'updated_by': operator,
            **scope_kwargs(CreditLimit, operator),
        },
    )
    limit.used_amount = credit_usage(partner, currency)
    limit.save(update_fields=['used_amount', 'updated_at'])
    return limit


# ---------------------------------------------------------------------------
# 审批与状态机
# ---------------------------------------------------------------------------

def _activate(contract, operator=None):
    check_credit(contract)
    contract.status = TradeContract.Status.ACTIVE
    contract.doc_status = STATUS_DOC_STATUS[TradeContract.Status.ACTIVE]
    contract.activated_at = contract.activated_at or timezone.now()
    contract.save(update_fields=['status', 'doc_status', 'activated_at', 'updated_at'])
    sync_credit_usage(contract.partner, contract.currency, operator=operator)
    return contract


@transaction.atomic
def submit_contract(contract, operator=None):
    locked = TradeContract.objects.select_for_update().get(pk=contract.pk)
    if locked.status != TradeContract.Status.DRAFT:
        raise ValueError('只有草稿合同可以提交审批')
    validate_contract_for_activation(locked)
    locked.status = TradeContract.Status.PENDING_APPROVAL
    locked.doc_status = STATUS_DOC_STATUS[TradeContract.Status.PENDING_APPROVAL]
    locked.save(update_fields=['status', 'doc_status', 'updated_at'])

    record = request_approval(
        'trade_contract', locked, operator=operator, ctx=locked.approval_context(),
    )
    if record is None:
        _activate(locked, operator)
    elif record.status == 'approved':
        # 全自动审批流：回调可能已把合同置为生效，按库内最新状态返回。
        locked.refresh_from_db()
        if locked.status == TradeContract.Status.PENDING_APPROVAL:
            _activate(locked, operator)
    return TradeContract.objects.get(pk=locked.pk)


def on_contract_approval(action, record, operator=None):
    """workflow 审批终态回调：通过 → 生效；驳回 → 退回草稿可改。"""
    obj = record.content_object
    if not isinstance(obj, TradeContract):
        return
    if obj.status != TradeContract.Status.PENDING_APPROVAL:
        return
    if action == 'approved':
        _activate(obj, operator)
        return
    if action == 'rejected':
        obj.status = TradeContract.Status.DRAFT
        obj.doc_status = DocStatus.DRAFTED
        obj.save(update_fields=['status', 'doc_status', 'updated_at'])


def apply_contract_action(contract, action, operator=None):
    """activate / execute / complete / close / terminate。"""
    action = (action or '').strip()
    fresh = TradeContract.objects.get(pk=contract.pk)
    if action == 'activate':
        if fresh.status != TradeContract.Status.PENDING_APPROVAL:
            raise ValueError('只有审批中的合同可以手动生效')
        with transaction.atomic():
            _activate(fresh, operator)
        return TradeContract.objects.get(pk=fresh.pk)
    if action == 'execute':
        if fresh.status != TradeContract.Status.ACTIVE:
            raise ValueError('只有已生效合同可以进入执行中')
        fresh.status = TradeContract.Status.EXECUTING
        fresh.save(update_fields=['status', 'updated_at'])
        return fresh
    if action == 'complete':
        if fresh.status not in (TradeContract.Status.ACTIVE, TradeContract.Status.EXECUTING):
            raise ValueError('只有已生效或执行中的合同可以完成')
        apply_action(fresh, DocAction.COMPLETE, operator=operator)
        sync_credit_usage(fresh.partner, fresh.currency, operator=operator)
        return TradeContract.objects.get(pk=fresh.pk)
    if action == 'close':
        if fresh.status != TradeContract.Status.COMPLETED:
            raise ValueError('只有已完成合同可以关闭')
        apply_action(fresh, DocAction.CLOSE, operator=operator)
        return TradeContract.objects.get(pk=fresh.pk)
    if action == 'terminate':
        if fresh.status not in (
            TradeContract.Status.DRAFT, TradeContract.Status.PENDING_APPROVAL,
            TradeContract.Status.ACTIVE, TradeContract.Status.EXECUTING,
        ):
            raise ValueError('当前状态不能终止合同')
        with transaction.atomic():
            cancel_pending_approvals(fresh, operator=operator)
            apply_action(fresh, DocAction.VOID, operator=operator)
            fresh.refresh_from_db()
            if fresh.status != TradeContract.Status.TERMINATED:
                fresh.status = TradeContract.Status.TERMINATED
                fresh.save(update_fields=['status', 'updated_at'])
            sync_credit_usage(fresh.partner, fresh.currency, operator=operator)
        return TradeContract.objects.get(pk=fresh.pk)
    raise ValueError(f'未知合同动作：{action}')


# ---------------------------------------------------------------------------
# 价格：指数、行情、锁价、解析
# ---------------------------------------------------------------------------

def upsert_quote(index, quote_date, price, status='confirmed', source_ref='', operator=None):
    price = dec(price)
    if price < 0:
        raise ValueError('指数价格不能为负')
    if status not in PriceQuote.Status.values:
        raise ValueError('行情状态非法')
    quote, _ = PriceQuote.objects.update_or_create(
        index=index, quote_date=quote_date,
        defaults={
            'price': q_price(price), 'status': status, 'source_ref': source_ref,
            'created_by': operator,
        },
    )
    return quote


def sample_average(index, start_date, end_date):
    """采样窗口均价（仅已确认行情）。返回 (均价, 样本数)。"""
    if start_date > end_date:
        raise ValueError('采样开始日期不能晚于结束日期')
    quotes = list(
        PriceQuote.objects.filter(
            index=index, status=PriceQuote.Status.CONFIRMED,
            quote_date__gte=start_date, quote_date__lte=end_date,
        ).values_list('price', flat=True)
    )
    if not quotes:
        raise ValueError(
            f'指数「{index.code}」在 {start_date}~{end_date} 无已确认行情'
        )
    avg = sum(quotes, Decimal('0')) / Decimal(len(quotes))
    return q_price(avg), len(quotes)


def lock_price(contract, lock_price, lock_date, contract_line=None, reason='', operator=None):
    if contract.status not in (
        TradeContract.Status.DRAFT, TradeContract.Status.PENDING_APPROVAL,
        TradeContract.Status.ACTIVE, TradeContract.Status.EXECUTING,
    ):
        raise ValueError('只有未完成的合同可以锁价')
    value = dec(lock_price)
    if value < 0:
        raise ValueError('锁定价不能为负')
    row, _ = PriceLock.objects.update_or_create(
        contract=contract, contract_line=contract_line, lock_date=lock_date,
        defaults={'lock_price': q_price(value), 'locked_by': operator, 'reason': reason},
    )
    return row


def _lock_price_for(contract, line, as_of):
    qs = PriceLock.objects.filter(contract=contract, lock_date__lte=as_of)
    line_lock = qs.filter(contract_line=line).order_by('-lock_date', '-id').first()
    if line_lock is not None:
        return line_lock
    return qs.filter(contract_line__isnull=True).order_by('-lock_date', '-id').first()


def resolve_line_price(contract, line, *, as_of=None, window_start=None,
                       window_end=None, provisional_price=None):
    """按定价模式算行单价。返回 dict(mode/unit_price/is_final/basis/quote_count)。"""
    as_of = as_of or timezone.localdate()
    mode = effective_mode(line, contract)
    if mode == TradeContract.PricingMode.FIXED:
        price = dec(line.fixed_price)
        if price <= 0:
            price = agreement_price(
                contract.partner, line.sku, contract.sign_date, line.qty, contract.currency,
            ) or Decimal('0')
        if price <= 0:
            raise ValueError(f'行 {line.line_no} 未定价')
        return {
            'mode': mode, 'unit_price': q_price(price), 'is_final': True,
            'basis': 'fixed_price', 'quote_count': 0,
        }
    if mode == TradeContract.PricingMode.FLOATING:
        index = effective_value(line, 'price_index', contract)
        if index is None:
            raise ValueError(f'行 {line.line_no} 缺少基准价指数')
        end = window_end or as_of
        start = window_start or contract.valid_from or (end - timedelta(days=30))
        avg, count = sample_average(index, start, end)
        premium = dec(effective_value(line, 'premium', contract))
        return {
            'mode': mode, 'unit_price': q_price(avg + premium), 'is_final': True,
            'basis': f'average {start}~{end}',
            'quote_count': count, 'index_price': avg, 'premium': q_price(premium),
        }
    if mode == TradeContract.PricingMode.PENDING:
        price = dec(provisional_price) if provisional_price is not None else dec(line.fixed_price)
        if price <= 0:
            raise ValueError(f'行 {line.line_no} 暂定价未填写临时单价')
        return {
            'mode': mode, 'unit_price': q_price(price), 'is_final': False,
            'basis': 'provisional', 'quote_count': 0,
        }
    if mode == TradeContract.PricingMode.LOCKED:
        record = _lock_price_for(contract, line, as_of)
        if record is None:
            raise ValueError(f'行 {line.line_no} 尚未锁价')
        return {
            'mode': mode, 'unit_price': q_price(record.lock_price), 'is_final': True,
            'basis': f'locked {record.lock_date}', 'quote_count': 0,
        }
    raise ValueError(f'未知定价模式：{mode}')


def contract_price_snapshot(contract, **kwargs):
    rows = []
    total = Decimal('0')
    for line in contract.lines.select_related('sku__product', 'price_index').all():
        info = resolve_line_price(contract, line, **kwargs)
        amount = q_money(line.qty * info['unit_price'])
        total += amount
        rows.append({
            'line_id': line.id, 'line_no': line.line_no,
            'sku_code': getattr(line.sku, 'code', ''),
            'product_name': getattr(line.sku.product, 'title', ''),
            'qty': str(line.qty), **{
                k: str(v) if isinstance(v, Decimal) else v for k, v in info.items()
            },
            'amount': str(amount),
        })
    return {'lines': rows, 'total_amount': str(q_money(total))}


# ---------------------------------------------------------------------------
# 付款节点
# ---------------------------------------------------------------------------

def _gen_due_date(contract, trigger, due_days):
    base = contract.sign_date
    if trigger == TradePaymentNode.Trigger.MONTHLY and contract.valid_from:
        base = contract.valid_from
    return base + timedelta(days=int(due_days or 0))


@transaction.atomic
def set_payment_nodes(contract, rows, operator=None):
    locked = TradeContract.objects.select_for_update().get(pk=contract.pk)
    if locked.status not in (
        TradeContract.Status.DRAFT, TradeContract.Status.ACTIVE,
        TradeContract.Status.EXECUTING,
    ):
        raise ValueError('当前合同状态不能维护付款节点')
    if locked.payment_nodes.filter(status=TradePaymentNode.Status.PAID).exists():
        raise ValueError('已有已收款的付款节点，不能整体重排')
    rows = rows or []
    ratio_sum = Decimal('0')
    prepared = []
    for seq, row in enumerate(rows, start=1):
        trigger = row.get('trigger') or TradePaymentNode.Trigger.SIGN
        if trigger not in TradePaymentNode.Trigger.values:
            raise ValueError(f'第 {seq} 期触发节点非法')
        ratio = dec(row.get('ratio'))
        if ratio < 0 or ratio > 100:
            raise ValueError(f'第 {seq} 期比例须在 0–100 之间')
        amount = dec(row.get('amount'))
        if amount < 0:
            raise ValueError(f'第 {seq} 期金额不能为负')
        if amount == 0 and ratio > 0:
            amount = q_money(locked.total_amount * ratio / Decimal('100'))
        due_days = int(row.get('due_days') or 0)
        due_date = row.get('due_date') or _gen_due_date(locked, trigger, due_days)
        ratio_sum += ratio
        prepared.append({
            'seq': seq, 'trigger': trigger, 'ratio': ratio, 'amount': amount,
            'due_days': due_days, 'due_date': due_date, 'note': row.get('note') or '',
        })
    if ratio_sum > 100:
        raise ValueError(f'付款节点比例合计不能超过 100%（当前 {ratio_sum}）')
    locked.payment_nodes.all().delete()
    nodes = [
        TradePaymentNode.objects.create(contract=locked, **row) for row in prepared
    ]
    return nodes


@transaction.atomic
def create_payment_node(contract, *, trigger, ratio=0, amount=0, due_days=0,
                        due_date=None, note=''):
    ratio = dec(ratio)
    if ratio < 0 or ratio > 100:
        raise ValueError('比例须在 0–100 之间')
    if trigger not in TradePaymentNode.Trigger.values:
        raise ValueError('触发节点非法')
    if ratio == 0 and dec(amount) <= 0:
        raise ValueError('比例与金额不能同时为空')
    existing = contract.payment_nodes.all()
    total_ratio = sum((node.ratio for node in existing), Decimal('0'))
    if total_ratio + ratio > 100:
        raise ValueError('付款节点比例合计不能超过 100%')
    seq = (existing.order_by('-seq').values_list('seq', flat=True).first() or 0) + 1
    value = dec(amount) or q_money(contract.total_amount * ratio / Decimal('100'))
    return TradePaymentNode.objects.create(
        contract=contract, seq=seq, trigger=trigger, ratio=ratio, amount=value,
        due_days=int(due_days or 0),
        due_date=due_date or _gen_due_date(contract, trigger, due_days),
        note=note,
    )


def payment_node_action(node, action):
    action = (action or '').strip()
    if action == 'pay':
        if node.status != TradePaymentNode.Status.PENDING:
            raise ValueError('只有待收节点可以确认收款')
        node.status = TradePaymentNode.Status.PAID
        node.paid_at = timezone.now()
    elif action == 'waive':
        if node.status != TradePaymentNode.Status.PENDING:
            raise ValueError('只有待收节点可以免除')
        node.status = TradePaymentNode.Status.WAIVED
    else:
        raise ValueError(f'未知付款节点动作：{action}')
    node.save(update_fields=['status', 'paid_at', 'updated_at'])
    return node


# ---------------------------------------------------------------------------
# 定金
# ---------------------------------------------------------------------------

@transaction.atomic
def create_deposit(contract, *, amount, direction='receive', due_date=None, note=''):
    value = dec(amount)
    if value <= 0:
        raise ValueError('定金金额必须大于 0')
    if direction not in Deposit.Direction.values:
        raise ValueError('定金方向非法')
    return Deposit.objects.create(
        contract=contract, direction=direction, amount=q_money(value),
        due_date=due_date, note=note,
    )


def deposit_action(deposit, action):
    action = (action or '').strip()
    now = timezone.now()
    if action == 'receive':
        if deposit.status != Deposit.Status.PENDING:
            raise ValueError('只有待收付定金可以确认')
        deposit.status = Deposit.Status.RECEIVED
        deposit.received_at = now
    elif action == 'apply':
        if deposit.status != Deposit.Status.RECEIVED:
            raise ValueError('只有已收付定金可以转货款')
        deposit.status = Deposit.Status.APPLIED
        deposit.applied_at = now
    elif action == 'refund':
        if deposit.status != Deposit.Status.RECEIVED:
            raise ValueError('只有已收付定金可以退还')
        deposit.status = Deposit.Status.REFUNDED
        deposit.refunded_at = now
    elif action == 'waive':
        if deposit.status != Deposit.Status.PENDING:
            raise ValueError('只有待收付定金可以免除')
        deposit.status = Deposit.Status.WAIVED
    else:
        raise ValueError(f'未知定金动作：{action}')
    deposit.save(update_fields=[
        'status', 'received_at', 'applied_at', 'refunded_at', 'updated_at',
    ])
    return deposit

# ===========================================================================
# M6-2 T2：提货计划 / 提货单 / 派车 / 过磅（BULK_TRADE_SPEC §3.3–§3.4）
# ===========================================================================

DELIVERY_OPEN_STATUSES = (
    DeliveryOrder.Status.PLANNED,
    DeliveryOrder.Status.DISPATCHED,
    DeliveryOrder.Status.WEIGHING_IN,
    DeliveryOrder.Status.LOADING,
    DeliveryOrder.Status.WEIGHING_OUT,
)

TRANSPORT_ACTIVE_STATUSES = (
    TransportOrder.Status.DISPATCHED,
    TransportOrder.Status.LOADED,
    TransportOrder.Status.IN_TRANSIT,
)


def contract_total_qty_base(contract):
    """合同总量（基本单位）：按行 qty_base 汇总，无行时回退合同总量。"""
    total = sum((line.qty_base for line in contract.lines.all()), Decimal('0'))
    return q_qty(total if total > 0 else contract.total_qty)


def contract_tolerance_pct(contract):
    return dec(contract.tolerance_pct)


def _contract_line_for_sku(contract, sku):
    return contract.lines.filter(sku=sku).first()


def _delivery_constraints(contract, sku):
    """提货单数量约束：行级覆盖优先，否则取合同级。"""
    line = _contract_line_for_sku(contract, sku)
    if line is not None and line.pricing_mode:
        tolerance = (dec(line.tolerance_pct) if line.tolerance_pct is not None
                     else dec(contract.tolerance_pct))
        min_qty = (dec(line.min_order_qty) if line.min_order_qty is not None
                   else dec(contract.min_order_qty))
        multiple = (dec(line.order_multiple) if line.order_multiple is not None
                    else dec(contract.order_multiple))
        return tolerance, min_qty, multiple
    return dec(contract.tolerance_pct), dec(contract.min_order_qty), dec(contract.order_multiple)


def delivery_committed_base(contract, exclude_pk=None):
    from django.db.models import Sum

    qs = DeliveryOrder.objects.filter(contract=contract).exclude(
        status=DeliveryOrder.Status.CANCELLED,
    )
    if exclude_pk:
        qs = qs.exclude(pk=exclude_pk)
    total = qs.aggregate(total=Sum('planned_qty_base'))['total']
    return q_qty(total or 0)


def _validate_delivery_window(contract, sku, planned_qty_base, exclude_pk=None):
    tolerance, min_qty, multiple = _delivery_constraints(contract, sku)
    if min_qty > 0 and planned_qty_base < min_qty:
        raise ValueError(f'提货量不能低于最小提货量 {min_qty}')
    if multiple > 0 and planned_qty_base % multiple != 0:
        raise ValueError(f'提货量必须是 {multiple} 的整数倍')
    limit = contract_total_qty_base(contract) * (Decimal('1') + tolerance / Decimal('100'))
    committed = delivery_committed_base(contract, exclude_pk=exclude_pk)
    if committed + planned_qty_base > limit:
        raise ValueError(
            f'提货总量超出合同允许范围：合同 {contract_total_qty_base(contract)}'
            f'（溢短装 {tolerance}%），已安排 {committed}，本次 {planned_qty_base}'
        )


# ---------------------------------------------------------------------------
# 提货计划
# ---------------------------------------------------------------------------

def plan_committed_qty(contract, exclude_pk=None):
    from django.db.models import Sum

    qs = contract.delivery_plans.exclude(status=DeliveryPlan.Status.CANCELLED)
    if exclude_pk:
        qs = qs.exclude(pk=exclude_pk)
    total = qs.aggregate(total=Sum('planned_qty'))['total']
    return q_qty(total or 0)


def _ensure_contract_executable(contract):
    if contract.status not in (TradeContract.Status.ACTIVE, TradeContract.Status.EXECUTING):
        raise ValueError('只有已生效/执行中的合同可以安排提货')


@transaction.atomic
def create_delivery_plan(contract, *, period, planned_qty, planned_date, note='',
                         operator=None):
    contract = TradeContract.objects.select_for_update().get(pk=contract.pk)
    _ensure_contract_executable(contract)
    period = (period or '').strip()
    if not period:
        raise ValueError('计划期不能为空')
    qty = q_qty(planned_qty)
    if qty <= 0:
        raise ValueError('计划数量必须大于 0')
    if contract.delivery_plans.filter(period=period).exists():
        raise ValueError(f'合同 {contract.doc_no} 已有计划期 {period}')
    limit = dec(contract.total_qty) * (
        Decimal('1') + dec(contract.tolerance_pct) / Decimal('100')
    )
    if plan_committed_qty(contract) + qty > limit:
        raise ValueError(
            f'计划总量超出合同允许范围：合同 {contract.total_qty}，'
            f'已计划 {plan_committed_qty(contract)}，本次 {qty}'
        )
    return DeliveryPlan.objects.create(
        contract=contract, period=period, planned_qty=qty,
        planned_date=planned_date, note=note,
        created_by=operator, **scope_kwargs(DeliveryPlan, operator),
    )


@transaction.atomic
def update_delivery_plan(plan, *, period=None, planned_qty=None, planned_date=None,
                         note=None):
    plan = DeliveryPlan.objects.select_for_update().get(pk=plan.pk)
    if plan.status != DeliveryPlan.Status.PLANNED:
        raise ValueError('只有已计划状态可以编辑提货计划')
    if period is not None:
        period = (period or '').strip()
        if not period:
            raise ValueError('计划期不能为空')
        if plan.contract.delivery_plans.exclude(pk=plan.pk).filter(period=period).exists():
            raise ValueError(f'合同已有计划期 {period}')
        plan.period = period
    if planned_qty is not None:
        qty = q_qty(planned_qty)
        if qty <= 0:
            raise ValueError('计划数量必须大于 0')
        limit = dec(plan.contract.total_qty) * (
            Decimal('1') + dec(plan.contract.tolerance_pct) / Decimal('100')
        )
        committed = plan_committed_qty(plan.contract, exclude_pk=plan.pk)
        if committed + qty > limit:
            raise ValueError(f'计划总量超出合同允许范围（本次 {qty}）')
        plan.planned_qty = qty
    if planned_date is not None:
        plan.planned_date = planned_date
    if note is not None:
        plan.note = note
    plan.save()
    return plan


def confirm_delivery_plan(plan):
    if plan.status != DeliveryPlan.Status.PLANNED:
        raise ValueError('只有已计划状态可以确认')
    plan.status = DeliveryPlan.Status.CONFIRMED
    plan.save(update_fields=['status', 'updated_at'])
    return plan


def cancel_delivery_plan(plan):
    if plan.status == DeliveryPlan.Status.COMPLETED:
        raise ValueError('已完成的提货计划不能取消')
    if plan.status == DeliveryPlan.Status.CANCELLED:
        raise ValueError('提货计划已取消')
    if plan.delivery_orders.exclude(
        status=DeliveryOrder.Status.CANCELLED,
    ).exists():
        raise ValueError('计划下已有提货单，不能取消')
    plan.status = DeliveryPlan.Status.CANCELLED
    plan.save(update_fields=['status', 'updated_at'])
    return plan


def delete_delivery_plan(plan):
    if plan.status != DeliveryPlan.Status.PLANNED and plan.delivery_orders.exists():
        raise ValueError('计划已确认或已有提货单，不能删除')
    plan.delete()


# ---------------------------------------------------------------------------
# 提货单
# ---------------------------------------------------------------------------

def _delivery_qs():
    return DeliveryOrder.objects.select_related(
        'contract', 'plan', 'partner', 'warehouse', 'sku__product', 'uom', 'created_by',
    )


@transaction.atomic
def create_delivery_order(contract, *, sku, warehouse, planned_qty, uom=None,
                          plan=None, doc_date=None, transport_mode=None,
                          load_place='', unload_place='', note='', operator=None):
    contract = TradeContract.objects.select_for_update().get(pk=contract.pk)
    _ensure_contract_executable(contract)
    line = _contract_line_for_sku(contract, sku)
    if line is None:
        raise ValueError(f'物料 {sku.code} 不在合同 {contract.doc_no} 明细中')
    uom = uom or contract.uom
    qty = q_qty(planned_qty)
    if qty <= 0:
        raise ValueError('计划提货数量必须大于 0')
    qty_base = q_qty(convert_to_base(qty, uom, sku.product))
    _validate_delivery_window(contract, sku, qty_base)
    if plan is not None:
        if plan.contract_id != contract.id:
            raise ValueError('提货计划不属于该合同')
        if plan.status in (DeliveryPlan.Status.COMPLETED, DeliveryPlan.Status.CANCELLED):
            raise ValueError('提货计划已完成或已取消')
    return DeliveryOrder.objects.create(
        doc_no=next_number('trade_delivery'),
        doc_date=doc_date or timezone.localdate(),
        contract=contract, plan=plan, partner=contract.partner,
        warehouse=warehouse, sku=sku, uom=uom,
        planned_qty=qty, planned_qty_base=qty_base,
        transport_mode=transport_mode or contract.delivery_mode,
        load_place=load_place or contract.load_place,
        unload_place=unload_place or contract.unload_place,
        status=DeliveryOrder.Status.PLANNED,
        doc_status=DocStatus.DRAFTED,
        note=note, created_by=operator,
        **scope_kwargs(DeliveryOrder, operator),
    )


@transaction.atomic
def update_delivery_order(order, *, planned_qty=None, uom=None, warehouse=None,
                          plan=None, doc_date=None, transport_mode=None,
                          load_place=None, unload_place=None, note=None):
    order = DeliveryOrder.objects.select_for_update().get(pk=order.pk)
    if not order.is_editable:
        raise ValueError('只有已计划状态的提货单可以编辑')
    contract = order.contract
    uom = uom or order.uom
    qty = q_qty(planned_qty if planned_qty is not None else order.planned_qty)
    if qty <= 0:
        raise ValueError('计划提货数量必须大于 0')
    qty_base = q_qty(convert_to_base(qty, uom, order.sku.product))
    _validate_delivery_window(contract, order.sku, qty_base, exclude_pk=order.pk)
    if plan is not None and plan.contract_id != contract.id:
        raise ValueError('提货计划不属于该合同')
    order.uom = uom
    order.planned_qty = qty
    order.planned_qty_base = qty_base
    if warehouse is not None:
        order.warehouse = warehouse
    if plan is not None:
        order.plan = plan
    if doc_date is not None:
        order.doc_date = doc_date
    if transport_mode is not None:
        order.transport_mode = transport_mode
    if load_place is not None:
        order.load_place = load_place
    if unload_place is not None:
        order.unload_place = unload_place
    if note is not None:
        order.note = note
    order.save()
    return order


def delete_delivery_order(order):
    order = DeliveryOrder.objects.get(pk=order.pk)
    if not order.is_editable:
        raise ValueError('只有已计划状态的提货单可以删除')
    order.delete()


def _mark_contract_executing(contract):
    if contract.status == TradeContract.Status.ACTIVE:
        contract.status = TradeContract.Status.EXECUTING
        contract.save(update_fields=['status', 'updated_at'])


def _mark_plan_executing(order):
    if order.plan and order.plan.status in (
        DeliveryPlan.Status.PLANNED, DeliveryPlan.Status.CONFIRMED,
    ):
        order.plan.status = DeliveryPlan.Status.EXECUTING
        order.plan.save(update_fields=['status', 'updated_at'])


def _maybe_complete_plan(order):
    plan = order.plan
    if plan is None or plan.status == DeliveryPlan.Status.COMPLETED:
        return
    from django.db.models import Sum

    terminal = (
        DeliveryOrder.Status.SIGNED, DeliveryOrder.Status.SETTLED,
        DeliveryOrder.Status.CLOSED,
    )
    signed = plan.delivery_orders.filter(
        status__in=terminal,
    ).aggregate(total=Sum('actual_qty'))['total'] or 0
    # after_complete 在 issue 之后才回写 business status，本次签收单需单独计入。
    if order.status not in terminal and order.doc_status == DocStatus.COMPLETED:
        signed += order.actual_qty or 0
    if dec(signed) >= dec(plan.planned_qty):
        plan.status = DeliveryPlan.Status.COMPLETED
        plan.save(update_fields=['status', 'updated_at'])


@transaction.atomic
def dispatch_delivery_order(order, operator=None):
    order = DeliveryOrder.objects.select_for_update().get(pk=order.pk)
    if order.status != DeliveryOrder.Status.PLANNED:
        raise ValueError('只有已计划状态的提货单可以派车')
    if order.transport_mode != TradeContract.DeliveryMode.PICKUP:
        active = order.transport_orders.filter(
            status__in=TRANSPORT_ACTIVE_STATUSES,
        ).exists()
        if not active:
            raise ValueError('请先创建派车单再派车（客户自提可跳过）')
    order.status = DeliveryOrder.Status.DISPATCHED
    order.doc_status = DELIVERY_DOC_STATUS[DeliveryOrder.Status.DISPATCHED]
    order.dispatched_at = timezone.now()
    order.save(update_fields=['status', 'doc_status', 'dispatched_at', 'updated_at'])
    _mark_contract_executing(order.contract)
    _mark_plan_executing(order)
    return order


def _latest_ticket(order, statuses=(WeighTicket.Status.PENDING,
                                    WeighTicket.Status.WEIGHED_IN)):
    return order.weigh_tickets.filter(status__in=statuses).order_by('-id').first()


def _default_plate(order):
    transport = order.transport_orders.exclude(
        status=TransportOrder.Status.CANCELLED,
    ).select_related('vehicle').order_by('-id').first()
    return transport.vehicle.plate_no if transport is not None else ''


def _set_delivery_weighing_status(order, status):
    order.status = status
    order.doc_status = DELIVERY_DOC_STATUS[status]
    order.save(update_fields=['status', 'doc_status', 'updated_at'])


@transaction.atomic
def ingest_weigh_ticket(order, *, gross_weight=None, tare_weight=None, device=None,
                        plate_no='', ticket_no='', source=WeighTicket.Source.MANUAL,
                        photos=None, note='', operator=None, weighed_at=None):
    """统一磅单入口：手工补录、设备回调、适配器轮询都走这里。

    只给毛重 → weighed_in；毛重+皮重 → weighed_out 并回写提货单实提量。
    """
    order = DeliveryOrder.objects.select_for_update().get(pk=order.pk)
    if order.status not in (
        DeliveryOrder.Status.PLANNED, DeliveryOrder.Status.DISPATCHED,
        DeliveryOrder.Status.WEIGHING_IN, DeliveryOrder.Status.LOADING,
        DeliveryOrder.Status.WEIGHING_OUT,
    ):
        raise ValueError(f'当前状态（{order.get_status_display()}）不能过磅')

    ticket = None
    if ticket_no:
        ticket = WeighTicket.objects.filter(ticket_no=ticket_no).first()
        if ticket is not None and ticket.delivery_order_id != order.id:
            raise ValueError(f'磅单 {ticket_no} 不属于该提货单')
    if ticket is None:
        ticket = _latest_ticket(order)

    gross = dec(gross_weight) if gross_weight not in (None, '') else None
    tare = dec(tare_weight) if tare_weight not in (None, '') else None
    if gross is None and tare is None:
        raise ValueError('毛重与皮重不能同时为空')
    if gross is not None and gross <= 0:
        raise ValueError('毛重必须大于 0')
    if tare is not None and tare < 0:
        raise ValueError('皮重不能为负')

    if ticket is None:
        ticket = WeighTicket(
            ticket_no=ticket_no or next_number('weigh_ticket'),
            delivery_order=order, device=device, plate_no=plate_no or _default_plate(order),
            source=source, operator=operator, status=WeighTicket.Status.PENDING,
        )

    now = weighed_at or timezone.now()
    if gross is not None:
        ticket.gross_weight = q_qty(gross)
        ticket.weigh_in_at = ticket.weigh_in_at or now
        ticket.status = WeighTicket.Status.WEIGHED_IN
    if tare is not None:
        if ticket.gross_weight is None:
            raise ValueError('请先录入毛重，再录入皮重')
        ticket.tare_weight = q_qty(tare)
        if tare > ticket.gross_weight:
            raise ValueError('皮重不能大于毛重')
        ticket.net_weight = q_qty(ticket.gross_weight - ticket.tare_weight)
        if ticket.net_weight <= 0:
            raise ValueError('净重必须大于 0')
        ticket.weigh_out_at = now
        ticket.status = WeighTicket.Status.WEIGHED_OUT
    if photos is not None:
        ticket.photos = photos
    if note:
        ticket.note = note
    if not ticket.plate_no:
        ticket.plate_no = _default_plate(order)
    ticket.save()

    if ticket.status == WeighTicket.Status.WEIGHED_OUT:
        order.actual_qty = ticket.net_weight
        order.qty_base = q_qty(convert_to_base(
            ticket.net_weight, order.uom, order.sku.product,
        ))
        order.save(update_fields=['actual_qty', 'qty_base', 'updated_at'])
        if order.status in (DeliveryOrder.Status.PLANNED, DeliveryOrder.Status.DISPATCHED):
            order.dispatched_at = order.dispatched_at or now
            _mark_contract_executing(order.contract)
            _mark_plan_executing(order)
        _set_delivery_weighing_status(order, DeliveryOrder.Status.WEIGHING_OUT)
    elif order.status in (
        DeliveryOrder.Status.PLANNED, DeliveryOrder.Status.DISPATCHED,
        DeliveryOrder.Status.WEIGHING_IN,
    ):
        if order.status == DeliveryOrder.Status.PLANNED:
            order.dispatched_at = order.dispatched_at or now
            _mark_contract_executing(order.contract)
            _mark_plan_executing(order)
        _set_delivery_weighing_status(order, DeliveryOrder.Status.WEIGHING_IN)
    return ticket


def weigh_in(order, *, gross_weight, device=None, plate_no='', ticket_no='',
             operator=None, weighed_at=None):
    return ingest_weigh_ticket(
        order, gross_weight=gross_weight, device=device, plate_no=plate_no,
        ticket_no=ticket_no, source=(
            WeighTicket.Source.DEVICE if device is not None else WeighTicket.Source.MANUAL
        ), operator=operator, weighed_at=weighed_at,
    )


def weigh_out(order, *, tare_weight, ticket=None, operator=None, weighed_at=None):
    fresh = DeliveryOrder.objects.get(pk=order.pk)
    if fresh.status not in (
        DeliveryOrder.Status.DISPATCHED, DeliveryOrder.Status.WEIGHING_IN,
        DeliveryOrder.Status.LOADING, DeliveryOrder.Status.WEIGHING_OUT,
    ):
        raise ValueError(f'当前状态（{fresh.get_status_display()}）不能出场过磅')
    if ticket is None:
        ticket = _latest_ticket(fresh, statuses=(WeighTicket.Status.WEIGHED_IN,))
    if ticket is None:
        raise ValueError('没有待出场的磅单，请先录入毛重')
    return ingest_weigh_ticket(
        fresh, tare_weight=tare_weight, ticket_no=ticket.ticket_no,
        operator=operator, weighed_at=weighed_at,
    )


def mark_loading(order):
    fresh = DeliveryOrder.objects.get(pk=order.pk)
    if fresh.status not in (DeliveryOrder.Status.WEIGHING_IN, DeliveryOrder.Status.LOADING):
        raise ValueError('只有进场地磅后的提货单可以装货')
    _set_delivery_weighing_status(fresh, DeliveryOrder.Status.LOADING)
    return fresh


def issue_delivery_stock(order, operator=None):
    """签收后生成并完成销售出库：库存整数口径，source_doc 标记 trade_delivery。"""
    from common_doc.doc_status import DocAction
    from common_doc.engine import apply_action as engine_apply
    from warehouse.models import InOut
    from warehouse.services_docs import create_inout

    from .models import WeighTicket as Ticket

    if order.status not in (DeliveryOrder.Status.WEIGHING_OUT, DeliveryOrder.Status.WEIGHING_IN):
        raise ValueError('只有完成出场过磅的提货单可以签收出库')
    qty = int(order.qty_base)
    if qty <= 0:
        raise ValueError('基本单位数量必须大于 0')
    inout = create_inout(
        io_type=InOut.Type.SALES_ISSUE,
        doc_date=order.doc_date,
        warehouse=order.warehouse,
        lines=[{
            'sku': order.sku, 'quantity': qty,
            'description': f'大宗提货 {order.doc_no}',
        }],
        operator=operator,
        partner=order.partner,
        source_doc=f'trade_delivery:{order.doc_no}',
        description=f'大宗提货出库 {order.doc_no}',
    )
    engine_apply(inout, DocAction.COMPLETE, operator=operator)
    order.weigh_tickets.filter(status=Ticket.Status.WEIGHED_OUT).update(
        status=Ticket.Status.CONFIRMED,
    )
    _mark_contract_executing(order.contract)
    _mark_plan_executing(order)
    _maybe_complete_plan(order)
    return inout


def apply_delivery_action(order, action, operator=None):
    """dispatch / load / weigh-in（由视图带参数调用）/ sign / close / cancel。"""
    action = (action or '').strip()
    if action == 'dispatch':
        return dispatch_delivery_order(order, operator=operator)
    if action == 'load':
        return mark_loading(order)
    if action == 'sign':
        fresh = DeliveryOrder.objects.get(pk=order.pk)
        if fresh.status not in (DeliveryOrder.Status.WEIGHING_OUT,
                                DeliveryOrder.Status.WEIGHING_IN):
            raise ValueError('只有完成出场过磅的提货单可以签收')
        apply_action(fresh, DocAction.COMPLETE, operator=operator)
        return DeliveryOrder.objects.get(pk=fresh.pk)
    if action == 'close':
        fresh = DeliveryOrder.objects.get(pk=order.pk)
        if fresh.status not in (DeliveryOrder.Status.SIGNED, DeliveryOrder.Status.SETTLED):
            raise ValueError('只有已签收/已结算的提货单可以关闭')
        apply_action(fresh, DocAction.CLOSE, operator=operator)
        return DeliveryOrder.objects.get(pk=fresh.pk)
    if action == 'cancel':
        fresh = DeliveryOrder.objects.get(pk=order.pk)
        if fresh.status in (DeliveryOrder.Status.SIGNED, DeliveryOrder.Status.SETTLED,
                            DeliveryOrder.Status.CLOSED, DeliveryOrder.Status.CANCELLED):
            raise ValueError('已签收/已关闭的提货单不能取消')
        apply_action(fresh, DocAction.VOID, operator=operator)
        return DeliveryOrder.objects.get(pk=fresh.pk)
    raise ValueError(f'未知提货单动作：{action}')


# ---------------------------------------------------------------------------
# 车辆 / 司机 / 派车
# ---------------------------------------------------------------------------

def validate_carrier(carrier):
    if carrier.type not in ('supplier', 'both'):
        raise ValueError('承运商必须是供应商或既供又客类型')


@transaction.atomic
def create_transport_order(delivery_order, *, carrier, vehicle, driver,
                           freight_rate=0, freight_bearer=None, note='', operator=None):
    delivery_order = DeliveryOrder.objects.select_for_update().get(
        pk=delivery_order.pk,
    )
    if delivery_order.status not in (
        DeliveryOrder.Status.PLANNED, DeliveryOrder.Status.DISPATCHED,
        DeliveryOrder.Status.WEIGHING_IN, DeliveryOrder.Status.LOADING,
    ):
        raise ValueError(f'当前状态（{delivery_order.get_status_display()}）不能派车')
    validate_carrier(carrier)
    if vehicle.carrier_id != carrier.id:
        raise ValueError('车辆不属于所选承运商')
    if driver.carrier_id != carrier.id:
        raise ValueError('司机不属于所选承运商')
    if vehicle.status != Vehicle.Status.ACTIVE:
        raise ValueError('车辆已停用')
    if driver.status != Driver.Status.ACTIVE:
        raise ValueError('司机已停用')
    rate = dec(freight_rate)
    if rate < 0:
        raise ValueError('运费单价不能为负')
    amount = q_money(delivery_order.planned_qty * rate)
    return TransportOrder.objects.create(
        doc_no=next_number('trade_transport'),
        delivery_order=delivery_order,
        carrier=carrier, vehicle=vehicle, driver=driver,
        freight_bearer=freight_bearer or delivery_order.contract.freight_bearer,
        freight_rate=q_price(rate), freight_amount=amount,
        status=TransportOrder.Status.DISPATCHED,
        doc_status=TRANSPORT_DOC_STATUS[TransportOrder.Status.DISPATCHED],
        dispatched_at=timezone.now(),
        note=note, created_by=operator,
        **scope_kwargs(TransportOrder, operator),
    )


def apply_transport_action(order, action):
    action = (action or '').strip()
    now = timezone.now()
    transitions = {
        'load': (TransportOrder.Status.DISPATCHED, TransportOrder.Status.LOADED),
        'depart': (TransportOrder.Status.LOADED, TransportOrder.Status.IN_TRANSIT),
        'deliver': (TransportOrder.Status.IN_TRANSIT, TransportOrder.Status.DELIVERED),
        'settle': (TransportOrder.Status.DELIVERED, TransportOrder.Status.SETTLED),
    }
    if action == 'cancel':
        if order.status in (TransportOrder.Status.DELIVERED, TransportOrder.Status.SETTLED,
                            TransportOrder.Status.CANCELLED):
            raise ValueError('已送达/已结算的派车单不能取消')
        order.status = TransportOrder.Status.CANCELLED
        order.doc_status = TRANSPORT_DOC_STATUS[TransportOrder.Status.CANCELLED]
        order.save(update_fields=['status', 'doc_status', 'updated_at'])
        return order
    if action not in transitions:
        raise ValueError(f'未知派车单动作：{action}')
    source, target = transitions[action]
    if order.status != source:
        raise ValueError(
            f'当前状态（{order.get_status_display()}）不能执行 {action}'
        )
    order.status = target
    order.doc_status = TRANSPORT_DOC_STATUS[target]
    if target == TransportOrder.Status.DELIVERED:
        order.delivered_at = now
    if target == TransportOrder.Status.SETTLED:
        order.settled_at = now
    order.save(update_fields=[
        'status', 'doc_status', 'delivered_at', 'settled_at', 'updated_at',
    ])
    return order


# ---------------------------------------------------------------------------
# 磅单：确认 / 作废 / 不通过提货单的补录
# ---------------------------------------------------------------------------

def confirm_weigh_ticket(ticket):
    if ticket.status != WeighTicket.Status.WEIGHED_OUT:
        raise ValueError('只有已出场过磅的磅单可以确认')
    ticket.status = WeighTicket.Status.CONFIRMED
    ticket.save(update_fields=['status', 'updated_at'])
    return ticket


def void_weigh_ticket(ticket):
    if ticket.status == WeighTicket.Status.VOIDED:
        raise ValueError('磅单已作废')
    order = ticket.delivery_order
    if order.status in (DeliveryOrder.Status.SIGNED, DeliveryOrder.Status.SETTLED,
                        DeliveryOrder.Status.CLOSED):
        raise ValueError('提货单已签收，磅单不能作废')
    ticket.status = WeighTicket.Status.VOIDED
    ticket.save(update_fields=['status', 'updated_at'])
    remaining = order.weigh_tickets.exclude(status=WeighTicket.Status.VOIDED)
    if not remaining.exists():
        order.actual_qty = Decimal('0')
        order.qty_base = Decimal('0')
        if order.status in (DeliveryOrder.Status.WEIGHING_IN,
                            DeliveryOrder.Status.WEIGHING_OUT):
            order.status = DeliveryOrder.Status.DISPATCHED
            order.doc_status = DELIVERY_DOC_STATUS[DeliveryOrder.Status.DISPATCHED]
        order.save(update_fields=['actual_qty', 'qty_base', 'status', 'doc_status',
                                  'updated_at'])
    return ticket


# ---------------------------------------------------------------------------
# 地磅回调 / 适配器轮询
# ---------------------------------------------------------------------------

def _delivery_for_plate(plate_no):
    transport = TransportOrder.objects.select_related('delivery_order').filter(
        vehicle__plate_no=plate_no, status__in=TRANSPORT_ACTIVE_STATUSES,
    ).order_by('-id').first()
    return transport.delivery_order if transport is not None else None


def ingest_weighbridge_callback(*, device, plate_no='', gross_weight=None,
                                tare_weight=None, ticket_no='', photos=None,
                                operator=None, weighed_at=None, delivery_order=None):
    """设备推送/中间件回调：按车牌匹配在途派车单。"""
    if not device.is_active:
        raise ValueError(f'地磅设备 {device.code} 已停用')
    order = delivery_order or _delivery_for_plate(plate_no)
    if order is None:
        raise ValueError(f'未找到车牌 {plate_no} 对应的在途派车单')
    return ingest_weigh_ticket(
        order, gross_weight=gross_weight, tare_weight=tare_weight,
        device=device, plate_no=plate_no, ticket_no=ticket_no,
        source=WeighTicket.Source.DEVICE, photos=photos,
        operator=operator, weighed_at=weighed_at,
    )


def poll_weighbridge(device, *, delivery_order, ticket_no='', operator=None):
    """适配器轮询：从已注册地磅适配器读取磅单快照后落库。"""
    from common_doc.integrations import IntegrationError, get_weighbridge_adapter

    if not device.is_active:
        raise ValueError(f'地磅设备 {device.code} 已停用')
    adapter = get_weighbridge_adapter(device.adapter_code or 'default')
    try:
        snapshot = adapter.read_ticket(device_code=device.code, ticket_no=ticket_no)
    except IntegrationError as exc:
        raise ValueError(str(exc))
    return ingest_weigh_ticket(
        delivery_order, gross_weight=snapshot.gross_weight,
        tare_weight=snapshot.tare_weight, device=device,
        ticket_no=snapshot.ticket_no or ticket_no,
        source=WeighTicket.Source.DEVICE, operator=operator,
        weighed_at=getattr(snapshot, 'weighed_at', None),
    )


# ---------------------------------------------------------------------------
# T3 质检
# ---------------------------------------------------------------------------

QUALITY_DIRECTIONS = ('higher', 'lower')

# 行业常用质检指标模板（BULK_TRADE_SPEC §12 #3）：仅作为新建标准时的默认值，
# 租户可在此基础上修改阈值与奖罚率，模型仍以 QualityStandard.indicators 为准。
QUALITY_TEMPLATE_PRESETS = (
    {
        'key': 'coal_power',
        'name': '动力煤（行业模板）',
        'description': '热值、灰分、硫分、全水分四项，按行业常用区间与奖罚率预设',
        'indicators': [
            {
                'code': 'qnet_ar', 'name': '收到基低位发热量', 'unit': 'kcal/kg',
                'min': '5000', 'max': None, 'target': '5500',
                'direction': 'higher', 'penalty_rate': '5', 'bonus_rate': '2',
            },
            {
                'code': 'ash', 'name': '灰分', 'unit': '%',
                'min': None, 'max': '15', 'target': '10',
                'direction': 'lower', 'penalty_rate': '3', 'bonus_rate': '1',
            },
            {
                'code': 'sulfur', 'name': '全硫', 'unit': '%',
                'min': None, 'max': '1', 'target': '0.6',
                'direction': 'lower', 'penalty_rate': '5', 'bonus_rate': '1',
            },
            {
                'code': 'moisture', 'name': '全水分', 'unit': '%',
                'min': None, 'max': '12', 'target': '8',
                'direction': 'lower', 'penalty_rate': '2', 'bonus_rate': '0',
            },
        ],
    },
    {
        'key': 'agri_grain',
        'name': '农产品（谷物模板）',
        'description': '水分、杂质、容重三项，按谷物收购常用区间与奖罚率预设',
        'indicators': [
            {
                'code': 'moisture', 'name': '水分', 'unit': '%',
                'min': None, 'max': '14', 'target': '13',
                'direction': 'lower', 'penalty_rate': '2', 'bonus_rate': '0.5',
            },
            {
                'code': 'impurity', 'name': '杂质', 'unit': '%',
                'min': None, 'max': '1', 'target': '0.5',
                'direction': 'lower', 'penalty_rate': '1.5', 'bonus_rate': '0.5',
            },
            {
                'code': 'bulk_density', 'name': '容重', 'unit': 'g/L',
                'min': '680', 'max': None, 'target': '720',
                'direction': 'higher', 'penalty_rate': '2', 'bonus_rate': '1',
            },
        ],
    },
)


def list_quality_template_presets():
    """返回内置行业模板的深拷贝，避免调用方修改全局配置。"""
    return [
        {
            'key': preset['key'],
            'name': preset['name'],
            'description': preset['description'],
            'indicators': [dict(row) for row in preset['indicators']],
        }
        for preset in QUALITY_TEMPLATE_PRESETS
    ]


def get_quality_template_preset(key):
    key = (key or '').strip()
    for preset in QUALITY_TEMPLATE_PRESETS:
        if preset['key'] == key:
            return {
                'key': preset['key'],
                'name': preset['name'],
                'description': preset['description'],
                'indicators': [dict(row) for row in preset['indicators']],
            }
    raise ValueError(f'未知的质检模板：{key or "空"}')


def validate_quality_indicators(indicators):
    """校验指标模板结构；返回规范化后的列表。"""
    if indicators is None:
        return []
    if not isinstance(indicators, list):
        raise ValueError('指标配置必须是数组')
    prepared = []
    seen = set()
    for index, row in enumerate(indicators, start=1):
        if not isinstance(row, dict):
            raise ValueError(f'第 {index} 个指标格式错误')
        code = str(row.get('code') or '').strip()
        if not code:
            raise ValueError(f'第 {index} 个指标缺少编码')
        if code in seen:
            raise ValueError(f'指标编码重复：{code}')
        seen.add(code)
        direction = row.get('direction') or 'higher'
        if direction not in QUALITY_DIRECTIONS:
            raise ValueError(f'指标 {code} 的方向只能是 higher/lower')
        low = row.get('min')
        high = row.get('max')
        target = row.get('target')
        for label, value in (('下限', low), ('上限', high), ('目标值', target)):
            if value in (None, ''):
                continue
            try:
                Decimal(str(value))
            except (InvalidOperation, TypeError, ValueError):
                raise ValueError(f'指标 {code} 的{label}不是合法数值')
        if low not in (None, '') and high not in (None, ''):
            if dec(low) > dec(high):
                raise ValueError(f'指标 {code} 的下限不能大于上限')
        for label, value in (
            ('扣罚率', row.get('penalty_rate')), ('加价率', row.get('bonus_rate')),
        ):
            if value in (None, ''):
                continue
            rate = dec(value)
            if rate < 0 or rate > 100:
                raise ValueError(f'指标 {code} 的{label}须在 0–100 之间')
        prepared.append({
            'code': code,
            'name': str(row.get('name') or code).strip(),
            'unit': str(row.get('unit') or '').strip(),
            'min': None if low in (None, '') else str(dec(low)),
            'max': None if high in (None, '') else str(dec(high)),
            'target': None if target in (None, '') else str(dec(target)),
            'direction': direction,
            'penalty_rate': str(dec(row.get('penalty_rate') or 0)),
            'bonus_rate': str(dec(row.get('bonus_rate') or 0)),
        })
    return prepared


def create_quality_standard(*, name, version='1.0', indicators=None, sku=None,
                            category=None, is_active=True, note='', operator=None):
    name = (name or '').strip()
    if not name:
        raise ValueError('质检标准名称不能为空')
    version = (version or '1.0').strip() or '1.0'
    if QualityStandard.objects.filter(name=name, version=version).exists():
        raise ValueError(f'质检标准「{name} v{version}」已存在')
    return QualityStandard.objects.create(
        name=name, version=version, sku=sku, category=category,
        indicators=validate_quality_indicators(indicators),
        is_active=is_active, note=note, org=scope_kwargs(QualityStandard, operator).get('org'),
        created_by=operator,
    )


def create_quality_standard_from_preset(preset_key, *, name=None, version='1.0',
                                        sku=None, category=None, is_active=True,
                                        note='', operator=None):
    """按行业模板创建质检标准；生成后仍可按普通标准编辑阈值与奖罚率。"""
    preset = get_quality_template_preset(preset_key)
    return create_quality_standard(
        name=name or preset['name'], version=version,
        indicators=preset['indicators'], sku=sku, category=category,
        is_active=is_active, note=note or preset['description'],
        operator=operator,
    )


def update_quality_standard(standard, *, name=None, version=None, indicators=None,
                            sku=None, category=None, is_active=None, note=None):
    if name is not None:
        standard.name = (name or '').strip()
        if not standard.name:
            raise ValueError('质检标准名称不能为空')
    if version is not None:
        standard.version = (version or '1.0').strip() or '1.0'
    if standard.name and standard.version and QualityStandard.objects.filter(
        name=standard.name, version=standard.version,
    ).exclude(pk=standard.pk).exists():
        raise ValueError(f'质检标准「{standard.name} v{standard.version}」已存在')
    if indicators is not None:
        standard.indicators = validate_quality_indicators(indicators)
    if sku is not None:
        standard.sku = sku
    if category is not None:
        standard.category = category
    if is_active is not None:
        standard.is_active = is_active
    if note is not None:
        standard.note = note
    standard.save()
    return standard


def delete_quality_standard(standard):
    if standard.inspections.exists():
        raise ValueError('该标准已有质检单引用，不能删除（可停用）')
    standard.delete()


def _standard_for_order(order):
    product = order.sku.product
    qs = QualityStandard.objects.filter(is_active=True)
    by_sku = qs.filter(sku=order.sku).order_by('-id').first()
    if by_sku is not None:
        return by_sku
    category_ids = list(product.categories.values_list('id', flat=True))
    if category_ids:
        return qs.filter(category_id__in=category_ids).order_by('-id').first()
    return qs.filter(sku__isnull=True, category__isnull=True).order_by('-id').first()


def compute_quality_adjust(standard, results, qty, price):
    """按标准指标计算质量调整额：Σ 数量×单价×奖罚率；返回 (金额, 明细)。"""
    qty = dec(qty)
    price = dec(price)
    if qty <= 0 or price <= 0:
        raise ValueError('质量调整需要正数结算数量与单价')
    rows = {}
    for entry in results or []:
        if not isinstance(entry, dict):
            raise ValueError('化验结果格式错误')
        code = str(entry.get('code') or '').strip()
        if not code:
            continue
        try:
            rows[code] = dec(entry.get('value'))
        except ValueError:
            raise ValueError(f'指标 {code} 的化验值不是合法数值')
    total_rate = Decimal('0')
    detail = []
    for indicator in (standard.indicators if standard is not None else []):
        code = indicator['code']
        if code not in rows:
            continue
        value = rows[code]
        rate = Decimal('0')
        reason = '达标'
        low = indicator.get('min')
        high = indicator.get('max')
        target = indicator.get('target')
        if low is not None and value < dec(low):
            rate = -dec(indicator.get('penalty_rate') or 0)
            reason = f'低于下限 {low}'
        elif high is not None and value > dec(high):
            rate = -dec(indicator.get('penalty_rate') or 0)
            reason = f'高于上限 {high}'
        elif target is not None:
            target_value = dec(target)
            direction = indicator.get('direction') or 'higher'
            better = value >= target_value if direction == 'higher' else value <= target_value
            if better and dec(indicator.get('bonus_rate') or 0) > 0:
                rate = dec(indicator.get('bonus_rate'))
                reason = f'优于目标值 {target}'
        total_rate += rate
        detail.append({
            'code': code, 'name': indicator.get('name') or code,
            'value': str(value), 'rate': str(q_price(rate)), 'reason': reason,
        })
    if total_rate < -100:
        total_rate = Decimal('-100')
    amount = q_money(qty * price * total_rate / Decimal('100'))
    return amount, detail


def create_quality_inspection(delivery_order, *, standard=None, sample_no='',
                              results=None, conclusion='pass', inspector=None,
                              inspected_at=None, note='', operator=None):
    order = DeliveryOrder.objects.select_related('contract', 'sku__product').get(
        pk=delivery_order.pk,
    )
    if order.status not in (
        DeliveryOrder.Status.WEIGHING_OUT, DeliveryOrder.Status.SIGNED,
        DeliveryOrder.Status.SETTLED, DeliveryOrder.Status.CLOSED,
    ):
        raise ValueError('只有完成出场过磅的提货单可以质检')
    if conclusion not in QualityInspection.Conclusion.values:
        raise ValueError('质检结论非法')
    standard = standard or _standard_for_order(order)
    return QualityInspection.objects.create(
        inspection_no=next_number('trade_quality'),
        delivery_order=order, standard=standard, sample_no=sample_no or '',
        inspector=inspector or operator, inspected_at=inspected_at,
        results=results or [], conclusion=conclusion,
        status=QualityInspection.Status.TESTING if results else QualityInspection.Status.PENDING,
        note=note, created_by=operator,
        **scope_kwargs(QualityInspection, operator),
    )


def update_quality_inspection(inspection, *, results=None, conclusion=None,
                              sample_no=None, standard=None, note=None):
    if inspection.status in (
        QualityInspection.Status.CONFIRMED, QualityInspection.Status.REJECTED,
    ):
        raise ValueError('已确认/已拒收的质检单不能修改')
    if results is not None:
        inspection.results = results
        if results:
            inspection.status = QualityInspection.Status.TESTING
    if conclusion is not None:
        if conclusion not in QualityInspection.Conclusion.values:
            raise ValueError('质检结论非法')
        inspection.conclusion = conclusion
    if sample_no is not None:
        inspection.sample_no = sample_no
    if standard is not None:
        inspection.standard = standard
    if note is not None:
        inspection.note = note
    inspection.save()
    return inspection


@transaction.atomic
def confirm_quality_inspection(inspection, *, qty=None, price=None, operator=None):
    """确认质检：拒收直接置 rejected；合格/降级按标准算质量调整额。"""
    # standard 允许为空，PostgreSQL 不支持对 LEFT JOIN 可空侧加 FOR UPDATE，
    # 因此锁只加在主表，相关对象在下一段访问时按需加载。
    inspection = QualityInspection.objects.select_for_update(of=("self",)).get(
        pk=inspection.pk,
    )
    if inspection.status in (
        QualityInspection.Status.CONFIRMED, QualityInspection.Status.REJECTED,
    ):
        raise ValueError('质检单已确认，不能重复确认')
    order = inspection.delivery_order
    if qty is None:
        qty = order.actual_qty
    if price is None:
        line = _contract_line_for_sku(order.contract, order.sku)
        if line is None:
            raise ValueError('提货单物料不在合同明细中，无法取价')
        info = resolve_line_price(order.contract, line, as_of=order.doc_date)
        price = info['unit_price']
    if inspection.conclusion == QualityInspection.Conclusion.REJECT:
        inspection.status = QualityInspection.Status.REJECTED
        inspection.adjust_amount = Decimal('0')
    else:
        if inspection.standard is None:
            raise ValueError('质检单缺少质检标准，无法计算质量调整')
        amount, _detail = compute_quality_adjust(
            inspection.standard, inspection.results, qty, price,
        )
        inspection.adjust_amount = amount
        inspection.status = QualityInspection.Status.CONFIRMED
    if inspection.inspected_at is None:
        inspection.inspected_at = timezone.now()
    if inspection.inspector_id is None and operator is not None:
        inspection.inspector = operator
    inspection.save()
    return inspection


# ---------------------------------------------------------------------------
# T3 结算
# ---------------------------------------------------------------------------

SETTLEMENT_ORDER_STATUSES = (
    DeliveryOrder.Status.SIGNED, DeliveryOrder.Status.SETTLED,
    DeliveryOrder.Status.CLOSED,
)


def _settlement_qs():
    return Settlement.objects.select_related(
        'contract', 'partner', 'currency', 'uom', 'invoice', 'created_by',
    ).prefetch_related('lines__delivery_order', 'lines__sku__product')


def _settled_order_ids(exclude_settlement=None):
    qs = SettlementLine.objects.filter(
        settlement__status__in=[
            Settlement.Status.DRAFT, Settlement.Status.CONFIRMED,
            Settlement.Status.INVOICED, Settlement.Status.RECEIVED,
            Settlement.Status.CLOSED,
        ],
    )
    if exclude_settlement is not None:
        qs = qs.exclude(settlement_id=exclude_settlement.pk)
    return set(qs.values_list('delivery_order_id', flat=True))


@transaction.atomic
def create_settlement(contract, delivery_orders, *, period='', doc_date=None,
                      other_adjust=0, note='', operator=None):
    contract = TradeContract.objects.select_for_update().get(pk=contract.pk)
    if contract.status not in (
        TradeContract.Status.ACTIVE, TradeContract.Status.EXECUTING,
        TradeContract.Status.COMPLETED,
    ):
        raise ValueError('只有已生效/执行中/已完成的合同可以结算')
    orders = list(
        DeliveryOrder.objects.select_for_update().select_related(
            'contract', 'sku__product', 'uom', 'partner',
        ).filter(pk__in=[o.pk for o in delivery_orders]).order_by('doc_date', 'id')
    )
    if not orders:
        raise ValueError('请选择需要结算的提货单')
    already = _settled_order_ids()
    seen_orders = set()
    lines = []
    total_qty = Decimal('0')
    amount = Decimal('0')
    quality_total = Decimal('0')
    freight_adjust = Decimal('0')
    doc_date = doc_date or timezone.localdate()
    for order in orders:
        if order.pk in seen_orders:
            raise ValueError(f'提货单 {order.doc_no} 重复')
        seen_orders.add(order.pk)
        if order.contract_id != contract.id:
            raise ValueError(f'提货单 {order.doc_no} 不属于该合同')
        if order.status not in SETTLEMENT_ORDER_STATUSES:
            raise ValueError(f'提货单 {order.doc_no} 尚未签收，不能结算')
        if order.pk in already:
            raise ValueError(f'提货单 {order.doc_no} 已在其他结算单中')
        rejected = order.quality_inspections.filter(
            status=QualityInspection.Status.REJECTED,
        ).exists()
        if rejected:
            raise ValueError(f'提货单 {order.doc_no} 质检拒收，不能进入正常结算')
        qty = q_qty(convert_quantity(order.actual_qty, order.uom, contract.uom))
        if qty <= 0:
            raise ValueError(f'提货单 {order.doc_no} 实提数量必须大于 0')
        line = _contract_line_for_sku(contract, order.sku)
        if line is None:
            raise ValueError(f'提货单 {order.doc_no} 的物料不在合同明细中')
        info = resolve_line_price(contract, line, as_of=doc_date)
        price = q_price(info['unit_price'])
        line_amount = q_money(qty * price)
        quality = q_money(sum(
            (row.adjust_amount for row in order.quality_inspections.filter(
                status=QualityInspection.Status.CONFIRMED,
                conclusion__in=[
                    QualityInspection.Conclusion.PASS,
                    QualityInspection.Conclusion.DOWNGRADE,
                ],
            )), Decimal('0'),
        ))
        order_freight = Decimal('0')
        for transport in order.transport_orders.exclude(
            status=TransportOrder.Status.CANCELLED,
        ):
            amount_value = dec(transport.freight_amount)
            if transport.freight_bearer == TradeContract.FreightBearer.BUYER:
                order_freight += amount_value
            elif transport.freight_bearer == TradeContract.FreightBearer.PLATFORM:
                order_freight -= amount_value
        ticket = order.weigh_tickets.filter(
            status=WeighTicket.Status.CONFIRMED,
        ).order_by('-id').first()
        lines.append({
            'delivery_order': order, 'weigh_ticket': ticket, 'sku': order.sku,
            'qty': qty, 'price': price, 'amount': line_amount,
            'quality_adjust': quality,
        })
        total_qty += qty
        amount += line_amount
        quality_total += quality
        freight_adjust += order_freight
    other_adjust = q_money(other_adjust)
    amount = q_money(amount)
    quality_total = q_money(quality_total)
    freight_adjust = q_money(freight_adjust)
    final_amount = q_money(amount + quality_total + freight_adjust + other_adjust)
    avg_price = q_price(amount / total_qty) if total_qty else Decimal('0')

    period = (period or doc_date.strftime('%Y-%m')).strip()
    if Settlement.objects.filter(contract=contract, period=period).exclude(
        status=Settlement.Status.VOIDED,
    ).exists():
        raise ValueError(f'合同 {contract.doc_no} 在结算期 {period} 已有结算单')

    total_contract_qty = dec(contract.total_qty)
    tolerance = dec(contract.tolerance_pct)
    over_tolerance = False
    if total_contract_qty > 0:
        upper = total_contract_qty * (Decimal('1') + tolerance / Decimal('100'))
        lower = total_contract_qty * (Decimal('1') - tolerance / Decimal('100'))
        over_tolerance = total_qty > upper or total_qty < lower

    settlement = Settlement.objects.create(
        doc_no=next_number('trade_settlement'),
        doc_date=doc_date, contract=contract, partner=contract.partner,
        currency=contract.currency, conversion_rate=contract.conversion_rate or 1,
        uom=contract.uom, period=period, qty=total_qty, avg_price=avg_price,
        amount=amount, quality_adjust=quality_total,
        freight_adjust=freight_adjust, other_adjust=other_adjust,
        final_amount=final_amount, over_tolerance=over_tolerance,
        status=Settlement.Status.DRAFT, note=note, created_by=operator,
        **scope_kwargs(Settlement, operator),
    )
    for index, row in enumerate(lines, start=1):
        SettlementLine.objects.create(settlement=settlement, line_no=index, **row)
    return settlement


@transaction.atomic
def update_settlement(settlement, *, period=None, doc_date=None, other_adjust=None,
                      note=None):
    settlement = Settlement.objects.select_for_update().get(pk=settlement.pk)
    if not settlement.is_editable:
        raise ValueError('只有草稿状态的结算单可以修改')
    if period is not None:
        settlement.period = (period or '').strip()
        if Settlement.objects.filter(
            contract=settlement.contract, period=settlement.period,
        ).exclude(pk=settlement.pk).exclude(status=Settlement.Status.VOIDED).exists():
            raise ValueError(f'合同 {settlement.contract.doc_no} 在结算期 {settlement.period} 已有结算单')
    if doc_date is not None:
        settlement.doc_date = doc_date
    if other_adjust is not None:
        settlement.other_adjust = q_money(other_adjust)
    if note is not None:
        settlement.note = note
    settlement.final_amount = q_money(
        dec(settlement.amount) + dec(settlement.quality_adjust)
        + dec(settlement.freight_adjust) + dec(settlement.other_adjust)
    )
    settlement.save()
    return settlement


@transaction.atomic
def confirm_settlement(settlement, operator=None):
    settlement = Settlement.objects.select_for_update().get(pk=settlement.pk)
    if settlement.status != Settlement.Status.DRAFT:
        raise ValueError('只有草稿状态的结算单可以确认')
    if not settlement.lines.exists():
        raise ValueError('结算单没有明细')
    if dec(settlement.qty) <= 0:
        raise ValueError('结算数量必须大于 0')
    settlement.status = Settlement.Status.CONFIRMED
    settlement.confirmed_at = timezone.now()
    settlement.save(update_fields=['status', 'confirmed_at', 'updated_at'])
    return settlement


@transaction.atomic
def invoice_settlement(settlement, *, doc_date=None, operator=None):
    """结算开票：生成并完成销售发票，自动形成应收，并标记提货单已结算。"""
    from accounting.models import Invoice, InvoiceLine
    from common_doc.engine import apply_action as engine_apply

    # invoice 可空；PG 不允许对可空 LEFT JOIN 侧 FOR UPDATE，锁只加主表。
    settlement = Settlement.objects.select_for_update(of=("self",)).select_related(
        'contract', 'partner', 'currency',
    ).get(pk=settlement.pk)
    if settlement.status != Settlement.Status.CONFIRMED:
        raise ValueError('只有已确认的结算单可以开票')
    if settlement.invoice_id:
        raise ValueError('结算单已开票')
    lines = list(settlement.lines.select_related('sku__product'))
    if not lines:
        raise ValueError('结算单没有明细')
    invoice = Invoice.objects.create(
        doc_no=next_number('sales_invoice'),
        direction=Invoice.Direction.SALES,
        doc_date=doc_date or settlement.doc_date,
        schema=_default_acct_schema(),
        currency=settlement.currency,
        conversion_rate=settlement.conversion_rate or 1,
        partner=settlement.partner,
        payment_term=settlement.contract.payment_term,
        description=f'大宗结算 {settlement.doc_no}',
        created_by=operator,
        org=settlement.org,
    )
    # 把整单运费/其他调整按金额比例摊入各明细单价，使发票合计 = 结算最终金额
    # （行内质量调整直接并入该行），客户应收与结算口径保持一致。
    adjustment_total = q_money(
        dec(settlement.freight_adjust) + dec(settlement.other_adjust),
    )
    allocated = Decimal('0')
    for index, line in enumerate(lines, start=1):
        share = Decimal('0')
        if index == len(lines):
            share = q_money(adjustment_total - allocated)
        elif dec(settlement.amount) > 0:
            share = q_money(adjustment_total * dec(line.amount) / dec(settlement.amount))
        allocated += share
        line_total = q_money(dec(line.amount) + dec(line.quality_adjust) + share)
        unit_price = q_price(line_total / dec(line.qty)) if dec(line.qty) else Decimal('0')
        tax = getattr(line.sku.product, 'tax_rate', None)
        InvoiceLine.objects.create(
            invoice=invoice, line_no=index, product=line.sku.product,
            sku=line.sku, quantity=line.qty, unit_price=unit_price,
            tax_rate=tax.rate if tax is not None else 0,
            description=f'{settlement.doc_no} {line.delivery_order.doc_no}',
        )
    engine_apply(invoice, DocAction.COMPLETE, operator=operator)
    invoice.refresh_from_db()

    settled_at = timezone.now()
    for line in lines:
        order = line.delivery_order
        if order.status == DeliveryOrder.Status.SIGNED:
            order.status = DeliveryOrder.Status.SETTLED
            order.save(update_fields=['status', 'updated_at'])
    settlement.invoice = invoice
    settlement.status = Settlement.Status.INVOICED
    settlement.invoiced_at = settled_at
    settlement.save(update_fields=['invoice', 'status', 'invoiced_at', 'updated_at'])
    return settlement


def _default_acct_schema():
    from accounting.services import default_schema

    schema = default_schema()
    if schema is None:
        raise ValueError('未配置会计方案，无法开票')
    return schema


@transaction.atomic
def mark_settlement_received(settlement, operator=None):
    settlement = Settlement.objects.select_for_update().get(pk=settlement.pk)
    if settlement.status != Settlement.Status.INVOICED:
        raise ValueError('只有已开票的结算单可以登记收款')
    settlement.status = Settlement.Status.RECEIVED
    settlement.received_at = timezone.now()
    settlement.save(update_fields=['status', 'received_at', 'updated_at'])
    return settlement


@transaction.atomic
def close_settlement(settlement, operator=None):
    settlement = Settlement.objects.select_for_update().get(pk=settlement.pk)
    if settlement.status not in (
        Settlement.Status.RECEIVED, Settlement.Status.INVOICED,
    ):
        raise ValueError('只有已开票/已收款的结算单可以关闭')
    settlement.status = Settlement.Status.CLOSED
    settlement.closed_at = timezone.now()
    settlement.save(update_fields=['status', 'closed_at', 'updated_at'])
    return settlement


@transaction.atomic
def void_settlement(settlement, operator=None):
    settlement = Settlement.objects.select_for_update().get(pk=settlement.pk)
    if settlement.status in (
        Settlement.Status.INVOICED, Settlement.Status.RECEIVED,
        Settlement.Status.CLOSED,
    ):
        raise ValueError('已开票的结算单不能作废，请先冲销发票')
    if settlement.status == Settlement.Status.VOIDED:
        raise ValueError('结算单已作废')
    settlement.status = Settlement.Status.VOIDED
    settlement.save(update_fields=['status', 'updated_at'])
    return settlement


def apply_settlement_action(settlement, action, operator=None):
    action = (action or '').strip()
    if action == 'confirm':
        return confirm_settlement(settlement, operator=operator)
    if action == 'invoice':
        return invoice_settlement(settlement, operator=operator)
    if action in ('receive', 'received'):
        return mark_settlement_received(settlement, operator=operator)
    if action == 'close':
        return close_settlement(settlement, operator=operator)
    if action == 'void':
        return void_settlement(settlement, operator=operator)
    raise ValueError(f'未知结算动作：{action}')


# ---------------------------------------------------------------------------
# T3 运费结算
# ---------------------------------------------------------------------------

FREIGHT_DEFAULT_TAX_RATE = Decimal('9')


def split_freight_tax(total, tax_rate=FREIGHT_DEFAULT_TAX_RATE,
                      is_tax_inclusive=True):
    """拆分运费不含税金额与进项税额，返回 (不含税, 税额, 价税合计)。

    含税口径：派车单运费即为应付总额，倒算不含税与税额；
    不含税口径：派车单运费为净额，另加税额形成应付总额。
    """
    total = q_money(total)
    if total < 0:
        raise ValueError('运费金额不能为负')
    rate = dec(tax_rate or 0)
    if rate < 0 or rate > 100:
        raise ValueError('运费税率须在 0–100 之间')
    if rate == 0:
        return total, Decimal('0'), total
    if is_tax_inclusive:
        net = q_money(total / (Decimal('1') + rate / Decimal('100')))
        return net, q_money(total - net), total
    tax = q_money(total * rate / Decimal('100'))
    return total, tax, q_money(total + tax)


@transaction.atomic
def create_freight_settlement(carrier, transport_orders, *, period='', doc_date=None,
                              currency=None, tax_rate=None, is_tax_inclusive=None,
                              conversion_rate=None, note='', operator=None):
    validate_carrier(carrier)
    orders = list(
        TransportOrder.objects.select_for_update().select_related(
            'carrier', 'delivery_order__contract__currency',
        ).filter(pk__in=[o.pk for o in transport_orders]).order_by('id')
    )
    if not orders:
        raise ValueError('请选择需要结算的派车单')
    active_ids = set(
        TransportOrder.objects.filter(
            freight_settlements__status__in=[
                FreightSettlement.Status.DRAFT,
                FreightSettlement.Status.CONFIRMED,
                FreightSettlement.Status.PAID,
            ],
        ).values_list('id', flat=True)
    )
    total = Decimal('0')
    for order in orders:
        if order.carrier_id != carrier.id:
            raise ValueError(f'派车单 {order.doc_no} 不属于承运商 {carrier.name}')
        if order.status not in (
            TransportOrder.Status.DELIVERED, TransportOrder.Status.SETTLED,
        ):
            raise ValueError(f'派车单 {order.doc_no} 尚未送达，不能结算')
        if order.pk in active_ids:
            raise ValueError(f'派车单 {order.doc_no} 已在其他运费结算中')
        total += dec(order.freight_amount)
    total = q_money(total)
    if total <= 0:
        raise ValueError('运费合计必须大于 0')
    if tax_rate is None:
        tax_rate = FREIGHT_DEFAULT_TAX_RATE
    if is_tax_inclusive is None:
        is_tax_inclusive = True
    net_amount, tax_amount, gross_amount = split_freight_tax(
        total, tax_rate, is_tax_inclusive,
    )
    doc_date = doc_date or timezone.localdate()
    period = (period or doc_date.strftime('%Y-%m')).strip()
    if FreightSettlement.objects.filter(carrier=carrier, period=period).exclude(
        status=FreightSettlement.Status.VOIDED,
    ).exists():
        raise ValueError(f'承运商 {carrier.name} 在结算期 {period} 已有运费结算单')
    contract = orders[0].delivery_order.contract
    currency = currency or contract.currency
    if conversion_rate is None:
        conversion_rate = contract.conversion_rate or 1
    settlement = FreightSettlement.objects.create(
        doc_no=next_number('trade_freight'), doc_date=doc_date, carrier=carrier,
        currency=currency, period=period, amount=gross_amount,
        tax_rate=dec(tax_rate), is_tax_inclusive=bool(is_tax_inclusive),
        net_amount=net_amount, tax_amount=tax_amount,
        conversion_rate=conversion_rate or 1, note=note,
        created_by=operator, **scope_kwargs(FreightSettlement, operator),
    )
    settlement.transport_orders.set(orders)
    return settlement


def _post_freight_journal(settlement, operator=None):
    """运费确认过账：借 销售费用—运输费 + 借 进项税 / 贷 应付账款。"""
    from accounting.closing import _post_journal
    from accounting.models import SchemaDefaultAccount
    from accounting.services import default_schema, period_for_date, resolve_account

    schema = default_schema()
    net = q_money(settlement.net_amount)
    tax = q_money(settlement.tax_amount)
    gross = q_money(settlement.amount)
    if net <= 0 and tax <= 0:
        raise ValueError('运费不含税金额与税额不能同时为 0')
    if q_money(net + tax) != gross:
        raise ValueError('运费不含税金额与税额之和必须等于含税金额')
    freight_account = resolve_account(
        schema, SchemaDefaultAccount.Key.FREIGHT_EXPENSE,
    )
    payable_account = resolve_account(
        schema, SchemaDefaultAccount.Key.PAYABLE,
    )
    description = f'大宗运费结算 {settlement.doc_no}（{settlement.carrier.name}）'
    lines = []
    if net > 0:
        lines.append({
            'account': freight_account, 'debit': net,
            'description': description, 'partner': settlement.carrier,
            'org': settlement.org,
        })
    if tax > 0:
        tax_account = resolve_account(
            schema, SchemaDefaultAccount.Key.TAX_INPUT,
        )
        lines.append({
            'account': tax_account, 'debit': tax,
            'description': f'{description} 进项税', 'partner': settlement.carrier,
            'org': settlement.org,
        })
    lines.append({
        'account': payable_account, 'credit': gross,
        'description': description, 'partner': settlement.carrier,
        'org': settlement.org,
    })
    period = period_for_date(settlement.doc_date)
    return _post_journal(
        schema=schema, period=period, doc_date=settlement.doc_date,
        description=f'[运费] {description}', lines=lines, operator=operator,
        currency=settlement.currency,
        conversion_rate=settlement.conversion_rate or 1,
    )


@transaction.atomic
def confirm_freight_settlement(settlement, operator=None):
    from finance.models import Payable

    # org 可空，PG 禁止对可空 LEFT JOIN 侧 FOR UPDATE；锁只加主表。
    settlement = FreightSettlement.objects.select_for_update(of=("self",)).get(
        pk=settlement.pk,
    )
    if settlement.status != FreightSettlement.Status.DRAFT:
        raise ValueError('只有草稿状态的运费结算可以确认')
    orders = list(settlement.transport_orders.all())
    if not orders:
        raise ValueError('运费结算没有派车单')
    if settlement.payable_id is None:
        credit_days = settlement.carrier.credit_days or 0
        payable = Payable.objects.create(
            code=next_number('payable'), partner=settlement.carrier,
            amount=q_money(settlement.amount), currency=settlement.currency,
            due_date=settlement.doc_date + timedelta(days=credit_days),
            note=f'大宗运费结算 {settlement.doc_no}',
        )
        settlement.payable = payable
    if settlement.journal_id is None:
        settlement.journal = _post_freight_journal(settlement, operator=operator)
    settlement.status = FreightSettlement.Status.CONFIRMED
    settlement.confirmed_at = timezone.now()
    settlement.save(update_fields=[
        'payable', 'journal', 'status', 'confirmed_at', 'updated_at',
    ])
    TransportOrder.objects.filter(pk__in=[o.pk for o in orders]).update(
        status=TransportOrder.Status.SETTLED, settled_at=timezone.now(),
    )
    return settlement


@transaction.atomic
def pay_freight_settlement(settlement, operator=None):
    settlement = FreightSettlement.objects.select_for_update().get(pk=settlement.pk)
    if settlement.status != FreightSettlement.Status.CONFIRMED:
        raise ValueError('只有已确认的运费结算可以登记支付')
    settlement.status = FreightSettlement.Status.PAID
    settlement.paid_at = timezone.now()
    settlement.save(update_fields=['status', 'paid_at', 'updated_at'])
    return settlement


@transaction.atomic
def void_freight_settlement(settlement, operator=None):
    from accounting.models import Journal
    from finance.models import Payable

    settlement = FreightSettlement.objects.select_for_update().get(pk=settlement.pk)
    if settlement.status == FreightSettlement.Status.PAID:
        raise ValueError('已支付的运费结算不能作废')
    if settlement.status == FreightSettlement.Status.VOIDED:
        raise ValueError('运费结算已作废')
    if settlement.payable_id:
        payable = Payable._base_manager.filter(pk=settlement.payable_id).first()
        if payable is not None and payable.paid_amount > 0:
            raise ValueError('运费应付已有付款记录，不能作废')
        if payable is not None:
            payable.delete()
        settlement.payable = None
    if settlement.journal_id:
        journal = Journal._base_manager.filter(pk=settlement.journal_id).first()
        if journal is not None and journal.doc_status not in (
            DocStatus.REVERSED, DocStatus.VOIDED,
        ):
            # 走单据引擎：冲销 Fact + 凭证 doc_status 置 REVERSED
            apply_action(journal, DocAction.REVERSE, operator=operator)
    settlement.transport_orders.exclude(
        status=TransportOrder.Status.CANCELLED,
    ).update(status=TransportOrder.Status.DELIVERED, settled_at=None)
    settlement.status = FreightSettlement.Status.VOIDED
    settlement.save(update_fields=['payable', 'status', 'updated_at'])
    return settlement


@transaction.atomic
def record_freight_invoice(settlement, *, invoice_no, received_at=None,
                           operator=None):
    """登记承运商单独开具的运输服务发票（仅作票据留痕，不重复过账）。"""
    invoice_no = (invoice_no or '').strip()
    if not invoice_no:
        raise ValueError('承运商发票号不能为空')
    if isinstance(received_at, str):
        from django.utils.dateparse import parse_datetime

        received_at = parse_datetime(received_at)
        if received_at is None:
            raise ValueError('收票时间格式错误')
    settlement = FreightSettlement.objects.select_for_update().get(pk=settlement.pk)
    if settlement.status not in (
        FreightSettlement.Status.CONFIRMED, FreightSettlement.Status.PAID,
    ):
        raise ValueError('只有已确认/已支付的运费结算可以登记承运商发票')
    duplicated = FreightSettlement.objects.filter(
        carrier_id=settlement.carrier_id, carrier_invoice_no=invoice_no,
    ).exclude(pk=settlement.pk).exclude(
        status=FreightSettlement.Status.VOIDED,
    ).exists()
    if duplicated:
        raise ValueError(f'承运商发票号 {invoice_no} 已被其他运费结算登记')
    settlement.carrier_invoice_no = invoice_no
    settlement.invoice_received_at = received_at or timezone.now()
    settlement.save(update_fields=[
        'carrier_invoice_no', 'invoice_received_at', 'updated_at',
    ])
    return settlement


def apply_freight_action(settlement, action, operator=None, **payload):
    action = (action or '').strip()
    if action == 'confirm':
        return confirm_freight_settlement(settlement, operator=operator)
    if action in ('pay', 'paid'):
        return pay_freight_settlement(settlement, operator=operator)
    if action == 'void':
        return void_freight_settlement(settlement, operator=operator)
    if action == 'invoice':
        return record_freight_invoice(
            settlement, invoice_no=payload.get('invoice_no'),
            received_at=payload.get('invoice_received_at'), operator=operator,
        )
    raise ValueError(f'未知运费结算动作：{action}')


# ---------------------------------------------------------------------------
# T4 竞拍
# ---------------------------------------------------------------------------


def auction_lot_deposit(lot):
    """标的应缴保证金：自定义金额优先，否则 数量×起拍价×场次比例。"""
    if dec(lot.deposit_amount) > 0:
        return q_money(lot.deposit_amount)
    ratio = dec(lot.auction.deposit_ratio)
    if ratio <= 0:
        return Decimal('0')
    return q_money(dec(lot.qty) * dec(lot.start_price) * ratio / Decimal('100'))


def _validate_auction(auction):
    if not (auction.title or '').strip():
        raise ValueError('竞拍场次名称不能为空')
    if auction.mode not in Auction.Mode.values:
        raise ValueError('竞价方式只能是英式增价或密封报价')
    if auction.end_at is None or auction.start_at is None:
        raise ValueError('竞拍开始/截止时间不能为空')
    if auction.end_at <= auction.start_at:
        raise ValueError('截止时间必须晚于开始时间')
    ratio = dec(auction.deposit_ratio)
    if ratio < 0 or ratio > 100:
        raise ValueError('保证金比例须在 0–100 之间')
    if auction.extension_window_minutes < 0 or auction.extension_minutes < 0:
        raise ValueError('延时窗口与顺延时长不能为负')


def _normalize_auction_lots(rows):
    if not rows:
        raise ValueError('竞拍场次至少需要一个标的')
    prepared = []
    for seq, row in enumerate(rows, start=1):
        sku = row.get('sku')
        if sku is None:
            raise ValueError(f'第 {seq} 个标的缺少物料')
        qty = dec(row.get('qty'))
        if qty <= 0:
            raise ValueError(f'第 {seq} 个标的数量必须大于 0')
        uom = row.get('uom') or sku.product.uom
        if uom is None:
            raise ValueError(f'第 {seq} 个标的缺少计量单位')
        start_price = dec(row.get('start_price'))
        if start_price <= 0:
            raise ValueError(f'第 {seq} 个标的起拍价必须大于 0')
        min_increment = dec(row.get('min_increment'))
        if min_increment < 0:
            raise ValueError(f'第 {seq} 个标的最小加价幅度不能为负')
        buy_now = dec(row.get('buy_now_price'))
        reserve = dec(row.get('reserve_price'))
        if buy_now and buy_now < start_price:
            raise ValueError(f'第 {seq} 个标的一口价不能低于起拍价')
        if reserve and reserve < start_price:
            raise ValueError(f'第 {seq} 个标的保留价不能低于起拍价')
        deposit_amount = dec(row.get('deposit_amount'))
        if deposit_amount < 0:
            raise ValueError(f'第 {seq} 个标的保证金不能为负')
        prepared.append({
            'line_no': row.get('line_no') or seq,
            'sku': sku,
            'qty': q_qty(qty),
            'uom': uom,
            'qty_base': q_qty(convert_to_base(qty, uom, sku.product)),
            'start_price': q_price(start_price),
            'min_increment': q_price(min_increment),
            'buy_now_price': q_price(buy_now),
            'reserve_price': q_price(reserve),
            'deposit_amount': q_money(deposit_amount),
            'status': AuctionLot.Status.DRAFT,
        })
    line_nos = [row['line_no'] for row in prepared]
    if len(set(line_nos)) != len(line_nos):
        raise ValueError('标的序号不能重复')
    return prepared


@transaction.atomic
def create_auction(*, title, start_at, end_at, currency, lots, mode='english',
                   deposit_ratio=10, extension_window_minutes=3,
                   extension_minutes=3, note='', operator=None):
    auction = Auction(
        code=next_number('trade_auction'), title=(title or '').strip(),
        mode=mode, start_at=start_at, end_at=end_at, currency=currency,
        deposit_ratio=dec(deposit_ratio),
        extension_window_minutes=extension_window_minutes or 0,
        extension_minutes=extension_minutes or 0,
        status=Auction.Status.DRAFT, note=note, created_by=operator,
        **scope_kwargs(Auction, operator),
    )
    _validate_auction(auction)
    auction.save()
    for row in _normalize_auction_lots(lots):
        AuctionLot.objects.create(auction=auction, **row)
    return auction


@transaction.atomic
def update_auction(auction, *, title=None, mode=None, start_at=None, end_at=None,
                   currency=None, deposit_ratio=None, extension_window_minutes=None,
                   extension_minutes=None, note=None):
    auction = Auction.objects.select_for_update().get(pk=auction.pk)
    if not auction.is_editable:
        raise ValueError('只有草稿场次可以修改')
    for name, value in (
        ('title', title), ('mode', mode), ('start_at', start_at),
        ('end_at', end_at), ('currency', currency),
        ('deposit_ratio', deposit_ratio),
        ('extension_window_minutes', extension_window_minutes),
        ('extension_minutes', extension_minutes), ('note', note),
    ):
        if value is not None:
            setattr(auction, name, value.strip() if name == 'title' else value)
    if auction.title is not None:
        auction.title = auction.title.strip()
    if deposit_ratio is not None:
        auction.deposit_ratio = dec(deposit_ratio)
    _validate_auction(auction)
    auction.save()
    return auction


@transaction.atomic
def delete_auction(auction):
    auction = Auction.objects.select_for_update().get(pk=auction.pk)
    if not auction.is_editable:
        raise ValueError('只有草稿场次可以删除')
    auction.delete()


@transaction.atomic
def create_auction_lot(auction, *, sku, qty, start_price, uom=None,
                       min_increment=0, buy_now_price=0, reserve_price=0,
                       deposit_amount=0, line_no=None):
    auction = Auction.objects.select_for_update().get(pk=auction.pk)
    if not auction.is_editable:
        raise ValueError('只有草稿场次可以维护标的')
    if line_no is None:
        line_no = (auction.lots.order_by('-line_no').values_list('line_no', flat=True)
                   .first() or 0) + 1
    if auction.lots.filter(line_no=line_no).exists():
        raise ValueError(f'标的序号 {line_no} 已存在')
    rows = _normalize_auction_lots([{
        'line_no': line_no, 'sku': sku, 'qty': qty, 'uom': uom,
        'start_price': start_price, 'min_increment': min_increment,
        'buy_now_price': buy_now_price, 'reserve_price': reserve_price,
        'deposit_amount': deposit_amount,
    }])
    return AuctionLot.objects.create(auction=auction, **rows[0])


@transaction.atomic
def update_auction_lot(lot, **fields):
    lot = AuctionLot.objects.select_for_update().select_related('auction').get(pk=lot.pk)
    if not lot.auction.is_editable:
        raise ValueError('只有草稿场次的标的可以修改')
    merged = {
        'sku': fields.get('sku') or lot.sku,
        'qty': fields.get('qty', lot.qty),
        'uom': fields.get('uom') or lot.uom,
        'start_price': fields.get('start_price', lot.start_price),
        'min_increment': fields.get('min_increment', lot.min_increment),
        'buy_now_price': fields.get('buy_now_price', lot.buy_now_price),
        'reserve_price': fields.get('reserve_price', lot.reserve_price),
        'deposit_amount': fields.get('deposit_amount', lot.deposit_amount),
    }
    row = _normalize_auction_lots([{**merged, 'line_no': lot.line_no}])[0]
    for name, value in row.items():
        setattr(lot, name, value)
    lot.save()
    return lot


@transaction.atomic
def delete_auction_lot(lot):
    lot = AuctionLot.objects.select_for_update().select_related('auction').get(pk=lot.pk)
    if not lot.auction.is_editable:
        raise ValueError('只有草稿场次的标的可以删除')
    lot.delete()


@transaction.atomic
def publish_auction(auction, operator=None):
    auction = Auction.objects.select_for_update().get(pk=auction.pk)
    if auction.status != Auction.Status.DRAFT:
        raise ValueError('只有草稿场次可以发布')
    if not auction.lots.exists():
        raise ValueError('竞拍场次至少需要一个标的')
    auction.status = Auction.Status.PUBLISHED
    auction.published_at = timezone.now()
    auction.save(update_fields=['status', 'published_at', 'updated_at'])
    return auction


@transaction.atomic
def start_auction(auction, operator=None):
    auction = Auction.objects.select_for_update().get(pk=auction.pk)
    if auction.status not in (Auction.Status.PUBLISHED, Auction.Status.BIDDING):
        raise ValueError('只有已发布场次可以开始竞价')
    now = timezone.now()
    if now < auction.start_at:
        raise ValueError('未到竞拍开始时间')
    if auction.status == Auction.Status.BIDDING:
        return auction
    auction.status = Auction.Status.BIDDING
    auction.save(update_fields=['status', 'updated_at'])
    auction.lots.filter(status=AuctionLot.Status.DRAFT).update(
        status=AuctionLot.Status.ACTIVE,
    )
    return auction


@transaction.atomic
def cancel_auction(auction, operator=None):
    auction = Auction.objects.select_for_update().get(pk=auction.pk)
    if auction.status not in (
        Auction.Status.DRAFT, Auction.Status.PUBLISHED, Auction.Status.BIDDING,
    ):
        raise ValueError('草稿/已发布/竞价中的场次可以取消')
    now = timezone.now()
    auction.status = Auction.Status.CANCELLED
    auction.save(update_fields=['status', 'updated_at'])
    auction.lots.exclude(status=AuctionLot.Status.SOLD).update(
        status=AuctionLot.Status.CANCELLED,
    )
    auction.lots.filter(status=AuctionLot.Status.SOLD).update(
        status=AuctionLot.Status.CANCELLED,
    )
    AuctionBid.objects.filter(
        lot__auction=auction,
        status__in=[AuctionBid.Status.VALID, AuctionBid.Status.WON],
    ).update(status=AuctionBid.Status.LOST)
    auction.auction_deposits.filter(status=AuctionDeposit.Status.PAID).update(
        status=AuctionDeposit.Status.REFUNDED, refunded_at=now,
    )
    return auction


@transaction.atomic
def create_auction_deposit(lot, *, partner, amount=None, note='', operator=None):
    lot = AuctionLot.objects.select_for_update().select_related(
        'auction', 'sku__product', 'uom',
    ).get(pk=lot.pk)
    auction = Auction.objects.select_for_update().get(pk=lot.auction_id)
    if not auction.is_biddable:
        raise ValueError('只有已发布/竞价中的场次可以登记保证金')
    if lot.status not in (AuctionLot.Status.DRAFT, AuctionLot.Status.ACTIVE):
        raise ValueError('该标的已成交或已停止竞价')
    if partner.type not in (
        BusinessPartner.Type.CUSTOMER, BusinessPartner.Type.BOTH,
    ) or not partner.is_active:
        raise ValueError('仅有效客户可以缴纳保证金')
    if lot.deposits.filter(partner=partner).exists():
        raise ValueError('该客户已登记此标的保证金')
    amount = auction_lot_deposit(lot) if amount in (None, '') else q_money(amount)
    if amount <= 0:
        raise ValueError('保证金金额必须大于 0')
    return AuctionDeposit.objects.create(
        auction=auction, lot=lot, partner=partner, amount=amount,
        status=AuctionDeposit.Status.PENDING, note=note, created_by=operator,
    )


@transaction.atomic
def pay_auction_deposit(deposit, operator=None):
    deposit = AuctionDeposit.objects.select_for_update().get(pk=deposit.pk)
    if deposit.status != AuctionDeposit.Status.PENDING:
        raise ValueError('只有待缴纳的保证金可以登记缴纳')
    deposit.status = AuctionDeposit.Status.PAID
    deposit.paid_at = timezone.now()
    deposit.save(update_fields=['status', 'paid_at', 'updated_at'])
    return deposit


@transaction.atomic
def refund_auction_deposit(deposit, operator=None):
    deposit = AuctionDeposit.objects.select_for_update().get(pk=deposit.pk)
    if deposit.status != AuctionDeposit.Status.PAID:
        raise ValueError('只有已缴纳的保证金可以退还')
    deposit.status = AuctionDeposit.Status.REFUNDED
    deposit.refunded_at = timezone.now()
    deposit.save(update_fields=['status', 'refunded_at', 'updated_at'])
    return deposit


@transaction.atomic
def forfeit_auction_deposit(deposit, operator=None):
    deposit = AuctionDeposit.objects.select_for_update().get(pk=deposit.pk)
    if deposit.status != AuctionDeposit.Status.PAID:
        raise ValueError('只有已缴纳的保证金可以没收')
    deposit.status = AuctionDeposit.Status.FORFEITED
    deposit.save(update_fields=['status', 'updated_at'])
    return deposit


def apply_auction_deposit_action(deposit, action, operator=None):
    action = (action or '').strip()
    if action in ('pay', 'paid'):
        return pay_auction_deposit(deposit, operator=operator)
    if action in ('refund', 'refunded'):
        return refund_auction_deposit(deposit, operator=operator)
    if action in ('forfeit', 'forfeited'):
        return forfeit_auction_deposit(deposit, operator=operator)
    raise ValueError(f'未知保证金动作：{action}')


def auction_deposit_required(lot, partner):
    """取客户在本标的的有效保证金；按需缴纳时余额不足即拒绝出价。"""
    if auction_lot_deposit(lot) <= 0:
        return None
    deposit = lot.deposits.filter(
        partner=partner, status=AuctionDeposit.Status.PAID,
    ).first()
    if deposit is None:
        raise ValueError('请先缴纳该标的保证金再出价')
    return deposit


@transaction.atomic
def place_bid(lot, *, partner, price, qty=None, operator=None):
    lot = AuctionLot.objects.select_for_update().select_related(
        'auction', 'sku__product', 'uom',
    ).get(pk=lot.pk)
    auction = Auction.objects.select_for_update().get(pk=lot.auction_id)
    now = timezone.now()
    if auction.status == Auction.Status.PUBLISHED:
        if now < auction.start_at:
            raise ValueError('竞拍尚未开始')
        auction.status = Auction.Status.BIDDING
        auction.save(update_fields=['status', 'updated_at'])
        auction.lots.filter(status=AuctionLot.Status.DRAFT).update(
            status=AuctionLot.Status.ACTIVE,
        )
    elif auction.status != Auction.Status.BIDDING:
        raise ValueError('当前场次不在竞价中')
    if now >= auction.end_at:
        raise ValueError('竞拍已截止，不能再出价')
    lot.refresh_from_db(fields=['status'])
    if lot.status != AuctionLot.Status.ACTIVE:
        raise ValueError('该标的已成交或已停止竞价')
    if partner.type not in (
        BusinessPartner.Type.CUSTOMER, BusinessPartner.Type.BOTH,
    ) or not partner.is_active:
        raise ValueError('仅有效客户可以出价')
    deposit = auction_deposit_required(lot, partner)
    price = dec(price)
    if price <= 0:
        raise ValueError('报价必须大于 0')
    qty = dec(lot.qty) if qty in (None, '') else dec(qty)
    if q_qty(qty) != q_qty(lot.qty):
        raise ValueError('本次竞拍按整标出价，数量须等于标的数量')
    if price < dec(lot.start_price):
        raise ValueError(f'报价不得低于起拍价 {lot.start_price}')
    if auction.mode == Auction.Mode.SEALED:
        if lot.bids.filter(
            partner=partner, status=AuctionBid.Status.VALID,
        ).exists():
            raise ValueError('密封报价每个客户仅可出价一次')
    else:
        highest = lot.bids.filter(
            status__in=[AuctionBid.Status.VALID, AuctionBid.Status.WON],
        ).order_by('-price', 'created_at', 'id').first()
        if highest is not None:
            step = dec(lot.min_increment)
            floor = dec(highest.price) + step
            if price < floor:
                raise ValueError(f'英式竞价报价至少为 {floor}')
    buy_now_hit = bool(lot.buy_now_price) and price >= dec(lot.buy_now_price)
    if buy_now_hit:
        price = q_price(lot.buy_now_price)
    bid = AuctionBid.objects.create(
        lot=lot, partner=partner, price=q_price(price), qty=q_qty(qty),
        deposit=deposit, status=AuctionBid.Status.VALID, created_by=operator,
    )
    if auction.mode == Auction.Mode.ENGLISH:
        lot.bids.filter(status=AuctionBid.Status.VALID).exclude(pk=bid.pk).update(
            status=AuctionBid.Status.OUTBID,
        )
    if (auction.mode == Auction.Mode.ENGLISH and auction.extension_minutes
            and now < auction.end_at):
        if auction.end_at - now <= timedelta(
            minutes=auction.extension_window_minutes or 0,
        ):
            auction.end_at = auction.end_at + timedelta(
                minutes=auction.extension_minutes,
            )
            auction.save(update_fields=['end_at', 'updated_at'])
    if buy_now_hit:
        _close_lot(lot, bid, operator=operator)
    return bid


def _close_lot(lot, bid, operator=None):
    """标的成交：生成待授标结果，其余有效报价判负。"""
    lot.status = AuctionLot.Status.SOLD
    lot.save(update_fields=['status', 'updated_at'])
    bid.status = AuctionBid.Status.WON
    bid.save(update_fields=['status'])
    lot.bids.filter(status=AuctionBid.Status.VALID).exclude(pk=bid.pk).update(
        status=AuctionBid.Status.LOST,
    )
    result, _created = AuctionResult.objects.update_or_create(
        lot=lot,
        defaults={
            'winner': bid.partner, 'deal_price': bid.price, 'deal_qty': lot.qty,
            'status': AuctionResult.Status.PENDING, 'created_by': operator,
        },
    )
    return result


@transaction.atomic
def close_auction(auction, operator=None):
    auction = Auction.objects.select_for_update().get(pk=auction.pk)
    if auction.status not in (Auction.Status.PUBLISHED, Auction.Status.BIDDING):
        raise ValueError('只有已发布/竞价中的场次可以截标')
    now = timezone.now()
    auction.status = Auction.Status.CLOSED
    auction.closed_at = now
    auction.save(update_fields=['status', 'closed_at', 'updated_at'])
    lots = auction.lots.select_related('sku__product', 'uom').filter(
        status__in=[AuctionLot.Status.DRAFT, AuctionLot.Status.ACTIVE],
    )
    for lot in lots:
        best = lot.bids.filter(status=AuctionBid.Status.VALID).order_by(
            '-price', 'created_at', 'id',
        ).first()
        if best is not None and (
            not lot.reserve_price or dec(best.price) >= dec(lot.reserve_price)
        ):
            _close_lot(lot, best, operator=operator)
        else:
            lot.status = AuctionLot.Status.UNSOLD
            lot.save(update_fields=['status', 'updated_at'])
            lot.bids.filter(status=AuctionBid.Status.VALID).update(
                status=AuctionBid.Status.LOST,
            )
    return auction


@transaction.atomic
def award_auction(auction, operator=None):
    auction = Auction.objects.select_for_update().get(pk=auction.pk)
    if auction.status != Auction.Status.CLOSED:
        raise ValueError('只有已截标的场次可以授标')
    results = list(AuctionResult.objects.select_for_update().select_related(
        'lot__sku__product', 'lot__uom', 'winner',
    ).filter(lot__auction=auction, status=AuctionResult.Status.PENDING))
    if not results:
        raise ValueError('没有可授标的成交结果')
    now = timezone.now()
    for result in results:
        lot = result.lot
        deposit = lot.deposits.filter(partner=result.winner).first()
        contract = create_contract(
            partner=result.winner, contract_type=TradeContract.ContractType.AUCTION,
            sign_date=timezone.localdate(), currency=auction.currency, uom=lot.uom,
            lines=[{'sku': lot.sku, 'qty': lot.qty, 'uom': lot.uom,
                    'fixed_price': result.deal_price}],
            pricing_mode=TradeContract.PricingMode.FIXED,
            deposit_required=bool(deposit and dec(deposit.amount) > 0),
            deposit_amount=(deposit.amount if deposit else 0),
            note=f'竞拍成交 {auction.code} 标的 {lot.line_no}',
            operator=operator,
        )
        if deposit is not None:
            Deposit.objects.create(
                contract=contract, direction=Deposit.Direction.RECEIVE,
                amount=deposit.amount, due_date=timezone.localdate(),
                status=Deposit.Status.RECEIVED
                if deposit.status in (AuctionDeposit.Status.PAID,
                                      AuctionDeposit.Status.CONVERTED)
                else Deposit.Status.PENDING,
                received_at=deposit.paid_at,
                note=f'竞拍保证金转入 {auction.code}',
            )
            deposit.status = AuctionDeposit.Status.CONVERTED
            deposit.save(update_fields=['status', 'updated_at'])
        result.contract = contract
        result.status = AuctionResult.Status.AWARDED
        result.awarded_at = now
        result.save(update_fields=['contract', 'status', 'awarded_at', 'updated_at'])
    auction.status = Auction.Status.AWARDED
    auction.awarded_at = now
    auction.save(update_fields=['status', 'awarded_at', 'updated_at'])
    return auction


def apply_auction_action(auction, action, operator=None):
    action = (action or '').strip()
    if action == 'publish':
        return publish_auction(auction, operator=operator)
    if action == 'start':
        return start_auction(auction, operator=operator)
    if action == 'close':
        return close_auction(auction, operator=operator)
    if action == 'award':
        return award_auction(auction, operator=operator)
    if action == 'cancel':
        return cancel_auction(auction, operator=operator)
    raise ValueError(f'未知竞拍动作：{action}')


# ---------------------------------------------------------------------------
# T5 长协执行 / 指数采样 / 暂定价补差 / 报表
# ---------------------------------------------------------------------------

def _month_bounds(period):
    """把 YYYY-MM 转成自然月首末日。"""
    text = (period or '').strip()
    parts = text.split('-')
    if len(parts) != 2:
        raise ValueError('结算期格式应为 YYYY-MM')
    try:
        year, month = int(parts[0]), int(parts[1])
    except (TypeError, ValueError):
        raise ValueError('结算期格式应为 YYYY-MM')
    if month < 1 or month > 12:
        raise ValueError('结算期月份必须在 1–12')
    last = calendar.monthrange(year, month)[1]
    return date(year, month, 1), date(year, month, last)


def sampling_window(contract, *, period=None, start=None, end=None):
    """解析指数采样窗口：优先显式起止日，否则按结算期自然月。"""
    if start is None and end is None:
        if not period:
            raise ValueError('请提供结算期或采样起止日期')
        return _month_bounds(period)
    if start is None:
        start = end
    if end is None:
        end = start
    if start > end:
        raise ValueError('采样开始日期不能晚于结束日期')
    return start, end


def _contract_delivery_dates(contract, start, end):
    return list(
        DeliveryOrder.objects.filter(
            contract=contract, doc_date__gte=start, doc_date__lte=end,
        ).exclude(status=DeliveryOrder.Status.CANCELLED)
        .values_list('doc_date', flat=True)
    )


def sample_average_for(contract, index, start, end, *, delivery_dates=None):
    """按合同采样口径取窗口均价。返回 (均价, 样本数)。"""
    if start > end:
        raise ValueError('采样开始日期不能晚于结束日期')
    basis = contract.sampling_basis or TradeContract.SamplingBasis.NATURAL
    quotes = list(
        PriceQuote.objects.filter(
            index=index, status=PriceQuote.Status.CONFIRMED,
            quote_date__gte=start, quote_date__lte=end,
        ).values_list('quote_date', 'price')
    )
    if basis == TradeContract.SamplingBasis.WORKDAY:
        quotes = [(day, price) for day, price in quotes if day.weekday() < 5]
        if not quotes:
            raise ValueError(
                f'指数「{index.code}」在 {start}~{end} 无工作日行情'
            )
    elif basis == TradeContract.SamplingBasis.DELIVERY:
        dates = delivery_dates
        if dates is None:
            dates = _contract_delivery_dates(contract, start, end)
        dates = {day for day in dates if start <= day <= end}
        if not dates:
            raise ValueError(f'{start}~{end} 内没有提货记录，无法按提货日采样')
        quotes = [(day, price) for day, price in quotes if day in dates]
        if not quotes:
            raise ValueError(
                f'指数「{index.code}」在提货日没有已确认行情'
            )
    if not quotes:
        raise ValueError(
            f'指数「{index.code}」在 {start}~{end} 无已确认行情'
        )
    avg = sum((price for _, price in quotes), Decimal('0')) / Decimal(len(quotes))
    return q_price(avg), len(quotes)


def line_final_price(contract, line, *, start, end, delivery_dates=None):
    """浮动/暂定价行的指数终价与采样信息。"""
    index = effective_value(line, 'price_index', contract)
    if index is None:
        raise ValueError(f'行 {line.line_no} 缺少基准价指数，无法计算终价')
    avg, count = sample_average_for(
        contract, index, start, end, delivery_dates=delivery_dates,
    )
    premium = dec(effective_value(line, 'premium', contract))
    return {
        'index': index, 'index_price': avg, 'premium': q_price(premium),
        'unit_price': q_price(avg + premium), 'quote_count': count,
    }


def sampling_preview(contract, *, period=None, start=None, end=None):
    """采样窗口预览：逐行给出指数均价、升贴水与终价。"""
    start, end = sampling_window(contract, period=period, start=start, end=end)
    delivery_dates = None
    if contract.sampling_basis == TradeContract.SamplingBasis.DELIVERY:
        delivery_dates = _contract_delivery_dates(contract, start, end)
    rows = []
    for line in contract.lines.select_related('sku__product').order_by('line_no', 'id'):
        mode = effective_mode(line, contract)
        row = {
            'line_no': line.line_no, 'sku_code': line.sku.code,
            'sku_name': line.sku.product.title, 'mode': mode,
            'window_start': start, 'window_end': end,
        }
        if mode not in (TradeContract.PricingMode.FLOATING,
                       TradeContract.PricingMode.PENDING):
            row.update({'applicable': False, 'unit_price': None,
                        'index_code': '', 'index_price': None,
                        'premium': None, 'quote_count': 0})
            rows.append(row)
            continue
        try:
            info = line_final_price(
                contract, line, start=start, end=end,
                delivery_dates=delivery_dates,
            )
        except ValueError as exc:
            row.update({'applicable': True, 'error': str(exc),
                        'unit_price': None, 'index_code': '',
                        'index_price': None, 'premium': None, 'quote_count': 0})
            rows.append(row)
            continue
        row.update({
            'applicable': True, 'error': '',
            'index_code': info['index'].code,
            'index_price': info['index_price'],
            'premium': info['premium'],
            'unit_price': info['unit_price'],
            'quote_count': info['quote_count'],
        })
        rows.append(row)
    return {
        'contract': contract.doc_no, 'sampling_basis': contract.sampling_basis,
        'window_start': start, 'window_end': end, 'rows': rows,
    }


def _period_sequence(start_period, end_period):
    start_year, start_month = _period_bounds(start_period)
    end_year, end_month = _period_bounds(end_period)
    periods = []
    year, month = start_year, start_month
    while (year, month) <= (end_year, end_month):
        periods.append(f'{year:04d}-{month:02d}')
        month += 1
        if month > 12:
            year += 1
            month = 1
    if not periods:
        raise ValueError('起始计划期不能晚于结束计划期')
    return periods


def _period_bounds(period):
    text = (period or '').strip()
    parts = text.split('-')
    if len(parts) != 2:
        raise ValueError('计划期格式应为 YYYY-MM')
    try:
        year, month = int(parts[0]), int(parts[1])
    except (TypeError, ValueError):
        raise ValueError('计划期格式应为 YYYY-MM')
    if month < 1 or month > 12:
        raise ValueError('计划期月份必须在 1–12')
    return year, month


@transaction.atomic
def generate_long_term_plans(contract, *, start_period=None, end_period=None,
                             monthly_qty=None, note='', operator=None):
    """长协月度计划：按合同有效期/指定区间自动均摊剩余总量，可手工改量。"""
    contract = TradeContract.objects.select_for_update().get(pk=contract.pk)
    if contract.contract_type != TradeContract.ContractType.LONG_TERM:
        raise ValueError('只有年度长协合同可以自动生成月度计划')
    _ensure_contract_executable(contract)
    if not contract.valid_from or not contract.valid_to:
        raise ValueError('长协合同需要填写生效日期与失效日期')
    start_period = (start_period or contract.valid_from.strftime('%Y-%m')).strip()
    end_period = (end_period or contract.valid_to.strftime('%Y-%m')).strip()
    periods = _period_sequence(start_period, end_period)
    existing = set(
        contract.delivery_plans.filter(period__in=periods)
        .exclude(status=DeliveryPlan.Status.CANCELLED)
        .values_list('period', flat=True)
    )
    missing = [period for period in periods if period not in existing]
    if not missing:
        raise ValueError('所选月份均已有提货计划')
    committed = plan_committed_qty(contract)
    remaining = dec(contract.total_qty) - committed
    if remaining <= 0:
        raise ValueError('合同总量已全部排入计划')
    if monthly_qty is not None:
        per_month = q_qty(monthly_qty)
        if per_month <= 0:
            raise ValueError('每月计划量必须大于 0')
    else:
        per_month = q_qty(remaining / Decimal(len(missing)))
    plans = []
    allocated = Decimal('0')
    for index, period in enumerate(missing):
        if monthly_qty is not None:
            qty = per_month
        elif index == len(missing) - 1:
            qty = q_qty(remaining - allocated)
        else:
            qty = per_month
        if qty <= 0:
            continue
        year, month = _period_bounds(period)
        planned_date = date(year, month, calendar.monthrange(year, month)[1])
        plan = create_delivery_plan(
            contract, period=period, planned_qty=qty, planned_date=planned_date,
            note=note or '长协自动均摊', operator=operator,
        )
        plans.append(plan)
        allocated += qty
    return plans


def contract_execution(contract):
    """合同执行摘要：合同量、计划量、实提量、结算额与长协滞后预警。"""
    today = timezone.localdate()
    orders = contract.delivery_orders.exclude(status=DeliveryOrder.Status.CANCELLED)
    delivered = Decimal('0')
    for order in orders.only('actual_qty', 'uom_id', 'status'):
        if dec(order.actual_qty) <= 0:
            continue
        delivered += dec(convert_quantity(order.actual_qty, order.uom, contract.uom))
    delivered = q_qty(delivered)
    planned = q_qty(sum(
        (dec(plan.planned_qty) for plan in contract.delivery_plans.exclude(
            status=DeliveryPlan.Status.CANCELLED,
        )), Decimal('0'),
    ))
    total = q_qty(contract.total_qty)
    settlements = contract.settlements.exclude(status=Settlement.Status.VOIDED)
    settled_amount = q_money(sum(
        (dec(row.final_amount) for row in settlements.only('final_amount')),
        Decimal('0'),
    ))
    remaining = q_qty(total - delivered)
    execution_pct = round(float(delivered / total * 100), 2) if total else 0.0
    planned_pct = round(float(planned / total * 100), 2) if total else 0.0
    months_total = months_elapsed = None
    expected_qty = gap = None
    behind = False
    if contract.contract_type == TradeContract.ContractType.LONG_TERM \
            and contract.valid_from and contract.valid_to:
        months_total = (
            (contract.valid_to.year - contract.valid_from.year) * 12
            + contract.valid_to.month - contract.valid_from.month + 1
        )
        if today < contract.valid_from:
            months_elapsed = 0
        elif today > contract.valid_to:
            months_elapsed = months_total
        else:
            months_elapsed = (
                (today.year - contract.valid_from.year) * 12
                + today.month - contract.valid_from.month + 1
            )
        expected_qty = q_qty(
            total * Decimal(months_elapsed) / Decimal(months_total)
        )
        gap = q_qty(delivered - expected_qty)
        behind = (
            contract.status in (TradeContract.Status.ACTIVE,
                                TradeContract.Status.EXECUTING)
            and gap < 0
        )
    return {
        'contract_id': contract.pk, 'doc_no': contract.doc_no,
        'partner_id': contract.partner_id, 'partner_name': contract.partner.name,
        'contract_type': contract.contract_type,
        'contract_type_display': contract.get_contract_type_display(),
        'status': contract.status, 'status_display': contract.get_status_display(),
        'sign_date': contract.sign_date, 'valid_from': contract.valid_from,
        'valid_to': contract.valid_to, 'uom_symbol': contract.uom.symbol,
        'total_qty': total, 'planned_qty': planned,
        'delivered_qty': delivered, 'remaining_qty': remaining,
        'execution_pct': execution_pct, 'planned_pct': planned_pct,
        'settled_amount': settled_amount,
        'months_total': months_total, 'months_elapsed': months_elapsed,
        'expected_qty': expected_qty, 'gap_qty': gap, 'behind': behind,
    }


def _report_contract_qs(*, contract_type=None, status=None, partner_id=None,
                        date_from=None, date_to=None):
    qs = TradeContract.objects.select_related(
        'partner', 'currency', 'uom',
    ).exclude(status=TradeContract.Status.TERMINATED)
    if contract_type:
        qs = qs.filter(contract_type__in=contract_type)
    if status:
        qs = qs.filter(status__in=status)
    if partner_id:
        qs = qs.filter(partner_id=partner_id)
    if date_from:
        qs = qs.filter(sign_date__gte=date_from)
    if date_to:
        qs = qs.filter(sign_date__lte=date_to)
    return qs


def report_execution(*, contract_type=None, status=None, partner_id=None,
                     date_from=None, date_to=None, limit=200):
    qs = _report_contract_qs(
        contract_type=contract_type, status=status, partner_id=partner_id,
        date_from=date_from, date_to=date_to,
    ).order_by('-sign_date', '-id')[:limit]
    rows = [contract_execution(contract) for contract in qs]
    return {
        'count': len(rows),
        'totals': {
            'total_qty': q_qty(sum((dec(row['total_qty']) for row in rows), Decimal('0'))),
            'planned_qty': q_qty(sum((dec(row['planned_qty']) for row in rows), Decimal('0'))),
            'delivered_qty': q_qty(sum((dec(row['delivered_qty']) for row in rows), Decimal('0'))),
            'settled_amount': q_money(sum(
                (dec(row['settled_amount']) for row in rows), Decimal('0'),
            )),
            'behind_count': sum(1 for row in rows if row['behind']),
        },
        'results': rows,
    }


def report_weigh(*, contract_id=None, date_from=None, date_to=None, limit=200):
    from django.db.models import Sum

    qs = DeliveryOrder.objects.select_related(
        'contract', 'sku__product', 'uom',
    ).exclude(status=DeliveryOrder.Status.CANCELLED)
    if contract_id:
        qs = qs.filter(contract_id=contract_id)
    if date_from:
        qs = qs.filter(doc_date__gte=date_from)
    if date_to:
        qs = qs.filter(doc_date__lte=date_to)
    qs = qs.order_by('-doc_date', '-id')[:limit]
    rows = []
    for order in qs:
        planned = dec(order.planned_qty)
        actual = dec(order.actual_qty)
        variance = q_qty(actual - planned)
        pct = round(float(variance / planned * 100), 2) if planned else 0.0
        net = order.weigh_tickets.filter(
            status=WeighTicket.Status.CONFIRMED,
        ).aggregate(total=Sum('net_weight'))['total'] or Decimal('0')
        rows.append({
            'delivery_order_id': order.pk, 'doc_no': order.doc_no,
            'doc_date': order.doc_date,
            'contract_id': order.contract_id,
            'contract_no': order.contract.doc_no,
            'sku_code': order.sku.code, 'sku_name': order.sku.product.title,
            'uom_symbol': order.uom.symbol, 'status': order.status,
            'status_display': order.get_status_display(),
            'planned_qty': q_qty(planned), 'actual_qty': q_qty(actual),
            'net_weight': q_qty(net),
            'variance_qty': variance, 'variance_pct': pct,
        })
    return {
        'count': len(rows),
        'totals': {
            'planned_qty': q_qty(sum((dec(row['planned_qty']) for row in rows), Decimal('0'))),
            'actual_qty': q_qty(sum((dec(row['actual_qty']) for row in rows), Decimal('0'))),
            'net_weight': q_qty(sum((dec(row['net_weight']) for row in rows), Decimal('0'))),
        },
        'results': rows,
    }


def report_quality(*, contract_id=None, date_from=None, date_to=None, limit=200):
    qs = QualityInspection.objects.select_related(
        'delivery_order__contract', 'delivery_order__sku__product', 'standard',
    ).filter(status__in=[
        QualityInspection.Status.CONFIRMED, QualityInspection.Status.REJECTED,
    ])
    if contract_id:
        qs = qs.filter(delivery_order__contract_id=contract_id)
    if date_from:
        qs = qs.filter(delivery_order__doc_date__gte=date_from)
    if date_to:
        qs = qs.filter(delivery_order__doc_date__lte=date_to)
    qs = qs.order_by('-id')[:limit]
    rows = []
    for inspection in qs:
        order = inspection.delivery_order
        rows.append({
            'inspection_id': inspection.pk,
            'inspection_no': inspection.inspection_no,
            'delivery_no': order.doc_no, 'doc_date': order.doc_date,
            'contract_id': order.contract_id, 'contract_no': order.contract.doc_no,
            'sku_code': order.sku.code, 'sku_name': order.sku.product.title,
            'standard_name': inspection.standard.name if inspection.standard else '',
            'conclusion': inspection.conclusion,
            'conclusion_display': inspection.get_conclusion_display(),
            'adjust_amount': q_money(inspection.adjust_amount),
        })
    return {
        'count': len(rows),
        'totals': {
            'adjust_amount': q_money(sum(
                (dec(row['adjust_amount']) for row in rows), Decimal('0'),
            )),
            'penalty_count': sum(
                1 for row in rows if dec(row['adjust_amount']) < 0
            ),
        },
        'results': rows,
    }


def report_freight_margin(*, contract_id=None, date_from=None, date_to=None,
                          limit=200):
    from django.db.models import Sum

    qs = Settlement.objects.select_related(
        'contract', 'partner', 'currency',
    ).exclude(status=Settlement.Status.VOIDED)
    if contract_id:
        qs = qs.filter(contract_id=contract_id)
    if date_from:
        qs = qs.filter(doc_date__gte=date_from)
    if date_to:
        qs = qs.filter(doc_date__lte=date_to)
    qs = qs.order_by('-doc_date', '-id')[:limit]
    rows = []
    for settlement in qs:
        freight_cost = TransportOrder.objects.filter(
            delivery_order__contract_id=settlement.contract_id,
        ).exclude(status=TransportOrder.Status.CANCELLED).aggregate(
            total=Sum('freight_amount'),
        )['total'] or Decimal('0')
        final_amount = dec(settlement.final_amount)
        rows.append({
            'settlement_id': settlement.pk, 'doc_no': settlement.doc_no,
            'doc_date': settlement.doc_date, 'period': settlement.period,
            'contract_id': settlement.contract_id,
            'contract_no': settlement.contract.doc_no,
            'partner_id': settlement.partner_id,
            'partner_name': settlement.partner.name,
            'status': settlement.status,
            'status_display': settlement.get_status_display(),
            'amount': q_money(settlement.amount),
            'quality_adjust': q_money(settlement.quality_adjust),
            'freight_adjust': q_money(settlement.freight_adjust),
            'other_adjust': q_money(settlement.other_adjust),
            'final_amount': q_money(final_amount),
            'freight_cost': q_money(freight_cost),
            'net_amount': q_money(final_amount - dec(freight_cost)),
        })
    return {
        'count': len(rows),
        'totals': {
            'final_amount': q_money(sum(
                (dec(row['final_amount']) for row in rows), Decimal('0'),
            )),
            'freight_cost': q_money(sum(
                (dec(row['freight_cost']) for row in rows), Decimal('0'),
            )),
            'net_amount': q_money(sum(
                (dec(row['net_amount']) for row in rows), Decimal('0'),
            )),
        },
        'results': rows,
    }


def report_inventory(*, limit=200):
    from django.db.models import Sum
    from warehouse.models import WarehouseGoods

    sku_ids = set(
        TradeContractLine.objects.values_list('sku_id', flat=True)
    ) | set(DeliveryOrder.objects.values_list('sku_id', flat=True))
    stock_rows = []
    for sku in Sku.objects.select_related('product').filter(
        id__in=sku_ids,
    ).order_by('code')[:limit]:
        agg = WarehouseGoods.objects.filter(
            sku=sku, warehouse__is_active=True,
        ).aggregate(
            quantity=Sum('quantity'), locked=Sum('locked_quantity'),
        )
        qty = dec(agg['quantity'])
        locked = dec(agg['locked'])
        stock_rows.append({
            'sku_id': sku.pk, 'sku_code': sku.code,
            'sku_name': sku.product.title,
            'quantity': q_qty(qty), 'locked_qty': q_qty(locked),
            'available_qty': q_qty(qty - locked),
        })
    in_transit_qs = TransportOrder.objects.select_related(
        'delivery_order__contract', 'delivery_order__sku__product', 'vehicle',
    ).filter(status__in=[
        TransportOrder.Status.LOADED, TransportOrder.Status.IN_TRANSIT,
    ]).order_by('-id')[:limit]
    in_transit = []
    for order in in_transit_qs:
        delivery = order.delivery_order
        in_transit.append({
            'transport_id': order.pk, 'doc_no': order.doc_no,
            'delivery_no': delivery.doc_no,
            'contract_no': delivery.contract.doc_no,
            'sku_code': delivery.sku.code,
            'sku_name': delivery.sku.product.title,
            'plate_no': order.vehicle.plate_no if order.vehicle_id else '',
            'qty': q_qty(delivery.planned_qty),
            'freight_amount': q_money(order.freight_amount),
            'status': order.status,
            'status_display': order.get_status_display(),
        })
    return {
        'stock': stock_rows,
        'in_transit': in_transit,
        'totals': {
            'stock_qty': q_qty(sum(
                (dec(row['quantity']) for row in stock_rows), Decimal('0'),
            )),
            'available_qty': q_qty(sum(
                (dec(row['available_qty']) for row in stock_rows), Decimal('0'),
            )),
            'in_transit_count': len(in_transit),
        },
    }


# ---------------------------------------------------------------------------
# T5 暂定价补差
# ---------------------------------------------------------------------------

def _adjustment_qs():
    return PriceAdjustment.objects.select_related(
        'contract', 'settlement', 'partner', 'currency', 'uom',
        'price_index', 'invoice', 'created_by',
    ).prefetch_related('lines__delivery_order', 'lines__sku__product')


@transaction.atomic
def create_price_adjustment(settlement, *, doc_date=None, note='', operator=None):
    """按已开票结算单生成暂定价补差单（只处理 pending 行的指数终价差额）。"""
    # invoice 为可空外键；PG 不允许在外连接可空侧使用 FOR UPDATE，锁本表即可。
    settlement = Settlement.objects.select_for_update(of=("self",)).select_related(
        'contract', 'partner', 'currency', 'uom', 'invoice',
    ).get(pk=settlement.pk)
    if settlement.status not in (
        Settlement.Status.INVOICED, Settlement.Status.RECEIVED,
        Settlement.Status.CLOSED,
    ):
        raise ValueError('只有已开票的结算单可以生成价格补差')
    if settlement.invoice_id is None:
        raise ValueError('结算单缺少原发票，不能生成补差')
    if PriceAdjustment.objects.filter(settlement=settlement).exclude(
        status=PriceAdjustment.Status.VOIDED,
    ).exists():
        raise ValueError(f'结算单 {settlement.doc_no} 已生成补差单')
    contract = settlement.contract
    period = settlement.period or settlement.doc_date.strftime('%Y-%m')
    try:
        window_start, window_end = sampling_window(contract, period=period)
    except ValueError:
        window_start, window_end = _month_bounds(
            settlement.doc_date.strftime('%Y-%m'),
        )
    contract_lines = {
        line.sku_id: line for line in contract.lines.select_related('sku__product')
    }
    settlement_lines = list(
        settlement.lines.select_related('delivery_order', 'sku__product'),
    )
    if not settlement_lines:
        raise ValueError('结算单没有明细')
    delivery_dates = [line.delivery_order.doc_date for line in settlement_lines]
    rows = []
    total_qty = Decimal('0')
    total_amount = Decimal('0')
    provisional_total = Decimal('0')
    final_total = Decimal('0')
    indexes = set()
    for line in settlement_lines:
        contract_line = contract_lines.get(line.sku_id)
        if contract_line is None:
            continue
        if effective_mode(contract_line, contract) != TradeContract.PricingMode.PENDING:
            continue
        info = line_final_price(
            contract, contract_line, start=window_start, end=window_end,
            delivery_dates=delivery_dates,
        )
        provisional_price = q_price(line.price)
        final_price = info['unit_price']
        delta = q_price(final_price - provisional_price)
        price_amount = q_money(dec(line.qty) * delta)
        quality_delta = Decimal('0')
        if provisional_price > 0:
            quality_delta = q_money(
                dec(line.quality_adjust) * delta / provisional_price
            )
        amount = q_money(price_amount + quality_delta)
        rows.append({
            'settlement_line': line, 'delivery_order': line.delivery_order,
            'sku': line.sku, 'qty': line.qty,
            'provisional_price': provisional_price, 'final_price': final_price,
            'price_amount': price_amount, 'quality_delta': quality_delta,
            'amount': amount,
        })
        total_qty += dec(line.qty)
        total_amount += amount
        provisional_total += dec(line.qty) * provisional_price
        final_total += dec(line.qty) * final_price
        indexes.add(info['index'].pk)
    if not rows:
        raise ValueError('该结算单没有暂定价明细，无需补差')
    index = None
    if len(indexes) == 1:
        index = PriceIndex.objects.filter(pk=next(iter(indexes))).first()
    elif contract.price_index_id:
        index = contract.price_index
    adjustment = PriceAdjustment.objects.create(
        doc_no=next_number('trade_adjustment'),
        doc_date=doc_date or timezone.localdate(),
        contract=contract, settlement=settlement, partner=settlement.partner,
        currency=settlement.currency,
        conversion_rate=settlement.conversion_rate or 1, uom=settlement.uom,
        price_index=index, period=settlement.period,
        window_start=window_start, window_end=window_end,
        qty=q_qty(total_qty),
        provisional_price=(q_price(provisional_total / total_qty)
                           if total_qty else Decimal('0')),
        final_price=(q_price(final_total / total_qty)
                     if total_qty else Decimal('0')),
        amount=q_money(total_amount), status=PriceAdjustment.Status.DRAFT,
        note=note, created_by=operator,
        **scope_kwargs(PriceAdjustment, operator),
    )
    for line_no, row in enumerate(rows, start=1):
        PriceAdjustmentLine.objects.create(
            adjustment=adjustment, line_no=line_no, **row,
        )
    return adjustment


@transaction.atomic
def update_price_adjustment(adjustment, *, doc_date=None, note=None):
    adjustment = PriceAdjustment.objects.select_for_update().get(pk=adjustment.pk)
    if not adjustment.is_editable:
        raise ValueError('只有草稿状态的补差单可以修改')
    if doc_date is not None:
        adjustment.doc_date = doc_date
    if note is not None:
        adjustment.note = note
    adjustment.save()
    return adjustment


@transaction.atomic
def confirm_price_adjustment(adjustment, operator=None):
    adjustment = PriceAdjustment.objects.select_for_update().get(pk=adjustment.pk)
    if adjustment.status != PriceAdjustment.Status.DRAFT:
        raise ValueError('只有草稿状态的补差单可以确认')
    adjustment.status = PriceAdjustment.Status.CONFIRMED
    adjustment.confirmed_at = timezone.now()
    adjustment.save(update_fields=['status', 'confirmed_at', 'updated_at'])
    return adjustment


@transaction.atomic
def invoice_price_adjustment(adjustment, *, doc_date=None, operator=None):
    """差额开票：正差开补差发票；负差开红字发票冲减原应收。"""
    from accounting.models import Invoice, InvoiceLine
    from common_doc.engine import apply_action as engine_apply

    # invoice 可空；PG 不允许对可空 LEFT JOIN 侧 FOR UPDATE，锁只加主表。
    adjustment = PriceAdjustment.objects.select_for_update(of=("self",)).select_related(
        'contract', 'settlement', 'partner', 'currency', 'uom',
    ).get(pk=adjustment.pk)
    if adjustment.status != PriceAdjustment.Status.CONFIRMED:
        raise ValueError('只有已确认的补差单可以开票')
    if adjustment.invoice_id:
        raise ValueError('补差单已开票')
    total = dec(adjustment.amount)
    if total == 0:
        raise ValueError('补差金额为 0，无需开票')
    lines = list(adjustment.lines.select_related('sku__product', 'delivery_order'))
    invoiced_lines = [line for line in lines if dec(line.amount) != 0]
    if not invoiced_lines:
        raise ValueError('补差明细金额均为 0，无需开票')
    is_return = total < 0
    settlement = adjustment.settlement
    invoice = Invoice.objects.create(
        doc_no=next_number('sales_invoice'),
        direction=Invoice.Direction.SALES,
        doc_date=doc_date or timezone.localdate(),
        schema=_default_acct_schema(),
        currency=adjustment.currency,
        conversion_rate=adjustment.conversion_rate or 1,
        partner=adjustment.partner,
        payment_term=adjustment.contract.payment_term,
        is_return=is_return,
        return_of=settlement.invoice if is_return else None,
        description=(
            f'价格补差 {adjustment.doc_no}（原结算 {settlement.doc_no}）'
        ),
        created_by=operator, org=adjustment.org,
    )
    sign = Decimal('-1') if is_return else Decimal('1')
    for index, line in enumerate(invoiced_lines, start=1):
        qty = dec(line.qty)
        if qty <= 0:
            continue
        amount = abs(dec(line.amount))
        unit_price = q_price(amount / qty)
        tax = getattr(line.sku.product, 'tax_rate', None)
        InvoiceLine.objects.create(
            invoice=invoice, line_no=index, product=line.sku.product,
            sku=line.sku, quantity=line.qty, unit_price=unit_price,
            tax_rate=tax.rate if tax is not None else 0,
            description=(
                f'{adjustment.doc_no} {line.delivery_order.doc_no} '
                f'{line.provisional_price}→{line.final_price}'
            ),
        )
    engine_apply(invoice, DocAction.COMPLETE, operator=operator)
    invoice.refresh_from_db()
    adjustment.invoice = invoice
    adjustment.status = PriceAdjustment.Status.INVOICED
    adjustment.invoiced_at = timezone.now()
    adjustment.save(update_fields=['invoice', 'status', 'invoiced_at', 'updated_at'])
    return adjustment


@transaction.atomic
def close_price_adjustment(adjustment, operator=None):
    adjustment = PriceAdjustment.objects.select_for_update().get(pk=adjustment.pk)
    if adjustment.status != PriceAdjustment.Status.INVOICED:
        raise ValueError('只有已开票的补差单可以关闭')
    adjustment.status = PriceAdjustment.Status.CLOSED
    adjustment.closed_at = timezone.now()
    adjustment.save(update_fields=['status', 'closed_at', 'updated_at'])
    return adjustment


@transaction.atomic
def void_price_adjustment(adjustment, operator=None):
    adjustment = PriceAdjustment.objects.select_for_update().get(pk=adjustment.pk)
    if adjustment.status not in (
        PriceAdjustment.Status.DRAFT, PriceAdjustment.Status.CONFIRMED,
    ):
        raise ValueError('已开票或已关闭的补差单不能作废')
    adjustment.status = PriceAdjustment.Status.VOIDED
    adjustment.save(update_fields=['status', 'updated_at'])
    return adjustment


def apply_price_adjustment_action(adjustment, action, operator=None):
    action = (action or '').strip()
    if action == 'confirm':
        return confirm_price_adjustment(adjustment, operator=operator)
    if action == 'invoice':
        return invoice_price_adjustment(adjustment, operator=operator)
    if action == 'close':
        return close_price_adjustment(adjustment, operator=operator)
    if action == 'void':
        return void_price_adjustment(adjustment, operator=operator)
    raise ValueError(f'未知补差动作：{action}')
