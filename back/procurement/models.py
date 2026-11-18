"""M3-2 采购申请与询价（Spec §7.1）。

链路：Requisition（需求部门）→ 审批 → RfQ（邀请报价/比价）→ PurchaseOrder（现有）。
数量用 Decimal(18,4)、报价单价 Decimal(18,6)，与大宗预留口径一致（BULK_TRADE_SPEC R2）。
"""
from decimal import Decimal

from django.conf import settings
from django.db import models

from common_doc.doc_status import DocStatus
from common_doc.models import DocumentModel, ShadowDocStatusMixin
from roles.data_scope import scoped_manager


class Requisition(ShadowDocStatusMixin, models.Model):
    """采购申请：需求部门提出 → 提交审批 → 通过后可转采购单。"""

    class Status(models.TextChoices):
        DRAFT = 'draft', '草稿'
        SUBMITTED = 'submitted', '已提交'
        APPROVED = 'approved', '已批准'
        CONVERTED = 'converted', '已转采购单'
        CANCELLED = 'cancelled', '已取消'

    DOC_STATUS_MAP = {
        Status.DRAFT: DocStatus.DRAFTED,
        Status.SUBMITTED: DocStatus.IN_PROGRESS,
        Status.APPROVED: DocStatus.IN_PROGRESS,
        Status.CONVERTED: DocStatus.COMPLETED,
        Status.CANCELLED: DocStatus.VOIDED,
    }

    objects = scoped_manager('created_by', 'department', 'org')

    code = models.CharField(max_length=50, unique=True, verbose_name='申请单号')
    requester = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='requisitions', verbose_name='申请人',
    )
    department = models.ForeignKey(
        'roles.Department', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='requisitions', verbose_name='需求部门',
    )
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='requisitions', verbose_name='所属组织',
    )
    warehouse = models.ForeignKey(
        'warehouse.Warehouse', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='requisitions', verbose_name='建议收货仓库',
    )
    partner = models.ForeignKey(
        'partners.BusinessPartner', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='requisitions', verbose_name='建议供应商',
    )
    status = models.CharField(
        max_length=12, choices=Status.choices, default=Status.DRAFT, verbose_name='状态',
    )
    required_date = models.DateField(null=True, blank=True, verbose_name='需求日期')
    total_estimated_amount = models.DecimalField(
        max_digits=18, decimal_places=2, default=0, verbose_name='预估金额',
    )
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    purchase_order = models.OneToOneField(
        'purchase.PurchaseOrder', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='source_requisition', verbose_name='转成的采购单',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='requisitions_created', verbose_name='创建人',
    )
    submitted_at = models.DateTimeField(null=True, blank=True, verbose_name='提交时间')
    approved_at = models.DateTimeField(null=True, blank=True, verbose_name='批准时间')
    converted_at = models.DateTimeField(null=True, blank=True, verbose_name='转单时间')
    cancelled_at = models.DateTimeField(null=True, blank=True, verbose_name='取消时间')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '采购申请'
        verbose_name_plural = '采购申请'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.code}（{self.get_status_display()}）'


class RequisitionLine(models.Model):
    """采购申请行：SKU × 需求数量（18,4）× 预估单价（18,6）。"""

    requisition = models.ForeignKey(
        Requisition, on_delete=models.CASCADE,
        related_name='lines', verbose_name='采购申请',
    )
    sku = models.ForeignKey(
        'products.Sku', on_delete=models.PROTECT,
        related_name='requisition_lines', verbose_name='SKU',
    )
    quantity = models.DecimalField(max_digits=18, decimal_places=4, verbose_name='需求数量')
    uom = models.ForeignKey(
        'common_doc.UOM', null=True, blank=True, on_delete=models.PROTECT,
        related_name='requisition_lines', verbose_name='计量单位',
    )
    estimated_price = models.DecimalField(
        max_digits=18, decimal_places=6, default=0, verbose_name='预估单价',
    )
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='行备注')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '采购申请行'
        verbose_name_plural = '采购申请行'
        ordering = ['id']
        unique_together = [['requisition', 'sku']]

    def __str__(self):
        return f'{self.requisition.code} - {self.sku} x {self.quantity}'

    @property
    def amount(self):
        return self.quantity * self.estimated_price


