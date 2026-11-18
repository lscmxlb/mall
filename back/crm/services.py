"""CRM 服务（M4-6）：线索资格/转商机、阶段推进、报价转化与合同。"""
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from core.services import next_number
from roles.data_scope import scope_kwargs

from .models import (
    CRMActivity,
    CRMContract,
    Lead,
    LeadQualification,
    LeadSource,
    Opportunity,
    SalesStage,
)

MONEY = Decimal('0.01')


def _decimal(value, default='0'):
    return Decimal(str(value if value not in (None, '') else default))


def _active_stage(stage=None):
    if stage is not None:
        return stage
    first = SalesStage.objects.filter(is_active=True).exclude(
        is_won=True, is_lost=True,
    ).order_by('sort_order', 'id').first()
    if first is None:
        raise ValueError('未配置销售阶段，请先维护销售阶段')
    return first


# ---------------------------------------------------------------------------
# 阶段 / 来源
# ---------------------------------------------------------------------------

@transaction.atomic
def create_stage(*, code, name, sort_order=0, probability=0, is_won=False,
                 is_lost=False, description=''):
    code = (code or '').strip().upper()
    name = (name or '').strip()
    if not code or not name:
        raise ValueError('阶段编码与名称不能为空')
    if SalesStage.objects.filter(code=code).exists():
        raise ValueError('阶段编码已存在')
    if int(probability or 0) < 0 or int(probability or 0) > 100:
        raise ValueError('成交概率应在 0~100 之间')
    if is_won and is_lost:
        raise ValueError('赢单与输单阶段不能同时标记')
    return SalesStage.objects.create(
        code=code, name=name[:100], sort_order=int(sort_order or 0),
        probability=int(probability or 0), is_won=bool(is_won),
        is_lost=bool(is_lost), description=(description or '')[:300],
    )


@transaction.atomic
def update_stage(stage, **fields):
    stage = SalesStage.objects.select_for_update().get(pk=stage.pk)
    for field in ('name', 'sort_order', 'probability', 'is_won', 'is_lost',
                  'is_active', 'description'):
        if field in fields:
            setattr(stage, field, fields[field])
    if int(stage.probability or 0) < 0 or int(stage.probability or 0) > 100:
        raise ValueError('成交概率应在 0~100 之间')
    if stage.is_won and stage.is_lost:
        raise ValueError('赢单与输单阶段不能同时标记')
    stage.save()
    return stage


@transaction.atomic
def delete_stage(stage):
    if stage.opportunities.exists():
        raise ValueError('阶段已被商机使用，不能删除')
    stage.delete()


@transaction.atomic
def create_lead_source(*, code, name, channel=None, description=''):
    code = (code or '').strip().upper()
    if not code or not (name or '').strip():
        raise ValueError('来源编码与名称不能为空')
    if LeadSource.objects.filter(code=code).exists():
        raise ValueError('来源编码已存在')
    return LeadSource.objects.create(
        code=code, name=name.strip()[:100], channel=channel,
        description=(description or '')[:300],
    )


# ---------------------------------------------------------------------------
# 线索
# ---------------------------------------------------------------------------

@transaction.atomic
def create_lead(*, name, contact_person='', phone='', email='', source=None,
                campaign=None, partner=None, rating=Lead.Rating.WARM,
                estimated_value=0, owner=None, note='', operator=None):
    name = (name or '').strip()
    if not name:
        raise ValueError('线索名称不能为空')
    if rating not in Lead.Rating.values:
        raise ValueError('线索评级不合法')
    return Lead.objects.create(
        code=next_number('lead'), name=name[:150],
        contact_person=(contact_person or '')[:50], phone=(phone or '')[:30],
        email=(email or '')[:120], source=source, campaign=campaign,
        partner=partner, rating=rating,
        estimated_value=_decimal(estimated_value).quantize(MONEY),
        owner=owner, note=(note or '')[:300], created_by=operator,
        **scope_kwargs(Lead, operator),
    )


