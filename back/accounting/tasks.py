"""过账异步补偿（spec §5.4）：扫描已完成但未过账的单据，按单据幂等重试。"""
import logging

from celery import shared_task
from django.utils import timezone

from common_doc.doc_status import DocStatus, Posted
from common_doc.registry import get_posting_adapter
from scheduling.tasks import TenantTask, task_run

logger = logging.getLogger(__name__)

PENDING_STATUSES = (DocStatus.COMPLETED, DocStatus.CLOSED)
PENDING_POSTED = (Posted.NOT_POSTED, Posted.ERROR, Posted.DOCUMENT_ERROR)


@shared_task(bind=True, base=TenantTask)
def post_pending(self, tenant_code='', period=''):
    """按小时桶对每张待过账单据幂等重试；失败只记单据备注，不中断其它单据。"""
    from accounting.models import Invoice, Journal
    from finance.models import Allocation, Cash, Payment

    bucket = period or timezone.now().strftime('%Y%m%d%H')
    summary = {'posted': 0, 'failed': 0, 'skipped': 0}
    for model in (Journal, Invoice, Payment, Allocation, Cash):
        docs = model.objects.filter(
            doc_status__in=PENDING_STATUSES, posted__in=PENDING_POSTED,
        ).order_by('pk')
        for doc in docs.iterator(chunk_size=200):
            adapter = get_posting_adapter(doc.doc_type)
            if adapter is None:
                continue
            biz_id = f'{doc.doc_type}:{doc.pk}'
            with task_run(
                self.name, tenant_code=tenant_code, biz_type='posting',
                biz_id=biz_id, period=bucket,
            ) as run:
                if run is None:
                    summary['skipped'] += 1
                    continue
                try:
                    adapter.post(doc)
                except Exception as exc:
                    logger.exception('补偿过账失败 %s', biz_id)
                    doc.posted = Posted.DOCUMENT_ERROR
                    doc.posting_note = str(exc)[:2000]
                    doc.save(update_fields=['posted', 'posting_note'])
                    run.output = f'失败：{exc}'[:2000]
                    summary['failed'] += 1
                else:
                    run.output = '已过账'
                    summary['posted'] += 1
    return summary