class RfQ(ShadowDocStatusMixin, models.Model):
    """询价单（Request for Quotation）：邀请供应商 → 报价 → 比价 → 授标 → 转采购单。"""

    class Status(models.TextChoices):
        DRAFT = 'draft', '草稿'
        SENT = 'sent', '询价中'
        AWARDED = 'awarded', '已授标'
        CONVERTED = 'converted', '已转采购单'
        CANCELLED = 'cancelled', '已取消'

    DOC_STATUS_MAP = {
        Status.DRAFT: DocStatus.DRAFTED,
        Status.SENT: DocStatus.IN_PROGRESS,
        Status.AWARDED: DocStatus.IN_PROGRESS,
        Status.CONVERTED: DocStatus.COMPLETED,
        Status.CANCELLED: DocStatus.VOIDED,
    }

    objects = scoped_manager('created_by', 'department', 'org')

    code = models.CharField(max_length=50, unique=True, verbose_name='询价单号')
    requisition = models.ForeignKey(
        Requisition, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='rfqs', verbose_name='来源采购申请',
    )
    buyer = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='rfqs', verbose_name='采购员',
    )
    department = models.ForeignKey(
        'roles.Department', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='rfqs', verbose_name='所属部门',
    )
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='rfqs', verbose_name='所属组织',
    )
    warehouse = models.ForeignKey(
        'warehouse.Warehouse', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='rfqs', verbose_name='收货仓库',
    )
    currency = models.ForeignKey(
        'common_doc.Currency', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='rfqs', verbose_name='报价币种',
    )
    status = models.CharField(
        max_length=12, choices=Status.choices, default=Status.DRAFT, verbose_name='状态',
    )
    due_date = models.DateField(null=True, blank=True, verbose_name='报价截止日')
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    awarded_response = models.ForeignKey(
        'procurement.RfQResponse', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='+', verbose_name='中标报价',
    )
    purchase_order = models.OneToOneField(
        'purchase.PurchaseOrder', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='source_rfq', verbose_name='转成的采购单',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='rfqs_created', verbose_name='创建人',
    )
    sent_at = models.DateTimeField(null=True, blank=True, verbose_name='发出时间')
    awarded_at = models.DateTimeField(null=True, blank=True, verbose_name='授标时间')
    converted_at = models.DateTimeField(null=True, blank=True, verbose_name='转单时间')
    cancelled_at = models.DateTimeField(null=True, blank=True, verbose_name='取消时间')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '询价单'
        verbose_name_plural = '询价单'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.code}（{self.get_status_display()}）'


class RfQLine(models.Model):
    """询价行：需求数量 + 目标价（可空）。"""

    rfq = models.ForeignKey(
        RfQ, on_delete=models.CASCADE, related_name='lines', verbose_name='询价单',
    )
    sku = models.ForeignKey(
        'products.Sku', on_delete=models.PROTECT,
        related_name='rfq_lines', verbose_name='SKU',
    )
    quantity = models.DecimalField(max_digits=18, decimal_places=4, verbose_name='需求数量')
    uom = models.ForeignKey(
        'common_doc.UOM', null=True, blank=True, on_delete=models.PROTECT,
        related_name='rfq_lines', verbose_name='计量单位',
    )
    target_price = models.DecimalField(
        max_digits=18, decimal_places=6, null=True, blank=True, verbose_name='目标单价',
    )
    required_date = models.DateField(null=True, blank=True, verbose_name='需求日期')
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='行备注')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '询价行'
        verbose_name_plural = '询价行'
        ordering = ['id']
        unique_together = [['rfq', 'sku']]

    def __str__(self):
        return f'{self.rfq.code} - {self.sku} x {self.quantity}'