@transaction.atomic
def update_lead(lead, **fields):
    lead = Lead.objects.select_for_update().get(pk=lead.pk)
    if lead.status == Lead.Status.CONVERTED:
        raise ValueError('已转商机的线索不能编辑')
    for field in ('name', 'contact_person', 'phone', 'email', 'source', 'campaign',
                  'partner', 'rating', 'estimated_value', 'owner', 'note'):
        if field in fields:
            setattr(lead, field, fields[field])
    if not (lead.name or '').strip():
        raise ValueError('线索名称不能为空')
    if lead.rating not in Lead.Rating.values:
        raise ValueError('线索评级不合法')
    lead.estimated_value = _decimal(lead.estimated_value).quantize(MONEY)
    lead.save()
    return lead


@transaction.atomic
def delete_lead(lead):
    lead = Lead.objects.select_for_update().get(pk=lead.pk)
    if lead.status == Lead.Status.CONVERTED:
        raise ValueError('已转商机的线索不能删除')
    lead.delete()


@transaction.atomic
def qualify_lead(lead, *, score=0, budget=False, authority=False, need=False,
                 timing=False, qualified=False, notes='', operator=None):
    """资格确认：写入 BANT 评估；通过则线索状态推进为「已确认」。"""
    lead = Lead.objects.select_for_update().get(pk=lead.pk)
    if lead.status in (Lead.Status.CONVERTED, Lead.Status.LOST):
        raise ValueError('已转商机/已流失的线索不能再次评估')
    score = int(score or 0)
    if score < 0 or score > 100:
        raise ValueError('评分应在 0~100 之间')
    qualification, _ = LeadQualification.objects.update_or_create(
        lead=lead,
        defaults={
            'score': score, 'budget': bool(budget), 'authority': bool(authority),
            'need': bool(need), 'timing': bool(timing), 'qualified': bool(qualified),
            'notes': (notes or '')[:500], 'qualified_by': operator,
        },
    )
    lead.status = Lead.Status.QUALIFIED if qualified else Lead.Status.CONTACTED
    lead.save(update_fields=['status', 'updated_at'])
    return qualification


@transaction.atomic
def convert_lead(lead, *, partner=None, opportunity_name='', amount=None,
                 stage=None, owner=None, operator=None):
    """线索转商机：必要时创建客户主数据，商机挂接来源线索与营销战役。"""
    lead = Lead.objects.select_for_update().get(pk=lead.pk)
    if lead.status == Lead.Status.CONVERTED:
        raise ValueError('线索已转商机')
    qualification = getattr(lead, 'qualification', None)
    if lead.status != Lead.Status.QUALIFIED and not (qualification and qualification.qualified):
        raise ValueError('线索尚未通过资格确认，不能转商机')
    if partner is None:
        partner = lead.partner
    if partner is None:
        from partners.models import BusinessPartner

        partner = BusinessPartner.objects.create(
            type=BusinessPartner.Type.CUSTOMER, name=lead.name[:100],
            contact_person=lead.contact_person, phone=lead.phone,
            note=f'CRM 线索 {lead.code} 转客户',
        )
    stage = _active_stage(stage)
    opportunity = Opportunity.objects.create(
        code=next_number('opportunity'),
        name=(opportunity_name or lead.name)[:150], lead=lead, partner=partner,
        stage=stage, campaign=lead.campaign,
        channel=lead.source.channel if lead.source_id else None,
        amount=(_decimal(amount if amount is not None else lead.estimated_value)).quantize(MONEY),
        probability=stage.probability, owner=owner or lead.owner,
        created_by=operator, **scope_kwargs(Opportunity, operator),
    )
    lead.status = Lead.Status.CONVERTED
    lead.partner = partner
    lead.save(update_fields=['status', 'partner', 'updated_at'])
    return opportunity


@transaction.atomic
def lose_lead(lead):
    lead = Lead.objects.select_for_update().get(pk=lead.pk)
    if lead.status == Lead.Status.CONVERTED:
        raise ValueError('已转商机的线索不能标记流失')
    lead.status = Lead.Status.LOST
    lead.save(update_fields=['status', 'updated_at'])
    return lead


# ---------------------------------------------------------------------------
# 商机
# ---------------------------------------------------------------------------

