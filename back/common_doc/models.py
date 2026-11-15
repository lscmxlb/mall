"""统一单据模型基类（新单据）与旧单据影子字段派生（D26，spec §3.3）。"""
from django.db import models

from .doc_status import DocStatus, Posted


class DocStateFields(models.Model):
    doc_status = models.CharField(
        max_length=2, choices=DocStatus.choices, default=DocStatus.DRAFTED,
        db_index=True, verbose_name='单据状态',
    )
    posted = models.CharField(
        max_length=1, choices=Posted.choices, default=Posted.NOT_POSTED,
        verbose_name='过账状态',
    )
    posting_note = models.TextField(blank=True, default='', verbose_name='过账备注')

    class Meta:
        abstract = True


class DocumentModel(DocStateFields):
    """新单据基类：doc_status 由 common_doc.engine.apply_action 驱动。

    doc_type 用于过账适配器注册表查找；approval_doc_type 设为 workflow 的 doc_type
    即接入审批门（complete 命中策略时转 InProgress 等审批回调）。
    """

    doc_type = None
    approval_doc_type = None

    class Meta:
        abstract = True

    def approval_context(self):
        """审批策略条件上下文（amount/quantity/partner_id/sku_id 等）。"""
        return {}


class ShadowDocStatusMixin(DocStateFields):
    """旧单据影子字段：旧 status 仍是唯一事实源，doc_status 由 save() 派生。

    不用 post_save 信号：四个旧单据的状态写入全部走 save(update_fields=[...]) 白名单，
    信号里改 instance 不落库，补一次 save 又会二次触发全局 audit（audit/signals.py 无 sender 过滤）。
    在 save() 内派生并补进 update_fields，单条 UPDATE、原子、不重复审计。
    """

    DOC_STATUS_MAP = {}

    class Meta:
        abstract = True

    def save(self, force_insert=False, force_update=False, using=None, update_fields=None):
        self.doc_status = self.DOC_STATUS_MAP.get(self.status, DocStatus.DRAFTED)
        if update_fields is not None and 'status' in update_fields and 'doc_status' not in update_fields:
            update_fields = list(update_fields) + ['doc_status']
        return super().save(
            force_insert=force_insert, force_update=force_update,
            using=using, update_fields=update_fields,
        )
