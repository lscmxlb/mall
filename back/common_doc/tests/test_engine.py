"""动作引擎：状态迁移、过账解耦、钩子、审批门（spec §3.2 §3.4）。"""
from types import SimpleNamespace
from unittest.mock import patch

from django.db import connection, models
from django.test import TestCase

from common_doc.doc_status import DocAction, DocStatus, Posted
from common_doc.engine import apply_action
from common_doc.exceptions import DocActionError, InvalidActionError
from common_doc.models import DocumentModel
from common_doc.registry import register_posting_adapter, unregister_posting_adapter


class SampleDoc(DocumentModel):
    """测试用具体单据（common_doc 自身不含业务表，建表只在测试期存在）。"""

    doc_type = 'sample'
    code = models.CharField(max_length=30, unique=True)
    updated_at = models.DateTimeField(auto_now=True)

    hook_calls = []
    block_prepare = False

    class Meta:
        app_label = 'common_doc'

    def before_prepare(self, operator=None, **ctx):
        self.hook_calls.append(('before_prepare', operator))
        if self.block_prepare:
            raise DocActionError('库存不足', code='stock_insufficient', field='quantity')

    def after_prepare(self, operator=None, **ctx):
        self.hook_calls.append(('after_prepare', operator))

    def before_complete(self, operator=None, **ctx):
        self.hook_calls.append(('before_complete', operator))

    def after_complete(self, operator=None, **ctx):
        self.hook_calls.append(('after_complete', operator))

    def after_reverse(self, operator=None, **ctx):
        self.hook_calls.append(('after_reverse', operator))


class OkAdapter:
    def __init__(self):
        self.calls = []

    def post(self, doc):
        self.calls.append(doc.pk)
        doc.posted = Posted.POSTED
        doc.save(update_fields=['posted'])


class BrokenAdapter:
    def post(self, doc):
        raise RuntimeError('科目 1001 不存在')


