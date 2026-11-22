"""M6-1 大宗交易 T1 服务层：合同状态机、价格解析、付款节点、定金与授信。

合同生命周期（BULK_TRADE_SPEC §4）：
draft → pending_approval → active → executing → completed → closed，terminated 为例外终态。
审批沿用 workflow 注册回调；complete/close/void 走 common_doc.engine.apply_action。
"""
from datetime import timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from django.db import transaction
from django.utils import timezone

from common_doc.doc_status import DocAction, DocStatus
from common_doc.engine import apply_action
from common_doc.uom import convert_to_base
from core.services import next_number
from roles.data_scope import scope_kwargs
from workflow.services import cancel_pending_approvals, request_approval

from .models import (
    DELIVERY_DOC_STATUS,
    STATUS_DOC_STATUS,
    TRANSPORT_DOC_STATUS,
    CreditLimit,
    CustomerPriceAgreement,
    DeliveryOrder,
    DeliveryPlan,
    Deposit,
    Driver,
    PriceIndex,
    PriceLock,
    PriceQuote,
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
