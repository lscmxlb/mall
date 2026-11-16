"""审批策略与审批单服务（D19）。

配置驱动：`ApprovalPolicy(doc_type, condition, flow)`；未命中任何启用策略 = 免审直通（出厂默认）。
单据模块经 `register_handler(doc_type, fn)` 注册审批结果回调，审批终态时由本层回调
（approved/rejected），模块侧执行对应动作（如采购单确认落态）。
"""
from decimal import Decimal, InvalidOperation

from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.db import transaction
from django.utils import timezone

from roles.data_scope import scope_ownership

from .models import (
    ApprovalAssignment,
    ApprovalLog,
    ApprovalPolicy,
    ApprovalRecord,
)

CONDITION_KEYS = frozenset({
    'amount_gte', 'amount_gt', 'amount_lte', 'amount_lt', 'partner_id',
    'quantity_gte', 'quantity_gt', 'quantity_lte', 'quantity_lt', 'sku_id',
    'discount_gte', 'discount_gt', 'discount_lte', 'discount_lt',
})

_ID_KEYS = {
    'partner_id': 'partner_id',
    'sku_id': 'sku_id',
}

_AMOUNT_COMPARATORS = {
    'amount_gte': lambda a, b: a >= b,
    'amount_gt': lambda a, b: a > b,
    'amount_lte': lambda a, b: a <= b,
    'amount_lt': lambda a, b: a < b,
}

_QUANTITY_COMPARATORS = {
    'quantity_gte': lambda a, b: a >= b,
    'quantity_gt': lambda a, b: a > b,
    'quantity_lte': lambda a, b: a <= b,
    'quantity_lt': lambda a, b: a < b,
}

_DISCOUNT_COMPARATORS = {
    'discount_gte': lambda a, b: a >= b,
    'discount_gt': lambda a, b: a > b,
    'discount_lte': lambda a, b: a <= b,
    'discount_lt': lambda a, b: a < b,
}

_HANDLERS = {}


def register_handler(doc_type, handler):
    """注册单据审批结果回调：handler(action, record, operator)，action ∈ {approved, rejected}。"""
    _HANDLERS[doc_type] = handler


def _as_decimal(value):
    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return None


def match_condition(condition, ctx):
    """条件判定：空条件全部命中；未知键/取值异常一律不命中（多键为与逻辑）。"""
    if not condition:
        return True
    if not isinstance(condition, dict):
        return False
    for key, expected in condition.items():
        if key in _ID_KEYS:
            if ctx.get(_ID_KEYS[key]) != expected:
                return False
        elif key in _AMOUNT_COMPARATORS:
            amount = _as_decimal(ctx.get('amount'))
            expected_num = _as_decimal(expected)
            if amount is None or expected_num is None:
                return False
            if not _AMOUNT_COMPARATORS[key](amount, expected_num):
                return False
        elif key in _QUANTITY_COMPARATORS:
            quantity = _as_decimal(ctx.get('quantity'))
            expected_num = _as_decimal(expected)
            if quantity is None or expected_num is None:
                return False
            if not _QUANTITY_COMPARATORS[key](quantity, expected_num):
                return False
        elif key in _DISCOUNT_COMPARATORS:
            discount = _as_decimal(ctx.get('discount_percent'))
            expected_num = _as_decimal(expected)
            if discount is None or expected_num is None:
                return False
            if not _DISCOUNT_COMPARATORS[key](discount, expected_num):
                return False
        else:
            return False
    return True


def find_policy(doc_type, ctx=None):
    """按优先级返回首个命中的启用策略；无命中返回 None（免审直通）。"""
    ctx = ctx or {}
    policies = (
        ApprovalPolicy.objects
        .filter(doc_type=doc_type, is_active=True)
        .select_related('flow')
        .order_by('priority', 'id')
    )
    for policy in policies:
        if match_condition(policy.condition, ctx):
            return policy
    return None


def _log(record, user, action, comment=''):
    return ApprovalLog.objects.create(
        record=record, user=user, action=action, comment=comment,
    )


def _actionable_nodes(flow, ctx):
    """按顺序返回需人工处理的节点：auto 直通、conditional 未命中跳过。"""
    result = []
    for node in flow.nodes.order_by('order', 'id'):
        if node.node_type == 'auto':
            continue
        if node.node_type == 'conditional' and not match_condition(node.condition_rules, ctx):
            continue
        result.append(node)
    return result


def _create_assignments(record, node):
    """为用户/角色节点建立待办分派；无分派对象（如条件门）则由持权限者处理。"""
    ApprovalAssignment.objects.filter(record=record, node=node).delete()
    user_ids = []
    if node.node_type == 'user' and node.user_id:
        user_ids = [node.user_id]
    elif node.node_type == 'role' and node.role_id:
        from roles.models import UserRole
        user_ids = list(
            UserRole.objects.filter(role_id=node.role_id).values_list('user_id', flat=True)
        )
    if not user_ids:
        return
    valid_ids = set(
        get_user_model().objects.filter(id__in=set(user_ids)).values_list('id', flat=True)
    )
    for uid in valid_ids:
        ApprovalAssignment.objects.create(record=record, node=node, assigned_to_id=uid)