class EngineTestCase(TestCase):
    @classmethod
    def setUpClass(cls):
        with connection.schema_editor() as editor:
            editor.create_model(SampleDoc)
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        with connection.schema_editor() as editor:
            editor.delete_model(SampleDoc)

    def setUp(self):
        SampleDoc.hook_calls = []
        SampleDoc.block_prepare = False
        unregister_posting_adapter('sample')
        self.doc = SampleDoc.objects.create(code='S001')

    def tearDown(self):
        unregister_posting_adapter('sample')

    def test_initial_state(self):
        self.assertEqual(self.doc.doc_status, DocStatus.DRAFTED)
        self.assertEqual(self.doc.posted, Posted.NOT_POSTED)

    def test_complete_without_adapter_leaves_posted_untouched(self):
        result = apply_action(self.doc, DocAction.COMPLETE)
        self.assertEqual(result.doc_status, DocStatus.COMPLETED)
        self.assertEqual(result.posted, Posted.NOT_POSTED)

    def test_prepare_then_approve(self):
        apply_action(self.doc, DocAction.PREPARE)
        result = apply_action(self.doc, DocAction.APPROVE)
        self.assertEqual(result.doc_status, DocStatus.COMPLETED)

    def test_reject_then_reactivate_to_draft(self):
        apply_action(self.doc, DocAction.PREPARE)
        rejected = apply_action(self.doc, DocAction.REJECT)
        self.assertEqual(rejected.doc_status, DocStatus.NOT_APPROVED)
        self.assertEqual(apply_action(rejected, DocAction.REACTIVATE).doc_status, DocStatus.DRAFTED)

    def test_invalid_action_raises_with_code(self):
        with self.assertRaises(InvalidActionError) as ctx:
            apply_action(self.doc, DocAction.CLOSE)
        self.assertEqual(ctx.exception.code, 'doc_action_not_allowed')
        self.assertEqual(ctx.exception.field, 'doc_status')
        self.assertEqual(ctx.exception.as_dict()['code'], 'doc_action_not_allowed')
        self.doc.refresh_from_db()
        self.assertEqual(self.doc.doc_status, DocStatus.DRAFTED)

    def test_hooks_run_in_order_with_operator(self):
        operator = SimpleNamespace(pk=7)
        apply_action(self.doc, DocAction.PREPARE, operator=operator)
        self.assertEqual(
            SampleDoc.hook_calls,
            [('before_prepare', operator), ('after_prepare', operator)],
        )

    def test_before_hook_abort_keeps_state(self):
        SampleDoc.block_prepare = True
        with self.assertRaises(DocActionError) as ctx:
            apply_action(self.doc, DocAction.PREPARE)
        self.assertEqual(ctx.exception.code, 'stock_insufficient')
        self.doc.refresh_from_db()
        self.assertEqual(self.doc.doc_status, DocStatus.DRAFTED)
        self.assertEqual(SampleDoc.hook_calls, [('before_prepare', None)])

    def test_adapter_success_marks_posted(self):
        adapter = OkAdapter()
        register_posting_adapter('sample', adapter)
        result = apply_action(self.doc, DocAction.COMPLETE)
        self.assertEqual(adapter.calls, [self.doc.pk])
        self.assertEqual(result.posted, Posted.POSTED)
        self.assertEqual(result.doc_status, DocStatus.COMPLETED)

    def test_adapter_failure_does_not_block_completion(self):
        register_posting_adapter('sample', BrokenAdapter())
        with self.assertLogs('common_doc.engine', level='ERROR'):
            result = apply_action(self.doc, DocAction.COMPLETE)
        self.assertEqual(result.doc_status, DocStatus.COMPLETED)
        self.assertEqual(result.posted, Posted.DOCUMENT_ERROR)
        self.assertIn('科目 1001 不存在', result.posting_note)
        result.refresh_from_db()
        self.assertEqual(result.posted, Posted.DOCUMENT_ERROR)

    def test_reactivate_blocked_after_posting(self):
        register_posting_adapter('sample', OkAdapter())
        apply_action(self.doc, DocAction.COMPLETE)
        with self.assertRaises(DocActionError) as ctx:
            apply_action(self.doc, DocAction.REACTIVATE)
        self.assertEqual(ctx.exception.code, 'doc_posted_locked')
        self.doc.refresh_from_db()
        self.assertEqual(self.doc.doc_status, DocStatus.COMPLETED)

    def test_reactivate_allowed_when_not_posted(self):
        apply_action(self.doc, DocAction.COMPLETE)
        self.assertEqual(apply_action(self.doc, DocAction.REACTIVATE).doc_status, DocStatus.IN_PROGRESS)

    def test_void_after_posting_becomes_reverse(self):
        register_posting_adapter('sample', OkAdapter())
        apply_action(self.doc, DocAction.COMPLETE)
        SampleDoc.hook_calls = []
        result = apply_action(self.doc, DocAction.VOID)
        self.assertEqual(result.doc_status, DocStatus.REVERSED)
        self.assertEqual(SampleDoc.hook_calls, [('after_reverse', None)])

    def test_void_without_posting_stays_void(self):
        apply_action(self.doc, DocAction.COMPLETE)
        self.assertEqual(apply_action(self.doc, DocAction.VOID).doc_status, DocStatus.VOIDED)

    def test_terminal_status_rejects_every_action(self):
        apply_action(self.doc, DocAction.VOID)
        for action in DocAction.values:
            with self.assertRaises(InvalidActionError):
                apply_action(self.doc, action)

    def test_complete_holds_at_in_progress_when_approval_pending(self):
        with patch.object(SampleDoc, 'approval_doc_type', 'sample'), \
                patch('workflow.services.request_approval') as request:
            request.return_value = SimpleNamespace(status='pending')
            result = apply_action(self.doc, DocAction.COMPLETE)
        self.assertEqual(result.doc_status, DocStatus.IN_PROGRESS)
        self.assertEqual(result.posted, Posted.NOT_POSTED)
        request.assert_called_once()

    def test_approval_granted_skips_second_approval_round(self):
        with patch.object(SampleDoc, 'approval_doc_type', 'sample'), \
                patch('workflow.services.request_approval') as request:
            result = apply_action(self.doc, DocAction.COMPLETE, approval_granted=True)
        request.assert_not_called()
        self.assertEqual(result.doc_status, DocStatus.COMPLETED)

    def test_close_then_reactivate(self):
        apply_action(self.doc, DocAction.COMPLETE)
        closed = apply_action(self.doc, DocAction.CLOSE)
        self.assertEqual(closed.doc_status, DocStatus.CLOSED)
        self.assertEqual(apply_action(closed, DocAction.REACTIVATE).doc_status, DocStatus.IN_PROGRESS)