@transaction.atomic
def create_opportunity(*, name, partner, amount=0, stage=None, lead=None,
                       campaign=None, channel=None, currency=None,
                       expected_close_date=None, owner=None, note='', operator=None):
    name = (name or '').strip()
    if not name:
        raise ValueError('商机名称不能为空')
    if partner is None:
        raise ValueError('商机必须指定客户')
    stage = _active_stage(stage)
    return Opportunity.objects.create(
        code=next_number('opportunity'), name=name[:150], partner=partner,
        stage=stage, lead=lead, campaign=campaign, channel=channel,
        amount=_decimal(amount).quantize(MONEY), currency=currency,
        expected_close_date=expected_close_date, probability=stage.probability,
        owner=owner, note=(note or '')[:300], created_by=operator,
        **scope_kwargs(Opportunity, operator),
    )


@transaction.atomic
def update_opportunity(opportunity, **fields):
    opportunity = Opportunity.objects.select_for_update().get(pk=opportunity.pk)
    if opportunity.status != Opportunity.Status.OPEN:
        raise ValueError('已关闭的商机不能编辑')
    for field in ('name', 'partner', 'campaign', 'channel', 'amount', 'currency',
                  'expected_close_date', 'owner', 'note'):
        if field in fields:
            setattr(opportunity, field, fields[field])
    if not (opportunity.name or '').strip():
        raise ValueError('商机名称不能为空')
    opportunity.amount = _decimal(opportunity.amount).quantize(MONEY)
    opportunity.save()
    return opportunity


@transaction.atomic
def advance_opportunity(opportunity, stage, *, operator=None):
    opportunity = Opportunity.objects.select_for_update().get(pk=opportunity.pk)
    if opportunity.status != Opportunity.Status.OPEN:
        raise ValueError('已关闭的商机不能推进阶段')
    stage = SalesStage.objects.select_for_update().get(pk=stage.pk)
    if not stage.is_active:
        raise ValueError('销售阶段未启用')
    opportunity.stage = stage
    opportunity.probability = stage.probability
    if stage.is_won:
        opportunity.status = Opportunity.Status.WON
        opportunity.closed_at = timezone.localdate()
    elif stage.is_lost:
        opportunity.status = Opportunity.Status.LOST
        opportunity.closed_at = timezone.localdate()
    opportunity.save()
    return opportunity


@transaction.atomic
def win_opportunity(opportunity, *, operator=None):
    stage = SalesStage.objects.filter(is_won=True, is_active=True).order_by(
        'sort_order', 'id').first()
    if stage is None:
        raise ValueError('未配置赢单阶段')
    return advance_opportunity(opportunity, stage, operator=operator)


@transaction.atomic
def lose_opportunity(opportunity, *, operator=None):
    stage = SalesStage.objects.filter(is_lost=True, is_active=True).order_by(
        'sort_order', 'id').first()
    if stage is None:
        raise ValueError('未配置输单阶段')
    return advance_opportunity(opportunity, stage, operator=operator)


@transaction.atomic
def delete_opportunity(opportunity):
    opportunity = Opportunity.objects.select_for_update().get(pk=opportunity.pk)
    if opportunity.contracts.exists():
        raise ValueError('商机已关联合同，不能删除')
    opportunity.delete()


# ---------------------------------------------------------------------------
# 报价 / 合同
# ---------------------------------------------------------------------------

def _resolve_skus(lines):
    from products.models import Sku

    if not lines:
        raise ValueError('报价至少需要一条明细')
    resolved = []
    for row in lines:
        sku_id = row.get('sku_id') or row.get('sku')
        if not sku_id:
            raise ValueError('明细必须指定 SKU')
        sku = Sku.objects.filter(pk=sku_id).select_related('product').first()
        if sku is None:
            raise ValueError(f'SKU 不存在：{sku_id}')
        item = {'sku': sku, 'quantity': row.get('quantity')}
        if row.get('unit_price') not in (None, ''):
            item['unit_price'] = _decimal(row['unit_price'])
        if row.get('discount_percent') not in (None, ''):
            item['discount_percent'] = _decimal(row['discount_percent'])
        if row.get('description'):
            item['description'] = row['description']
        if row.get('uom_id'):
            from common_doc.models import UOM

            uom = UOM.objects.filter(pk=row['uom_id']).first()
            if uom is None:
                raise ValueError(f'计量单位不存在：{row["uom_id"]}')
            item['uom'] = uom
            item['qty_entered'] = row.get('qty_entered', row.get('quantity'))
        resolved.append(item)
    return resolved