def _complete_assignments(record, node):
    ApprovalAssignment.objects.filter(
        record=record, node=node, status='pending',
    ).update(status='completed', completed_at=timezone.now())


def _check_can_handle(record, user):
    if getattr(user, 'is_superuser', False):
        return
    pending = ApprovalAssignment.objects.filter(
        record=record, node=record.current_node, status='pending',
    )
    if pending.exists() and not pending.filter(assigned_to=user).exists():
        raise ValueError('当前审批节点未分配给该用户')


def _notify(record, action, operator):
    handler = _HANDLERS.get(record.doc_type)
    if handler:
        handler(action, record, operator)


def _advance(record, operator):
    """流转到下一人工节点；无后续节点 → 审批通过并回调。"""
    nodes = _actionable_nodes(record.flow, record.context or {})
    node_ids = [n.id for n in nodes]
    try:
        index = node_ids.index(record.current_node_id) if record.current_node_id else -1
    except ValueError:
        index = -1
    next_node = nodes[index + 1] if index + 1 < len(nodes) else None

    if next_node is None:
        record.status = 'approved'
        record.approved_at = timezone.now()
        record.current_node = None
        record.save(update_fields=['status', 'approved_at', 'current_node', 'updated_at'])
        _log(record, operator, 'comment', '审批流程结束：通过')
        _notify(record, 'approved', operator)
        return
    record.current_node = next_node
    record.save(update_fields=['current_node', 'updated_at'])
    _create_assignments(record, next_node)
    _log(record, operator, 'assign', f'流转至节点：{next_node.name}')


@transaction.atomic
def request_approval(doc_type, obj, operator=None, ctx=None):
    """按策略发起审批。

    返回 None = 未命中策略（免审直通，调用方照常执行）；
    返回审批记录 = 已发起（status=pending 需人工审批；approved 为全自动节点直通）。
    同一单据已有待审批任务时抛 ValueError；历史终态记录复用（重置为新一轮审批）。
    """
    ctx = ctx or {}
    policy = find_policy(doc_type, ctx)
    if policy is None:
        return None

    content_type = ContentType.objects.get_for_model(obj)
    record = ApprovalRecord.objects.filter(
        content_type=content_type, object_id=obj.pk,
    ).first()
    if record is not None and record.status == 'pending':
        raise ValueError(f'该单据已有待审批任务（{record.flow.name}），不能重复提交')

    if record is None:
        record = ApprovalRecord(content_type=content_type, object_id=obj.pk)
        for attr, value in scope_ownership(operator).items():
            setattr(record, attr, value)
    record.doc_type = doc_type
    record.flow = policy.flow
    record.context = ctx
    record.status = 'pending'
    record.current_node = None
    record.created_by = operator
    record.approved_at = None
    record.rejected_at = None
    record.cancelled_at = None
    record.expired_at = None
    record.save()
    _log(record, operator, 'assign', f'提交审批：{policy.name}')
    _advance(record, operator)
    return record


@transaction.atomic
def approve_record(record, operator, comment=''):
    record = ApprovalRecord.objects.select_for_update().get(pk=record.pk)
    if record.status != 'pending':
        raise ValueError(f'审批单当前状态（{record.get_status_display()}）不能审批')
    _check_can_handle(record, operator)
    _complete_assignments(record, record.current_node)
    _log(record, operator, 'approve', comment)
    _advance(record, operator)
    return record


@transaction.atomic
def reject_record(record, operator, comment=''):
    record = ApprovalRecord.objects.select_for_update().get(pk=record.pk)
    if record.status != 'pending':
        raise ValueError(f'审批单当前状态（{record.get_status_display()}）不能驳回')
    _check_can_handle(record, operator)
    _complete_assignments(record, record.current_node)
    _log(record, operator, 'reject', comment)
    record.status = 'rejected'
    record.rejected_at = timezone.now()
    record.current_node = None
    record.save(update_fields=['status', 'rejected_at', 'current_node', 'updated_at'])
    _notify(record, 'rejected', operator)
    return record


@transaction.atomic
def cancel_pending_approvals(obj, operator=None):
    """单据取消/作废时终止其待审批任务。"""
    content_type = ContentType.objects.get_for_model(obj)
    records = ApprovalRecord.objects.filter(
        content_type=content_type, object_id=obj.pk, status='pending',
    )
    for record in records:
        record.status = 'cancelled'
        record.cancelled_at = timezone.now()
        record.current_node = None
        record.save(update_fields=['status', 'cancelled_at', 'current_node', 'updated_at'])
        _log(record, operator, 'cancel', '单据取消，审批自动终止')
    return records.count()


def purge_approvals(obj):
    """删除单据时清理其审批记录（避免主键复用撞唯一约束）。"""
    content_type = ContentType.objects.get_for_model(obj)
    deleted, _ = ApprovalRecord.objects.filter(
        content_type=content_type, object_id=obj.pk,
    ).delete()
    return deleted


def pending_approval_for(obj):
    """返回单据当前的待审批记录（无则 None）。"""
    content_type = ContentType.objects.get_for_model(obj)
    return (
        ApprovalRecord.objects
        .filter(content_type=content_type, object_id=obj.pk, status='pending')
        .select_related('flow', 'current_node')
        .first()
    )