class RfQInvite(models.Model):
    """受邀供应商（同一询价单同一供应商仅一条）。"""

    rfq = models.ForeignKey(
        RfQ, on_delete=models.CASCADE, related_name='invites', verbose_name='询价单',
    )
    partner = models.ForeignKey(
        'partners.BusinessPartner', on_delete=models.CASCADE,
        related_name='rfq_invites', verbose_name='供应商',
    )
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    invited_at = models.DateTimeField(auto_now_add=True, verbose_name='邀请时间')

    class Meta:
        verbose_name = '询价邀请'
        verbose_name_plural = '询价邀请'
        ordering = ['id']
        unique_together = [['rfq', 'partner']]

    def __str__(self):
        return f'{self.rfq.code} → {self.partner}'


class RfQResponse(models.Model):
    """供应商报价单（同一询价单×供应商唯一）。"""

    class Status(models.TextChoices):
        DRAFT = 'draft', '草稿'
        SUBMITTED = 'submitted', '已提交'

    rfq = models.ForeignKey(
        RfQ, on_delete=models.CASCADE, related_name='responses', verbose_name='询价单',
    )
    partner = models.ForeignKey(
        'partners.BusinessPartner', on_delete=models.PROTECT,
        related_name='rfq_responses', verbose_name='供应商',
    )
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.DRAFT, verbose_name='状态',
    )
    valid_until = models.DateField(null=True, blank=True, verbose_name='报价有效期至')
    total_amount = models.DecimalField(
        max_digits=18, decimal_places=2, default=0, verbose_name='报价总额',
    )
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='rfq_responses_created', verbose_name='录入人',
    )
    submitted_at = models.DateTimeField(null=True, blank=True, verbose_name='提交时间')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '询价报价'
        verbose_name_plural = '询价报价'
        ordering = ['id']
        unique_together = [['rfq', 'partner']]

    def __str__(self):
        return f'{self.rfq.code} / {self.partner}（{self.get_status_display()}）'


class RfQResponseLine(models.Model):
    """报价行：对应询价行 × 报价数量/单价/交期。"""

    response = models.ForeignKey(
        RfQResponse, on_delete=models.CASCADE,
        related_name='lines', verbose_name='报价单',
    )
    rfq_line = models.ForeignKey(
        RfQLine, on_delete=models.PROTECT,
        related_name='quotes', verbose_name='询价行',
    )
    quantity = models.DecimalField(max_digits=18, decimal_places=4, verbose_name='报价数量')
    unit_price = models.DecimalField(max_digits=18, decimal_places=6, verbose_name='报价单价')
    lead_time_days = models.PositiveIntegerField(default=0, verbose_name='交期（天）')
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='行备注')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '询价报价行'
        verbose_name_plural = '询价报价行'
        ordering = ['id']
        unique_together = [['response', 'rfq_line']]

    def __str__(self):
        return f'{self.response} - {self.rfq_line.sku} @ {self.unit_price}'

    def effective_unit_price(self, quantity=None):
        """按数量取适用单价：命中阶梯区间用阶梯价，否则回退报价行基础单价。"""
        qty = self.quantity if quantity is None else Decimal(str(quantity))
        for tier in self.tiers.all():
            if qty >= tier.min_quantity and (tier.max_quantity is None or qty <= tier.max_quantity):
                return tier.unit_price
        return self.unit_price

    @property
    def amount(self):
        return self.quantity * self.effective_unit_price(self.quantity)


