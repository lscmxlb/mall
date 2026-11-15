"""状态机转移表与常量口径（D26，spec §3）。"""
from django.test import SimpleTestCase

from common_doc.doc_status import (
    DOC_STATUS_TRANSITIONS,
    REACTIVATE_BLOCKED_WHEN_POSTED,
    TERMINAL_DOC_STATUSES,
    DocAction,
    DocStatus,
    Posted,
    allowed_actions,
    is_valid_action,
    target_status,
)


class DocStatusConstantsTest(SimpleTestCase):
    def test_seven_statuses(self):
        self.assertEqual(len(DocStatus.choices), 7)
        self.assertEqual(
            [value for value, _ in DocStatus.choices],
            ['DR', 'IP', 'CO', 'CL', 'VO', 'RE', 'NA'],
        )

    def test_eight_unique_actions(self):
        # spec v1.0 把 reactivate 写重了，这里必须是 8 个不重复动作
        values = [value for value, _ in DocAction.choices]
        self.assertEqual(len(values), 8)
        self.assertEqual(len(set(values)), 8)

    def test_posted_uses_compiere_nine_codes(self):
        # Compiere Doc.java：p=PeriodClosed、Y=Posted、e=DocumentError（大小写敏感）
        self.assertEqual(
            [value for value, _ in Posted.choices],
            ['N', 'b', 'c', 'p', 'i', 'y', 'Y', 'E', 'e'],
        )

    def test_every_status_has_transition_entry(self):
        self.assertEqual(set(DOC_STATUS_TRANSITIONS), set(DocStatus.values))


class TransitionsTest(SimpleTestCase):
    def test_draft_paths(self):
        self.assertEqual(target_status(DocStatus.DRAFTED, DocAction.PREPARE), DocStatus.IN_PROGRESS)
        self.assertEqual(target_status(DocStatus.DRAFTED, DocAction.COMPLETE), DocStatus.COMPLETED)
        self.assertEqual(target_status(DocStatus.DRAFTED, DocAction.VOID), DocStatus.VOIDED)

    def test_in_progress_paths(self):
        self.assertEqual(target_status(DocStatus.IN_PROGRESS, DocAction.APPROVE), DocStatus.COMPLETED)
        self.assertEqual(target_status(DocStatus.IN_PROGRESS, DocAction.REJECT), DocStatus.NOT_APPROVED)
        self.assertEqual(target_status(DocStatus.IN_PROGRESS, DocAction.COMPLETE), DocStatus.COMPLETED)

    def test_completed_paths(self):
        self.assertEqual(target_status(DocStatus.COMPLETED, DocAction.CLOSE), DocStatus.CLOSED)
        self.assertEqual(target_status(DocStatus.COMPLETED, DocAction.REVERSE), DocStatus.REVERSED)
        self.assertEqual(target_status(DocStatus.COMPLETED, DocAction.REACTIVATE), DocStatus.IN_PROGRESS)

    def test_closed_and_not_approved_reactivate(self):
        self.assertEqual(target_status(DocStatus.CLOSED, DocAction.REACTIVATE), DocStatus.IN_PROGRESS)
        self.assertEqual(target_status(DocStatus.NOT_APPROVED, DocAction.REACTIVATE), DocStatus.DRAFTED)
        self.assertEqual(target_status(DocStatus.NOT_APPROVED, DocAction.VOID), DocStatus.VOIDED)

    def test_terminal_statuses_have_no_actions(self):
        for status in TERMINAL_DOC_STATUSES:
            self.assertEqual(allowed_actions(status), frozenset())
            for action in DocAction.values:
                self.assertFalse(is_valid_action(status, action))

    def test_invalid_action_returns_none(self):
        self.assertIsNone(target_status(DocStatus.DRAFTED, DocAction.APPROVE))
        self.assertIsNone(target_status(DocStatus.CLOSED, DocAction.COMPLETE))
        self.assertFalse(is_valid_action(DocStatus.DRAFTED, DocAction.CLOSE))

    def test_reactivate_blocked_set(self):
        self.assertEqual(REACTIVATE_BLOCKED_WHEN_POSTED, {DocStatus.COMPLETED, DocStatus.CLOSED})
