"""工单服务（M4-8）：创建/响应/解决/升级与 SLA 扫描。"""
from datetime import timedelta

from django.db import transaction
from django.db.models import Count
from django.utils import timezone

from core.services import next_number
from roles.data_scope import scope_kwargs

from .models import Request, RequestEscalation, RequestType, RequestUpdate

PRIORITY_FACTOR = {
    Request.Priority.LOW: 1.5,
    Request.Priority.NORMAL: 1.0,
    Request.Priority.HIGH: 0.75,
    Request.Priority.URGENT: 0.5,
}
OPEN_STATUSES = (Request.Status.NEW, Request.Status.IN_PROGRESS)


def _factor(priority):
    return PRIORITY_FACTOR.get(priority, 1.0)


@transaction.atomic
def create_request_type(*, code, name, response_hours=4, resolve_hours=48,
                        auto_escalate=True, description=''):
    code = (code or '').strip().upper()
    if not code or not (name or '').strip():
        raise ValueError('类型编码与名称不能为空')
    if RequestType.objects.filter(code=code).exists():
        raise ValueError('类型编码已存在')
    if int(response_hours) < 0 or int(resolve_hours) <= 0:
        raise ValueError('SLA 时限不合法')
    return RequestType.objects.create(
        code=code, name=name.strip()[:100], response_hours=int(response_hours),
        resolve_hours=int(resolve_hours), auto_escalate=bool(auto_escalate),
        description=(description or '')[:300],
    )


@transaction.atomic
def update_request_type(request_type, **fields):
    request_type = RequestType.objects.select_for_update().get(pk=request_type.pk)
    for field in ('name', 'description', 'response_hours', 'resolve_hours',
                  'auto_escalate', 'is_active'):
        if field in fields:
            setattr(request_type, field, fields[field])
    if request_type.resolve_hours <= 0:
        raise ValueError('解决时限必须大于 0')
    request_type.save()
    return request_type


@transaction.atomic
def create_request(*, request_type, summary, description='', priority=Request.Priority.NORMAL,
                   requester=None, assigned_to=None, partner=None, aftersale=None,
                   operator=None):
    if request_type is None:
        raise ValueError('工单类型不能为空')
    if not request_type.is_active:
        raise ValueError('工单类型未启用')
    summary = (summary or '').strip()
    if not summary:
        raise ValueError('工单标题不能为空')
    if priority not in Request.Priority.values:
        raise ValueError('优先级不合法')
    now = timezone.now()
    factor = _factor(priority)
    request = Request.objects.create(
        code=next_number('request'), request_type=request_type, summary=summary[:200],
        description=description or '', priority=priority,
        status=Request.Status.IN_PROGRESS if assigned_to else Request.Status.NEW,
        requester=requester, assigned_to=assigned_to, partner=partner,
        aftersale=aftersale,
        due_response_at=now + timedelta(hours=request_type.response_hours * factor),
        due_resolve_at=now + timedelta(hours=request_type.resolve_hours * factor),
        created_by=operator or requester, **scope_kwargs(Request, operator or requester),
    )
    return request


@transaction.atomic
def update_request(request, **fields):
    request = Request.objects.select_for_update().get(pk=request.pk)
    if request.is_closed:
        raise ValueError('已关闭工单不能编辑')
    for field in ('summary', 'description', 'priority', 'request_type', 'partner'):
        if field in fields:
            setattr(request, field, fields[field])
    if request.priority not in Request.Priority.values:
        raise ValueError('优先级不合法')
    request.save()
    return request


@transaction.atomic
def assign_request(request, assigned_to=None, operator=None):
    request = Request.objects.select_for_update().get(pk=request.pk)
    if request.is_closed:
        raise ValueError('已关闭工单不能分配')
    request.assigned_to = assigned_to
    if request.status == Request.Status.NEW:
        request.status = Request.Status.IN_PROGRESS
    request.save(update_fields=['assigned_to', 'status', 'updated_at'])
    return request


@transaction.atomic
def add_update(request, body, *, is_internal=False, operator=None):
    request = Request.objects.select_for_update().get(pk=request.pk)
    body = (body or '').strip()
    if not body:
        raise ValueError('处理内容不能为空')
    update = RequestUpdate.objects.create(
        request=request, body=body[:5000], is_internal=bool(is_internal),
        created_by=operator,
    )
    fields = []
    if not is_internal and request.first_response_at is None:
        request.first_response_at = timezone.now()
        fields.append('first_response_at')
    if request.status == Request.Status.NEW:
        request.status = Request.Status.IN_PROGRESS
        fields.append('status')
    if fields:
        fields.append('updated_at')
        request.save(update_fields=fields)
    return update


@transaction.atomic
def resolve_request(request, body='', operator=None):
    request = Request.objects.select_for_update().get(pk=request.pk)
    if request.is_closed:
        raise ValueError('工单已关闭')
    if request.status == Request.Status.RESOLVED:
        raise ValueError('工单已解决')
    request.status = Request.Status.RESOLVED
    request.resolved_at = timezone.now()
    if request.first_response_at is None:
        request.first_response_at = request.resolved_at
    request.save(update_fields=[
        'status', 'resolved_at', 'first_response_at', 'updated_at'])
    if body:
        RequestUpdate.objects.create(
            request=request, body=body[:5000], created_by=operator)
    return request


