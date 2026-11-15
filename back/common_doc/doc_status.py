"""统一单据状态机常量与转移表（D26，spec §3）。

七态简化口径（2026-11-15 拍板）：不引入 Compiere 的 AP/IN/WP/WC/?? 等历史状态。
Posted 采用 Compiere 真实九码（serverRoot/.../acct/Doc.java:41-57），
注意 p=PeriodClosed、Y=Posted、e=DocumentError，与 spec v1.0 的误写不同。
"""
from django.db import models


class DocStatus(models.TextChoices):
    DRAFTED = 'DR', '草稿'
    IN_PROGRESS = 'IP', '处理中'
    COMPLETED = 'CO', '已完成'
    CLOSED = 'CL', '已关闭'
    VOIDED = 'VO', '已作废'
    REVERSED = 'RE', '已冲销'
    NOT_APPROVED = 'NA', '审批未通过'


class DocAction(models.TextChoices):
    PREPARE = 'prepare', '准备'
    COMPLETE = 'complete', '完成'
    APPROVE = 'approve', '审批通过'
    REJECT = 'reject', '审批拒绝'
    VOID = 'void', '作废'
    REVERSE = 'reverse', '冲销'
    CLOSE = 'close', '关闭'
    REACTIVATE = 'reactivate', '重新激活'


class Posted(models.TextChoices):
    NOT_POSTED = 'N', '未过账'
    NOT_BALANCED = 'b', '借贷不平衡'
    NOT_CONVERTIBLE = 'c', '无法折算'
    PERIOD_CLOSED = 'p', '期间已关闭'
    INVALID_ACCOUNT = 'i', '科目无效'
    POST_PREPARED = 'y', '已选待过账'
    POSTED = 'Y', '已过账'
    ERROR = 'E', '过账错误'
    DOCUMENT_ERROR = 'e', '单据错误'


# 已过账后仍允许 void，但引擎会转成 reverse 生成红冲（对标 MInvoice.voidIt → reverseCorrectIt）
DOC_STATUS_TRANSITIONS = {
    DocStatus.DRAFTED: {
        DocAction.PREPARE: DocStatus.IN_PROGRESS,
        DocAction.COMPLETE: DocStatus.COMPLETED,
        DocAction.VOID: DocStatus.VOIDED,
    },
    DocStatus.IN_PROGRESS: {
        DocAction.APPROVE: DocStatus.COMPLETED,
        DocAction.REJECT: DocStatus.NOT_APPROVED,
        DocAction.COMPLETE: DocStatus.COMPLETED,
        DocAction.VOID: DocStatus.VOIDED,
    },
    DocStatus.COMPLETED: {
        DocAction.CLOSE: DocStatus.CLOSED,
        DocAction.REVERSE: DocStatus.REVERSED,
        DocAction.REACTIVATE: DocStatus.IN_PROGRESS,
        DocAction.VOID: DocStatus.VOIDED,
    },
    DocStatus.CLOSED: {
        DocAction.REACTIVATE: DocStatus.IN_PROGRESS,
    },
    DocStatus.NOT_APPROVED: {
        DocAction.REACTIVATE: DocStatus.DRAFTED,
        DocAction.VOID: DocStatus.VOIDED,
    },
    DocStatus.VOIDED: {},
    DocStatus.REVERSED: {},
}

# 重新激活要求先撤销过账，否则已过账单据会被改回可编辑态
REACTIVATE_BLOCKED_WHEN_POSTED = frozenset({DocStatus.COMPLETED, DocStatus.CLOSED})

TERMINAL_DOC_STATUSES = frozenset({DocStatus.VOIDED, DocStatus.REVERSED})


def allowed_actions(doc_status):
    """当前状态允许的动作集合（终态为空）。"""
    return frozenset(DOC_STATUS_TRANSITIONS.get(doc_status, {}))


def is_valid_action(doc_status, action):
    return action in DOC_STATUS_TRANSITIONS.get(doc_status, {})


def target_status(doc_status, action):
    """返回动作的目标状态；非法动作返回 None。"""
    return DOC_STATUS_TRANSITIONS.get(doc_status, {}).get(action)
