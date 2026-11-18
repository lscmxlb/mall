"""审批策略与审批单服务（D19）。

配置驱动：`ApprovalPolicy(doc_type, condition, flow)`；未命中任何启用策略 = 免审直通（出厂默认）。
单据模块经 `register_handler(doc_type, fn)` 注册审批结果回调，审批终态时由本层回调
（approved/rejected），模块侧执行对应动作（如采购单确认落态）。
"""
from decimal import ROUND_CEILING, Decimal, InvalidOperation

from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.db import transaction
from django.utils import timezone

from roles.data_scope import scope_ownership

from .models import (
    ApprovalAssignment,
    ApprovalLog,
    ApprovalNodeState,
    ApprovalPolicy,
    ApprovalRecord,
    ApprovalVote,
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

# common_doc.DocumentModel 子类：complete 命中策略后落到 InProgress，
# 审批终态由通用回调落 complete(approval_granted=True) / reject。
GENERIC_DOCUMENT_APPROVAL_TYPES = (
    'asset_depreciation',
    'asset_retirement',
    'payroll',
    'project_issue',
    'time_expense',
)


def register_handler(doc_type, handler):
    """注册单据审批结果回调：handler(action, record, operator)，action ∈ {approved, rejected}。"""
    _HANDLERS[doc_type] = handler


def document_approval_handler(action, record, operator):
    """通用 DocumentModel 审批回调。

    单据 complete 命中策略时已由引擎落成 InProgress（未过账）；通过后带
    approval_granted=True 再跑一次 complete（跳过二审并执行过账），驳回则落
    NotApproved。只处理仍停在 InProgress 的单据，已作废/已处理的忽略。
    """
    from common_doc.doc_status import DocAction, DocStatus
    from common_doc.engine import apply_action

    obj = record.content_object
    if obj is None or getattr(obj, 'doc_status', None) != DocStatus.IN_PROGRESS:
        return
    if action == 'approved':
        apply_action(obj, DocAction.COMPLETE, operator=operator, approval_granted=True)
    elif action == 'rejected':
        apply_action(obj, DocAction.REJECT, operator=operator)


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


def _stages(flow, ctx):
    """把可处理节点按 order 分组：相同 order = 并行分支，同组内节点同时推进。"""
    stages = []
    for node in _actionable_nodes(flow, ctx):
        if stages and stages[-1][0].order == node.order:
            stages[-1].append(node)
        else:
            stages.append([node])
    return stages


def _assignee_ids(node):
    if node.node_type == 'user' and node.user_id:
        user_ids = [node.user_id]
    elif node.node_type == 'role' and node.role_id:
        from roles.models import UserRole
        user_ids = list(
            UserRole.objects.filter(role_id=node.role_id).values_list('user_id', flat=True)
        )
    else:
        user_ids = []
    if not user_ids:
        return []
    valid_ids = set(
        get_user_model().objects.filter(id__in=set(user_ids)).values_list('id', flat=True)
    )
    return sorted(valid_ids)


def _create_assignments(record, node):
    """为用户/角色节点建立待办分派；无分派对象（如条件门）则由持权限者处理。"""
    ApprovalAssignment.objects.filter(record=record, node=node).delete()
    for uid in _assignee_ids(node):
        ApprovalAssignment.objects.create(record=record, node=node, assigned_to_id=uid)


def _complete_assignments(record, node):
    ApprovalAssignment.objects.filter(
        record=record, node=node, status='pending',
    ).update(status='completed', completed_at=timezone.now())


def _check_can_handle(record, user):
    if getattr(user, 'is_superuser', False):
        return
    # 并行阶段：只要在任一待处理节点被分派即可处理，不局限于 current_node
    my_pending = ApprovalAssignment.objects.filter(
        record=record, assigned_to=user, status='pending',
        node__record_states__record=record,
        node__record_states__status=ApprovalNodeState.Status.PENDING,
    )
    if my_pending.exists():
        return
    pending = ApprovalAssignment.objects.filter(
        record=record, status='pending',
        node__record_states__record=record,
        node__record_states__status=ApprovalNodeState.Status.PENDING,
    )
    if pending.exists():
        raise ValueError('当前审批节点未分配给该用户')


def _node_for_user(record, user):
    """并行阶段中，取该用户实际待办所在的节点；无分派则用当前节点。"""
    states = ApprovalNodeState.objects.filter(
        record=record, status=ApprovalNodeState.Status.PENDING,
    ).select_related('node')
    for state in states:
        if ApprovalAssignment.objects.filter(
            record=record, node=state.node, assigned_to=user, status='pending',
        ).exists():
            return state.node
    return record.current_node


def _notify(record, action, operator):
    handler = _HANDLERS.get(record.doc_type)
    if handler:
        handler(action, record, operator)


def _node_threshold(node, total):
    """节点通过所需票数：single/any=1，all=全部，ratio=按比例向上取整。"""
    if node.approval_mode == 'all':
        return max(total, 1)
    if node.approval_mode == 'ratio':
        ratio = Decimal(node.approval_ratio or 1)
        needed = int(
            (Decimal(max(total, 1)) * ratio).to_integral_value(rounding=ROUND_CEILING)
        )
        return max(needed, 1)
    return 1


def _start_stage(record, nodes, operator=None):
    """进入一个阶段：为同阶段所有节点建立进度与分派（并行分支同阶段）。"""
    for node in nodes:
        ApprovalNodeState.objects.update_or_create(
            record=record, node=node,
            defaults={'status': ApprovalNodeState.Status.PENDING, 'completed_at': None},
        )
        _create_assignments(record, node)
    record.current_node = nodes[0]
    record.save(update_fields=['current_node', 'updated_at'])
    _log(record, operator, 'assign', '进入节点：' + '、'.join(n.name for n in nodes))


def _maybe_complete_node(record, node):
    """按会签方式判断节点是否达到通过票数，达到则标记完成并结算分派。"""
    state = ApprovalNodeState.objects.filter(record=record, node=node).first()
    if state is None or state.status != ApprovalNodeState.Status.PENDING:
        return False
    total = ApprovalAssignment.objects.filter(record=record, node=node).count()
    votes = ApprovalVote.objects.filter(
        record=record, node=node, decision=ApprovalVote.Decision.APPROVE,
    ).count()
    if votes < _node_threshold(node, total):
        return False
    state.status = ApprovalNodeState.Status.APPROVED
    state.completed_at = timezone.now()
    state.save(update_fields=['status', 'completed_at'])
    _complete_assignments(record, node)
    return True


def _advance(record, operator):
    """推进到下一阶段；当前阶段未全部完成时只切换到下一个待办节点。"""
    stages = _stages(record.flow, record.context or {})
    index = -1
    if record.current_node_id:
        for i, stage in enumerate(stages):
            if any(node.id == record.current_node_id for node in stage):
                index = i
                break

    if index >= 0:
        stage = stages[index]
        states = {
            state.node_id: state
            for state in ApprovalNodeState.objects.filter(record=record, node__in=stage)
        }
        complete = all(
            states.get(node.id) and states[node.id].status == ApprovalNodeState.Status.APPROVED
            for node in stage
        )
        if not complete:
            pending = next(
                (node for node in stage
                 if not states.get(node.id)
                 or states[node.id].status == ApprovalNodeState.Status.PENDING),
                None,
            )
            if pending is not None and record.current_node_id != pending.id:
                record.current_node = pending
                record.save(update_fields=['current_node', 'updated_at'])
            return
        next_index = index + 1
    else:
        next_index = 0

    if next_index >= len(stages):
        record.status = 'approved'
        record.approved_at = timezone.now()
        record.current_node = None
        record.save(update_fields=['status', 'approved_at', 'current_node', 'updated_at'])
        _log(record, operator, 'comment', '审批流程结束：通过')
        _notify(record, 'approved', operator)
        return
    _start_stage(record, stages[next_index], operator)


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
    record.last_reminded_at = None
    record.save()
    record.node_states.all().delete()
    record.votes.all().delete()
    record.assignments.all().delete()
    _log(record, operator, 'assign', f'提交审批：{policy.name}')
    _advance(record, operator)
    return record


@transaction.atomic
def approve_record(record, operator, comment=''):
    record = ApprovalRecord.objects.select_for_update().get(pk=record.pk)
    if record.status != 'pending':
        raise ValueError(f'审批单当前状态（{record.get_status_display()}）不能审批')
    _check_can_handle(record, operator)
    node = _node_for_user(record, operator)
    if node is None:
        raise ValueError('当前没有待处理节点')
    if ApprovalVote.objects.filter(record=record, node=node, user=operator).exists():
        raise ValueError('您已处理过当前节点，请等待其他审批人')
    ApprovalVote.objects.create(
        record=record, node=node, user=operator,
        decision=ApprovalVote.Decision.APPROVE, comment=comment,
    )
    ApprovalAssignment.objects.filter(
        record=record, node=node, assigned_to=operator, status='pending',
    ).update(status='completed', completed_at=timezone.now())
    _log(record, operator, 'approve', comment)
    if _maybe_complete_node(record, node):
        _advance(record, operator)
    return record


@transaction.atomic
def reject_record(record, operator, comment=''):
    record = ApprovalRecord.objects.select_for_update().get(pk=record.pk)
    if record.status != 'pending':
        raise ValueError(f'审批单当前状态（{record.get_status_display()}）不能驳回')
    _check_can_handle(record, operator)
    node = _node_for_user(record, operator)
    if node is not None:
        ApprovalVote.objects.update_or_create(
            record=record, node=node, user=operator,
            defaults={'decision': ApprovalVote.Decision.REJECT, 'comment': comment},
        )
        ApprovalNodeState.objects.filter(record=record, node=node).update(
            status=ApprovalNodeState.Status.REJECTED, completed_at=timezone.now())
    ApprovalNodeState.objects.filter(
        record=record, status=ApprovalNodeState.Status.PENDING,
    ).update(status=ApprovalNodeState.Status.SKIPPED, completed_at=timezone.now())
    ApprovalAssignment.objects.filter(record=record, status='pending').update(
        status='completed', completed_at=timezone.now())
    _log(record, operator, 'reject', comment)
    record.status = 'rejected'
    record.rejected_at = timezone.now()
    record.current_node = None
    record.save(update_fields=['status', 'rejected_at', 'current_node', 'updated_at'])
    _notify(record, 'rejected', operator)
    return record


def _get_pending_record(record):
    record = ApprovalRecord.objects.select_for_update().get(pk=record.pk)
    if record.status != 'pending':
        raise ValueError(f'审批单当前状态（{record.get_status_display()}）不能处理')
    return record


@transaction.atomic
def add_assignee(record, user, operator, node=None, comment=''):
    """加签：在当前节点追加一名审批人（all/ratio 模式会相应提高通过票数）。"""
    record = _get_pending_record(record)
    node = node or record.current_node
    if node is None:
        raise ValueError('当前没有待处理节点')
    state = ApprovalNodeState.objects.filter(record=record, node=node).first()
    if state is None or state.status != ApprovalNodeState.Status.PENDING:
        raise ValueError('当前节点已处理，不能加签')
    if user is None:
        raise ValueError('加签用户不存在')
    if user.pk == operator.pk:
        raise ValueError('不能给自己加签')
    if ApprovalAssignment.objects.filter(
        record=record, node=node, assigned_to=user,
    ).exists():
        raise ValueError('该用户已在当前节点审批人中')
    ApprovalAssignment.objects.create(record=record, node=node, assigned_to=user)
    _log(record, operator, 'add_sign',
         f'加签 {user.username} 至节点「{node.name}」' + (f'：{comment}' if comment else ''))
    return record


@transaction.atomic
def reassign(record, from_user, to_user, operator, node=None, comment=''):
    """转办：把某待办从一名审批人转给另一人。"""
    record = _get_pending_record(record)
    node = node or record.current_node
    if node is None:
        raise ValueError('当前没有待处理节点')
    if to_user is None:
        raise ValueError('转办用户不存在')
    assignment = ApprovalAssignment.objects.filter(
        record=record, node=node, assigned_to=from_user, status='pending',
    ).first()
    if assignment is None:
        raise ValueError('该审批人在当前节点没有待办')
    if ApprovalAssignment.objects.filter(
        record=record, node=node, assigned_to=to_user,
    ).exists():
        raise ValueError('目标用户已在当前节点审批人中')
    assignment.assigned_to = to_user
    assignment.save(update_fields=['assigned_to'])
    _log(record, operator, 'reassign',
         f'转办 {from_user.username} → {to_user.username}（节点「{node.name}」）'
         + (f'：{comment}' if comment else ''))
    return record


@transaction.atomic
def return_to_node(record, node, operator, comment=''):
    """退回指定节点：清除该阶段及之后节点进度，重新进入指定阶段。"""
    record = _get_pending_record(record)
    _check_can_handle(record, operator)
    stages = _stages(record.flow, record.context or {})
    index = next(
        (i for i, stage in enumerate(stages) if any(n.id == node.id for n in stage)),
        None,
    )
    if index is None:
        raise ValueError('目标节点不在当前可执行路径中')
    stage_node_ids = [n.id for stage in stages[index:] for n in stage]
    ApprovalNodeState.objects.filter(
        record=record, node_id__in=stage_node_ids).delete()
    ApprovalVote.objects.filter(record=record, node_id__in=stage_node_ids).delete()
    ApprovalAssignment.objects.filter(
        record=record, node_id__in=stage_node_ids).delete()
    _log(record, operator, 'return',
         f'退回节点「{node.name}」' + (f'：{comment}' if comment else ''))
    _start_stage(record, stages[index], operator)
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
        ApprovalNodeState.objects.filter(
            record=record, status=ApprovalNodeState.Status.PENDING,
        ).update(status=ApprovalNodeState.Status.SKIPPED, completed_at=timezone.now())
        ApprovalAssignment.objects.filter(record=record, status='pending').update(
            status='completed', completed_at=timezone.now())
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


def remind_timeouts(now=None):
    """超时前催办（M4-4）：节点配置 remind_days，超期未处理则记一条催办日志。

    同一处理轮次只催办一次（last_reminded_at 不早于 updated_at 时跳过）；
    节点超时后由 scheduling.workflow_expire_timeouts 置为过期。
    """
    from datetime import timedelta

    now = now or timezone.now()
    reminded = 0
    records = (
        ApprovalRecord.objects
        .filter(status='pending', current_node__isnull=False)
        .select_related('current_node')
    )
    for record in records:
        days = record.current_node.remind_days
        if not days:
            continue
        if record.updated_at + timedelta(days=days) > now:
            continue
        if record.last_reminded_at and record.last_reminded_at >= record.updated_at:
            continue
        record.last_reminded_at = now
        record.save(update_fields=['last_reminded_at', 'updated_at'])
        _log(
            record, None, 'remind',
            f'节点「{record.current_node.name}」已超过 {days} 天未处理，系统催办',
        )
        reminded += 1
    return reminded