class RfQResponseTier(models.Model):
    """报价阶梯：供应商按起订数量分档给价（区间左闭右闭，无上限档至多一条且为最高档）。"""

    line = models.ForeignKey(
        RfQResponseLine, on_delete=models.CASCADE,
        related_name='tiers', verbose_name='报价行',
    )
    min_quantity = models.DecimalField(max_digits=18, decimal_places=4, verbose_name='起订数量')
    max_quantity = models.DecimalField(
        max_digits=18, decimal_places=4, null=True, blank=True, verbose_name='截止数量',
    )
    unit_price = models.DecimalField(max_digits=18, decimal_places=6, verbose_name='阶梯单价')
    lead_time_days = models.PositiveIntegerField(default=0, verbose_name='交期（天）')
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '报价数量阶梯'
        verbose_name_plural = '报价数量阶梯'
        ordering = ['min_quantity', 'id']

    def __str__(self):
        upper = self.max_quantity if self.max_quantity is not None else '∞'
        return f'{self.line_id} [{self.min_quantity}, {upper}] @ {self.unit_price}'


# ---------------------------------------------------------------------------
# M3-3 三单匹配 / 批量发票（Spec §7.1）
# ---------------------------------------------------------------------------

class MatchPO(models.Model):
    """三单匹配-订单侧：发票行 ↔ 采购单行，记录数量与价差。"""

    class Status(models.TextChoices):
        MATCHED = 'matched', '完全匹配'
        PRICE_DIFF = 'price_diff', '价差'
        QTY_DIFF = 'qty_diff', '量差'
        BOTH = 'both', '量价差异'

    invoice_line = models.OneToOneField(
        'accounting.InvoiceLine', on_delete=models.CASCADE,
        related_name='match_po', verbose_name='发票行',
    )
    purchase_order_item = models.ForeignKey(
        'purchase.PurchaseOrderItem', on_delete=models.PROTECT,
        related_name='match_po_lines', verbose_name='采购单行',
    )
    ordered_quantity = models.DecimalField(max_digits=18, decimal_places=4, verbose_name='订货数量')
    received_quantity = models.DecimalField(max_digits=18, decimal_places=4, verbose_name='已收数量快照')
    invoiced_quantity = models.DecimalField(max_digits=18, decimal_places=4, verbose_name='开票数量')
    quantity_diff = models.DecimalField(max_digits=18, decimal_places=4, verbose_name='数量差异')
    po_unit_price = models.DecimalField(max_digits=18, decimal_places=6, verbose_name='订单单价')
    invoice_unit_price = models.DecimalField(max_digits=18, decimal_places=6, verbose_name='开票单价')
    price_diff_amount = models.DecimalField(max_digits=18, decimal_places=2, default=0, verbose_name='价差金额')
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.MATCHED, verbose_name='匹配结果')
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '三单匹配-订单侧'
        verbose_name_plural = '三单匹配-订单侧'
        ordering = ['id']

    def __str__(self):
        return f'{self.invoice_line_id} / {self.purchase_order_item_id}（{self.get_status_display()}）'


class MatchInv(models.Model):
    """三单匹配-收货侧：发票行 ↔ 收货行，记录已收/开票数量差异。"""

    class Status(models.TextChoices):
        MATCHED = 'matched', '完全匹配'
        QTY_DIFF = 'qty_diff', '量差'

    invoice_line = models.OneToOneField(
        'accounting.InvoiceLine', on_delete=models.CASCADE,
        related_name='match_inv', verbose_name='发票行',
    )
    inout_line = models.ForeignKey(
        'warehouse.InOutLine', null=True, blank=True, on_delete=models.PROTECT,
        related_name='match_inv_lines', verbose_name='收货行',
    )
    received_quantity = models.DecimalField(max_digits=18, decimal_places=4, verbose_name='已收数量')
    invoiced_quantity = models.DecimalField(max_digits=18, decimal_places=4, verbose_name='开票数量')
    quantity_diff = models.DecimalField(max_digits=18, decimal_places=4, verbose_name='数量差异')
    amount_diff = models.DecimalField(max_digits=18, decimal_places=2, default=0, verbose_name='金额差异')
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.MATCHED, verbose_name='匹配结果')
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '三单匹配-收货侧'
        verbose_name_plural = '三单匹配-收货侧'
        ordering = ['id']

    def __str__(self):
        return f'{self.invoice_line_id} / {self.inout_line_id}（{self.get_status_display()}）'


