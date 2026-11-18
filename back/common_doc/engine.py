"""单据动作引擎（spec §3.2 动作模板：before{Action} 校验 → 状态迁移 → after{Action} 钩子）。

并发：select_for_update + transaction.atomic（spec §3.5）。
过账独立于 doc_status（spec §3.4）：complete 不阻塞于过账，失败置 posted=e 并留 note，支持重过账。
"""
import logging

from django.db import transaction

from .doc_status import (
    REACTIVATE_BLOCKED_WHEN_POSTED,
    DocAction,
    DocStatus,
    Posted,
    is_valid_action,
    target_status,
)
from .exceptions import DocActionError, InvalidActionError
from .models import ShadowDocStatusMixin
from .registry import get_posting_adapter

logger = logging.getLogger(__name__)


def _resolve_target(doc, current, action, operator, approval_granted):
    """算出目标状态与生效动作（void 在已过账时转 reverse，对标 MInvoice.voidIt）。"""
    if action == DocAction.REACTIVATE and current in REACTIVATE_BLOCKED_WHEN_POSTED:
        if doc.posted == Posted.POSTED:
            raise DocActionError(
                '单据已过账，不能重新激活；请先冲销', code='doc_posted_locked', field='posted',
            )

    if action == DocAction.VOID and current == DocStatus.COMPLETED and doc.posted == Posted.POSTED:
        return DocStatus.REVERSED, DocAction.REVERSE

    if action == DocAction.COMPLETE and not approval_granted and doc.approval_doc_type:
        from workflow.services import request_approval

        record = request_approval(
            doc.approval_doc_type, doc, operator=operator, ctx=doc.approval_context(),
        )
        if record is not None and record.status == 'pending':
            return DocStatus.IN_PROGRESS, action
        if record is not None and record.status == 'approved':
            # 全自动审批流：回调仅在单据处于审批中(IP)时直接落完成；
            # 草稿直通时回调跳过，由本层按正常 complete 执行（副作用只跑一次）。
            fresh = type(doc).objects.filter(pk=doc.pk).values_list(
                'doc_status', flat=True).first()
            if fresh == DocStatus.COMPLETED:
                return None, action

    return target_status(current, action), action


def _post_document(doc):
    """同步过账入口：未注册适配器的单据跳过（M1 起由各业务 app 注册）。

    用 savepoint 包住适配器：PG 下适配器抛错会污染外层事务，
    不回滚到保存点就无法再写 posted=e。
    """
    adapter = get_posting_adapter(doc.doc_type) if doc.doc_type else None
    if adapter is None:
        return
    try:
        with transaction.atomic():
            adapter.post(doc)
    except Exception as exc:
        logger.exception('单据过账失败 doc_type=%s pk=%s', doc.doc_type, doc.pk)
        doc.posted = Posted.DOCUMENT_ERROR
        doc.posting_note = str(exc)[:2000]
        doc.save(update_fields=['posted', 'posting_note'])


def _update_fields(doc, fields):
    return [f for f in fields if f == 'doc_status' or hasattr(doc, f)]


@transaction.atomic
def apply_action(doc, action, operator=None, approval_granted=False, **ctx):
    """对单据执行一个动作，返回加锁刷新后的单据实例。

    approval_granted=True 表示本次 complete 由审批通过回调触发，跳过再次发起审批
    （否则 request_approval 会对同一单据再开一轮审批，形成死循环）。
    审批是否命中由 doc_status 是否为 InProgress 判定，审批记录用 workflow.pending_approval_for 取。
    """
    action = DocAction(action)
    if isinstance(doc, ShadowDocStatusMixin):
        raise DocActionError(
            '旧单据的 doc_status 是影子字段，请走各自服务层改 status',
            code='doc_legacy_shadow', field='doc_status',
        )
    locked = type(doc).objects.select_for_update().get(pk=doc.pk)
    current = locked.doc_status
    if not is_valid_action(current, action):
        raise InvalidActionError(current, action)

    before = getattr(locked, f'before_{action}', None)
    if callable(before):
        before(operator=operator, **ctx)

    target, effective_action = _resolve_target(locked, current, action, operator, approval_granted)

    if target is None:
        # 审批回调已同步改写状态（如全自动流），重新取库内最新值返回。
        return type(doc).objects.get(pk=locked.pk)

    locked.doc_status = target
    locked.save(update_fields=_update_fields(locked, ['doc_status', 'updated_at']))

    after = getattr(locked, f'after_{effective_action}', None)
    # complete 命中审批策略时单据只落 InProgress（等回调），after_complete 必须等真正完成；
    # 否则生成应付/出库/资产处置等副作用会在审批前提前发生。
    if callable(after) and not (
        effective_action == DocAction.COMPLETE and target != DocStatus.COMPLETED
    ):
        after(operator=operator, **ctx)

    if effective_action == DocAction.COMPLETE and target == DocStatus.COMPLETED:
        _post_document(locked)

    return locked