@transaction.atomic
def close_request(request, operator=None):
    request = Request.objects.select_for_update().get(pk=request.pk)
    if request.status == Request.Status.CANCELLED:
        raise ValueError('工单已取消')
    request.status = Request.Status.CLOSED
    request.closed_at = timezone.now()
    if request.resolved_at is None:
        request.resolved_at = request.closed_at
    request.save(update_fields=['status', 'closed_at', 'resolved_at', 'updated_at'])
    return request


@transaction.atomic
def cancel_request(request, reason='', operator=None):
    request = Request.objects.select_for_update().get(pk=request.pk)
    if request.is_closed:
        raise ValueError('工单已关闭')
    request.status = Request.Status.CANCELLED
    request.closed_at = timezone.now()
    request.save(update_fields=['status', 'closed_at', 'updated_at'])
    if reason:
        RequestUpdate.objects.create(
            request=request, body=f'取消：{reason}'[:5000], created_by=operator)
    return request


@transaction.atomic
def escalate_request(request, reason='SLA 超时', *, escalated_to=None, operator=None,
                     level=None):
    request = Request.objects.select_for_update().get(pk=request.pk)
    if request.is_closed:
        raise ValueError('工单已关闭')
    next_level = int(level or request.escalation_level + 1)
    RequestEscalation.objects.create(
        request=request, level=next_level, reason=(reason or 'SLA 超时')[:300],
        escalated_to=escalated_to, created_by=operator,
    )
    RequestUpdate.objects.create(
        request=request, body=f'第 {next_level} 级升级：{reason or "SLA 超时"}',
        is_internal=True, is_escalation=True, created_by=operator,
    )
    request.escalation_level = next_level
    request.last_escalated_at = timezone.now()
    request.save(update_fields=['escalation_level', 'last_escalated_at', 'updated_at'])
    return request


def process_escalations(now=None, cooldown_minutes=30):
    """SLA 扫描：响应/解决超时且未升级（或超过冷却期）的工单自动升级。"""
    now = now or timezone.now()
    cooldown = timedelta(minutes=cooldown_minutes)
    count = 0
    qs = Request.objects.filter(status__in=OPEN_STATUSES).select_related(
        'request_type', 'assigned_to')
    for request in qs:
        if not request.request_type.auto_escalate:
            continue
        if request.last_escalated_at and request.last_escalated_at + cooldown > now:
            continue
        overdue_response = (
            request.first_response_at is None
            and request.due_response_at is not None
            and request.due_response_at < now
        )
        overdue_resolve = (
            request.resolved_at is None
            and request.due_resolve_at is not None
            and request.due_resolve_at < now
        )
        if not (overdue_response or overdue_resolve):
            continue
        reasons = []
        if overdue_response:
            reasons.append('响应超时')
        if overdue_resolve:
            reasons.append('解决超时')
        escalate_request(
            request, '、'.join(reasons), escalated_to=request.assigned_to,
        )
        count += 1
    return count


def create_from_aftersale(aftersale, *, request_type=None, operator=None):
    """商城售后转工单（幂等：已有工单直接返回）。"""
    if aftersale is None:
        raise ValueError('售后单不能为空')
    existing = Request.objects.filter(aftersale=aftersale).first()
    if existing is not None:
        return existing
    if request_type is None:
        request_type = RequestType.objects.filter(
            code='AFTERSALE', is_active=True).first()
    if request_type is None:
        request_type = RequestType.objects.filter(is_active=True).first()
    if request_type is None:
        raise ValueError('没有可用的工单类型')
    order_no = getattr(getattr(aftersale, 'order', None), 'order_no', '')
    return create_request(
        request_type=request_type,
        summary=f'售后工单 {order_no or aftersale.pk}',
        description=getattr(aftersale, 'reason', '') or '',
        priority=Request.Priority.HIGH,
        requester=getattr(aftersale, 'user', None), aftersale=aftersale,
        operator=operator,
    )


def link_aftersale(request, aftersale):
    if aftersale is None:
        raise ValueError('售后单不能为空')
    request.aftersale = aftersale
    request.save(update_fields=['aftersale', 'updated_at'])
    return request


def ticket_stats():
    rows = {status: 0 for status, _ in Request.Status.choices}
    for status, count in Request.objects.values_list('status').annotate(
            count=Count('id')):
        rows[status] = count
    overdue = 0
    now = timezone.now()
    for request in Request.objects.filter(status__in=OPEN_STATUSES):
        if (request.due_response_at and not request.first_response_at
                and request.due_response_at < now) or (
                request.due_resolve_at and not request.resolved_at
                and request.due_resolve_at < now):
            overdue += 1
    return {'by_status': rows, 'overdue': overdue}