class InvoiceBatch(DocumentModel):
    """批量发票（对标 C_InvoiceBatch）：归集同供应商的草稿采购发票，一次性过账。"""

    doc_type = 'invoice_batch'

    objects = scoped_manager('created_by', 'org')

    doc_no = models.CharField(max_length=32, unique=True, verbose_name='批次号')
    partner = models.ForeignKey(
        'partners.BusinessPartner', null=True, blank=True, on_delete=models.PROTECT,
        related_name='invoice_batches', verbose_name='供应商',
    )
    doc_date = models.DateField(verbose_name='批次日期')
    description = models.CharField(max_length=300, blank=True, default='', verbose_name='摘要')
    total_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0, verbose_name='合计金额')
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='invoice_batches', verbose_name='所属组织',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='invoice_batches_created', verbose_name='制单人',
    )
    completed_at = models.DateTimeField(null=True, blank=True, verbose_name='过账时间')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '批量发票'
        verbose_name_plural = '批量发票'
        ordering = ['-doc_date', '-id']

    def __str__(self):
        return f'{self.doc_no}（{self.lines.count()} 张）'

    @property
    def invoice_count(self):
        return self.lines.count()

    def before_complete(self, operator=None, **ctx):
        from common_doc.exceptions import DocActionError

        lines = list(self.lines.select_related('invoice'))
        if not lines:
            raise DocActionError('批量发票至少需要一张发票', code='invoice_batch_empty', field='lines')
        for line in lines:
            invoice = line.invoice
            from common_doc.doc_status import DocStatus

            if invoice.direction != 'purchase':
                raise DocActionError(
                    f'{invoice.doc_no} 不是采购发票', code='invoice_batch_direction', field='lines',
                )
            if invoice.is_return:
                raise DocActionError(
                    f'{invoice.doc_no} 是红字发票，不能批量过账', code='invoice_batch_return', field='lines',
                )
            if invoice.doc_status != DocStatus.DRAFTED:
                raise DocActionError(
                    f'{invoice.doc_no} 不是草稿状态', code='invoice_batch_status', field='lines',
                )
            if self.partner_id and invoice.partner_id != self.partner_id:
                raise DocActionError(
                    f'{invoice.doc_no} 与批次供应商不一致', code='invoice_batch_partner', field='lines',
                )

    def after_complete(self, operator=None, **ctx):
        from common_doc.engine import apply_action

        if self.partner_id is None:
            first = self.lines.select_related('invoice').first()
            if first is not None:
                self.partner = first.invoice.partner
                self.save(update_fields=['partner', 'updated_at'])
        for line in self.lines.select_related('invoice'):
            apply_action(line.invoice, 'complete', operator=operator)
        from django.utils import timezone

        self.completed_at = timezone.now()
        self.save(update_fields=['completed_at', 'updated_at'])


class InvoiceBatchLine(models.Model):
    """批量发票明细：引用一张草稿采购发票。"""

    batch = models.ForeignKey(
        InvoiceBatch, on_delete=models.CASCADE,
        related_name='lines', verbose_name='批量发票',
    )
    invoice = models.ForeignKey(
        'accounting.Invoice', on_delete=models.PROTECT,
        related_name='batch_lines', verbose_name='采购发票',
    )
    amount = models.DecimalField(max_digits=14, decimal_places=2, default=0, verbose_name='发票金额')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '批量发票明细'
        verbose_name_plural = '批量发票明细'
        ordering = ['id']
        unique_together = [['batch', 'invoice']]

    def __str__(self):
        return f'{self.batch.doc_no} / {self.invoice.doc_no}'