@transaction.atomic
def create_quotation_from_opportunity(opportunity, *, lines, doc_date=None,
                                      valid_until=None, currency=None,
                                      payment_term=None, price_list=None,
                                      salesperson=None, warehouse=None,
                                      note='', operator=None):
    """商机转报价：复用 sales 服务，报价单回挂商机。"""
    from sales.services import create_quotation

    opportunity = Opportunity.objects.select_for_update().get(pk=opportunity.pk)
    if opportunity.status != Opportunity.Status.OPEN:
        raise ValueError('已关闭的商机不能转报价')
    resolved = _resolve_skus(lines)
    quotation = create_quotation(
        partner=opportunity.partner, lines=resolved, operator=operator,
        doc_date=doc_date, valid_until=valid_until,
        currency=currency or opportunity.currency,
        payment_term=payment_term, price_list=price_list,
        salesperson=salesperson, warehouse=warehouse,
        note=note or f'CRM 商机 {opportunity.code}',
    )
    opportunity.quotation = quotation
    opportunity.save(update_fields=['quotation', 'updated_at'])
    return quotation


@transaction.atomic
def create_contract(*, name, partner, amount=0, currency=None, start_date=None,
                    end_date=None, signed_at=None, opportunity=None,
                    quotation=None, owner=None, note='', operator=None):
    name = (name or '').strip()
    if not name:
        raise ValueError('合同名称不能为空')
    if partner is None:
        raise ValueError('合同必须指定客户')
    if start_date and end_date and end_date < start_date:
        raise ValueError('结束日期不能早于开始日期')
    if opportunity is not None and quotation is None:
        quotation = opportunity.quotation
    contract = CRMContract.objects.create(
        code=next_number('crm_contract'), name=name[:150], partner=partner,
        opportunity=opportunity, quotation=quotation,
        amount=_decimal(amount).quantize(MONEY), currency=currency,
        start_date=start_date, end_date=end_date, signed_at=signed_at,
        status=CRMContract.Status.DRAFT,
        owner=owner, note=(note or '')[:300], created_by=operator,
        **scope_kwargs(CRMContract, operator),
    )
    if signed_at:
        contract = activate_contract(contract, operator=operator)
    return contract


def _contract_approval_ctx(contract):
    return {'amount': str(contract.amount), 'partner_id': contract.partner_id}


@transaction.atomic
def activate_contract(contract, *, operator=None):
    """合同生效：命中审批策略时先停在草稿等审批，通过后由回调落生效。"""
    contract = CRMContract.objects.select_for_update().get(pk=contract.pk)
    if contract.status == CRMContract.Status.ACTIVE:
        return contract
    if contract.status != CRMContract.Status.DRAFT:
        raise ValueError('仅草稿合同可以生效')
    from workflow.services import request_approval

    record = request_approval(
        'crm_contract', contract, operator=operator,
        ctx=_contract_approval_ctx(contract),
    )
    if record is not None and record.status == 'pending':
        return contract
    contract.status = CRMContract.Status.ACTIVE
    contract.save(update_fields=['status', 'updated_at'])
    return contract


def contract_approval_handler(action, record, operator):
    """CRM 合同审批回调：通过=生效；驳回=保持草稿并记备注。"""
    contract = record.content_object
    if contract is None:
        return
    if action == 'approved':
        if contract.status == CRMContract.Status.DRAFT:
            contract.status = CRMContract.Status.ACTIVE
            contract.save(update_fields=['status', 'updated_at'])
    elif action == 'rejected':
        if contract.status == CRMContract.Status.DRAFT:
            contract.note = (contract.note + '\n审批驳回').strip()[:300]
            contract.save(update_fields=['note', 'updated_at'])


