"""M3-8 营销战役与渠道服务。"""
from decimal import Decimal, ROUND_HALF_UP

from django.db import transaction

from roles.data_scope import scope_kwargs

from .models import Campaign, Channel

MONEY = Decimal('0.01')


def _money(value):
    return Decimal(value or 0).quantize(MONEY, rounding=ROUND_HALF_UP)


def _validate_campaign(*, name, start_date, end_date, budget, actual_cost):
    if not (name or '').strip():
        raise ValueError('战役名称不能为空')
    if start_date and end_date and start_date > end_date:
        raise ValueError('开始日期不能晚于结束日期')
    budget = _money(budget)
    actual_cost = _money(actual_cost)
    if budget < 0:
        raise ValueError('预算不能为负')
    if actual_cost < 0:
        raise ValueError('实际费用不能为负')
    return budget, actual_cost


# ---------------------------------------------------------------------------
# 渠道
# ---------------------------------------------------------------------------

@transaction.atomic
def create_channel(*, name, channel_type=Channel.Type.ONLINE, is_active=True,
                   note='', operator=None):
    if not (name or '').strip():
        raise ValueError('渠道名称不能为空')
    if channel_type not in Channel.Type.values:
        raise ValueError('渠道类型不正确')
    if Channel.objects.filter(name=name.strip()).exists():
        raise ValueError('渠道名称已存在')
    return Channel.objects.create(
        name=name.strip(), channel_type=channel_type, is_active=is_active,
        note=note, created_by=operator,
    )


@transaction.atomic
def update_channel(channel, **fields):
    if 'name' in fields:
        name = (fields['name'] or '').strip()
        if not name:
            raise ValueError('渠道名称不能为空')
        if Channel.objects.filter(name=name).exclude(pk=channel.pk).exists():
            raise ValueError('渠道名称已存在')
        channel.name = name
    if 'channel_type' in fields:
        if fields['channel_type'] not in Channel.Type.values:
            raise ValueError('渠道类型不正确')
        channel.channel_type = fields['channel_type']
    for field in ('is_active', 'note'):
        if field in fields:
            setattr(channel, field, fields[field])
    channel.save()
    return channel


@transaction.atomic
def delete_channel(channel):
    if channel.campaigns.exists():
        raise ValueError('渠道已被战役引用，不能删除，请改为停用')
    channel.delete()


# ---------------------------------------------------------------------------
# 战役
# ---------------------------------------------------------------------------

@transaction.atomic
def create_campaign(*, name, channel=None, status=Campaign.Status.PLANNED,
                    start_date=None, end_date=None, budget=0, actual_cost=0,
                    description='', note='', operator=None):
    budget, actual_cost = _validate_campaign(
        name=name, start_date=start_date, end_date=end_date,
        budget=budget, actual_cost=actual_cost,
    )
    if status not in Campaign.Status.values:
        raise ValueError('战役状态不正确')
    return Campaign.objects.create(
        name=name.strip(), channel=channel, status=status,
        start_date=start_date, end_date=end_date, budget=budget,
        actual_cost=actual_cost, description=description, note=note,
        created_by=operator, **scope_kwargs(Campaign, operator),
    )


@transaction.atomic
def update_campaign(campaign, **fields):
    name = fields.get('name', campaign.name)
    start_date = fields.get('start_date', campaign.start_date)
    end_date = fields.get('end_date', campaign.end_date)
    budget, actual_cost = _validate_campaign(
        name=name, start_date=start_date, end_date=end_date,
        budget=fields.get('budget', campaign.budget),
        actual_cost=fields.get('actual_cost', campaign.actual_cost),
    )
    if 'status' in fields and fields['status'] not in Campaign.Status.values:
        raise ValueError('战役状态不正确')
    campaign.name = name.strip()
    campaign.start_date = start_date
    campaign.end_date = end_date
    campaign.budget = budget
    campaign.actual_cost = actual_cost
    for field in ('channel', 'status', 'description', 'note'):
        if field in fields:
            setattr(campaign, field, fields[field])
    campaign.save()
    return campaign


def delete_campaign(campaign):
    campaign.delete()