@transaction.atomic
def update_contract(contract, **fields):
    contract = CRMContract.objects.select_for_update().get(pk=contract.pk)
    if contract.status in (CRMContract.Status.CLOSED, CRMContract.Status.CANCELLED):
        raise ValueError('已结束/已取消的合同不能编辑')
    operator = fields.pop('operator', None)
    requested_status = fields.get('status')
    if requested_status is not None and requested_status not in CRMContract.Status.values:
        raise ValueError('合同状态不合法')
    activate = (
        requested_status == CRMContract.Status.ACTIVE
        and contract.status != CRMContract.Status.ACTIVE
    )
    if activate:
        fields.pop('status', None)
    for field in ('name', 'partner', 'amount', 'currency', 'start_date', 'end_date',
                  'signed_at', 'status', 'owner', 'note'):
        if field in fields:
            setattr(contract, field, fields[field])
    if contract.start_date and contract.end_date and contract.end_date < contract.start_date:
        raise ValueError('结束日期不能早于开始日期')
    if contract.status not in CRMContract.Status.values:
        raise ValueError('合同状态不合法')
    contract.amount = _decimal(contract.amount).quantize(MONEY)
    contract.save()
    if activate:
        contract = activate_contract(contract, operator=operator)
    elif contract.status in (CRMContract.Status.CLOSED, CRMContract.Status.CANCELLED):
        from workflow.services import cancel_pending_approvals

        cancel_pending_approvals(contract, operator)
    return contract


@transaction.atomic
def delete_contract(contract):
    contract = CRMContract.objects.select_for_update().get(pk=contract.pk)
    if contract.status == CRMContract.Status.ACTIVE:
        raise ValueError('生效中的合同不能删除，请先结束或取消')
    from workflow.services import purge_approvals

    purge_approvals(contract)
    contract.delete()


# ---------------------------------------------------------------------------
# 活动
# ---------------------------------------------------------------------------

@transaction.atomic
def create_activity(*, subject, activity_type=CRMActivity.Type.CALL, description='',
                    lead=None, opportunity=None, partner=None, assigned_to=None,
                    scheduled_at=None, operator=None):
    subject = (subject or '').strip()
    if not subject:
        raise ValueError('活动主题不能为空')
    if activity_type not in CRMActivity.Type.values:
        raise ValueError('活动类型不合法')
    if lead is None and opportunity is None and partner is None:
        raise ValueError('活动必须关联线索/商机/客户之一')
    return CRMActivity.objects.create(
        activity_type=activity_type, subject=subject[:150],
        description=description or '', lead=lead, opportunity=opportunity,
        partner=partner, assigned_to=assigned_to or operator,
        scheduled_at=scheduled_at, created_by=operator,
        **scope_kwargs(CRMActivity, operator),
    )


@transaction.atomic
def complete_activity(activity, *, outcome='', operator=None):
    activity = CRMActivity.objects.select_for_update().get(pk=activity.pk)
    if activity.status != CRMActivity.Status.PLANNED:
        raise ValueError('仅计划中的活动可以完成')
    activity.status = CRMActivity.Status.DONE
    activity.completed_at = timezone.now()
    activity.outcome = (outcome or activity.outcome or '')[:300]
    activity.save(update_fields=['status', 'completed_at', 'outcome', 'updated_at'])
    return activity


@transaction.atomic
def cancel_activity(activity):
    activity = CRMActivity.objects.select_for_update().get(pk=activity.pk)
    if activity.status == CRMActivity.Status.DONE:
        raise ValueError('已完成的活动不能取消')
    activity.status = CRMActivity.Status.CANCELLED
    activity.save(update_fields=['status', 'updated_at'])
    return activity


def funnel_stats():
    """销售漏斗统计：各阶段商机数与金额。"""
    rows = []
    for stage in SalesStage.objects.filter(is_active=True).order_by('sort_order', 'id'):
        qs = Opportunity.objects.filter(stage=stage)
        rows.append({
            'stage_id': stage.pk, 'stage': stage.name, 'code': stage.code,
            'count': qs.count(),
            'amount': str(sum((o.amount for o in qs), Decimal('0')).quantize(MONEY)),
            'probability': stage.probability,
        })
    return rows
