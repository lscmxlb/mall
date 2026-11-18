"""M3-4 通用 B2B 销售链：报价单 → 销售订单 → 销售出库 → 销售发票 → 应收 → 收款核销。

销售订单与商城 `orders`（B2C）相互独立，但共用 `InOut`（库存）、
`accounting.Invoice`（发票）与 `finance.Receivable`（应收）。
数量 18,4 / 单价 18,6 为大宗交易（R2）预留精度；库存过账仍要求整数基本单位。
"""
from decimal import Decimal, ROUND_HALF_UP

from django.conf import settings
from django.db import models

from common_doc.doc_status import DocStatus
from common_doc.models import ShadowDocStatusMixin
from roles.data_scope import scoped_manager

MONEY = Decimal('0.01')
PRICE = Decimal('0.000001')
QTY = Decimal('0.0001')


class Quotation(ShadowDocStatusMixin, models.Model):
    """报价单（对标 C_Order(Quotation)）：报价 → 接受 → 转销售订单。"""

    class Status(models.TextChoices):
        DRAFT = 'draft', '草稿'
        SENT = 'sent', '已发出'
        ACCEPTED = 'accepted', '已接受'
        CONVERTED = 'converted', '已转订单'
        CANCELLED = 'cancelled', '已取消'

    DOC_STATUS_MAP = {
        Status.DRAFT: DocStatus.DRAFTED,
        Status.SENT: DocStatus.IN_PROGRESS,
        Status.ACCEPTED: DocStatus.IN_PROGRESS,
        Status.CONVERTED: DocStatus.COMPLETED,
        Status.CANCELLED: DocStatus.VOIDED,
    }

    objects = scoped_manager('created_by', 'department', 'org')

    code = models.CharField(max_length=50, unique=True, verbose_name='报价单号')
    partner = models.ForeignKey(
        'partners.BusinessPartner', on_delete=models.PROTECT,
        related_name='quotations', verbose_name='客户',
    )
    doc_date = models.DateField(verbose_name='报价日期')
    valid_until = models.DateField(null=True, blank=True, verbose_name='有效期至')
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.DRAFT, verbose_name='状态',
    )
    currency = models.ForeignKey(
        'common_doc.Currency', on_delete=models.PROTECT,
        related_name='quotations', verbose_name='币种',
    )
    conversion_rate = models.DecimalField(
        max_digits=18, decimal_places=8, default=1, verbose_name='折算汇率',
    )
    price_list = models.ForeignKey(
        'pricing.PriceList', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='quotations', verbose_name='价目表',
    )
    payment_term = models.ForeignKey(
        'finance.PaymentTerm', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='quotations', verbose_name='账期',
    )
    salesperson = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='quotations', verbose_name='销售员',
    )
    warehouse = models.ForeignKey(
        'warehouse.Warehouse', null=True, blank=True, on_delete=models.PROTECT,
        related_name='quotations', verbose_name='默认发货仓库',
    )
    total_amount = models.DecimalField(
        max_digits=18, decimal_places=2, default=0, verbose_name='报价金额',
    )
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='quotations_created', verbose_name='创建人',
    )
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='quotations', verbose_name='所属组织',
    )
    department = models.ForeignKey(
        'roles.Department', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='quotations', verbose_name='所属部门',
    )
    converted_order = models.OneToOneField(
        'sales.SalesOrder', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='source_quotation', verbose_name='转成的销售订单',
    )
    accepted_at = models.DateTimeField(null=True, blank=True, verbose_name='接受时间')
    cancelled_at = models.DateTimeField(null=True, blank=True, verbose_name='取消时间')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '报价单'
        verbose_name_plural = '报价单'
        ordering = ['-created_at']
        indexes = [models.Index(fields=['status', 'doc_status'])]

    def __str__(self):
        return f'{self.code}（{self.get_status_display()}）'


class QuotationLine(models.Model):
    """报价单明细：SKU × 数量 × 单价 × 折扣 × 税率。"""

    quotation = models.ForeignKey(
        Quotation, on_delete=models.CASCADE,
        related_name='lines', verbose_name='报价单',
    )
    line_no = models.PositiveSmallIntegerField(default=0, verbose_name='行号')
    sku = models.ForeignKey(
        'products.Sku', on_delete=models.PROTECT,
        related_name='quotation_lines', verbose_name='SKU',
    )
    quantity = models.DecimalField(max_digits=18, decimal_places=4, verbose_name='数量')
    uom = models.ForeignKey(
        'common_doc.UOM', null=True, blank=True, on_delete=models.PROTECT,
        related_name='quotation_lines', verbose_name='录入单位',
    )
    qty_entered = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='录入数量',
    )
    qty_converted = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='折算后数量',
    )
    unit_price = models.DecimalField(max_digits=18, decimal_places=6, verbose_name='单价')
    discount_percent = models.DecimalField(
        max_digits=9, decimal_places=4, default=0, verbose_name='折扣率(%)',
    )
    tax_rate = models.DecimalField(
        max_digits=6, decimal_places=4, default=0, verbose_name='税率',
    )
    description = models.CharField(max_length=300, blank=True, default='', verbose_name='摘要')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '报价单明细'
        verbose_name_plural = '报价单明细'
        ordering = ['line_no', 'id']
        unique_together = [['quotation', 'sku']]

    def __str__(self):
        return f'{self.quotation.code} - {self.sku} x {self.quantity}'

    @property
    def gross_amount(self):
        return (self.quantity * self.unit_price).quantize(MONEY, rounding=ROUND_HALF_UP)

    @property
    def amount(self):
        net = self.gross_amount * (Decimal('1') - self.discount_percent / Decimal('100'))
        return net.quantize(MONEY, rounding=ROUND_HALF_UP)


class SalesOrder(ShadowDocStatusMixin, models.Model):
    """销售订单（B2B，对标 C_Order）：确认 → 出库 → 开票 → 关闭。"""

    class Status(models.TextChoices):
        DRAFT = 'draft', '草稿'
        CONFIRMED = 'confirmed', '已确认'
        PARTIAL_DELIVERED = 'partial_delivered', '部分出库'
        DELIVERED = 'delivered', '已出库'
        INVOICED = 'invoiced', '已开票'
        CLOSED = 'closed', '已关闭'
        CANCELLED = 'cancelled', '已取消'

    class SourceType(models.TextChoices):
        MANUAL = 'manual', '手工创建'
        QUOTATION = 'quotation', '报价单转入'
        TRADE_CONTRACT = 'trade_contract', '大宗合同（预留）'

    DOC_STATUS_MAP = {
        Status.DRAFT: DocStatus.DRAFTED,
        Status.CONFIRMED: DocStatus.IN_PROGRESS,
        Status.PARTIAL_DELIVERED: DocStatus.IN_PROGRESS,
        Status.DELIVERED: DocStatus.IN_PROGRESS,
        Status.INVOICED: DocStatus.IN_PROGRESS,
        Status.CLOSED: DocStatus.COMPLETED,
        Status.CANCELLED: DocStatus.VOIDED,
    }

    objects = scoped_manager('created_by', 'department', 'org')

    code = models.CharField(max_length=50, unique=True, verbose_name='销售订单号')
    partner = models.ForeignKey(
        'partners.BusinessPartner', on_delete=models.PROTECT,
        related_name='sales_orders', verbose_name='客户',
    )
    warehouse = models.ForeignKey(
        'warehouse.Warehouse', on_delete=models.PROTECT,
        related_name='sales_orders', verbose_name='发货仓库',
    )
    status = models.CharField(
        max_length=24, choices=Status.choices, default=Status.DRAFT, verbose_name='状态',
    )
    source_type = models.CharField(
        max_length=20, choices=SourceType.choices, default=SourceType.MANUAL,
        verbose_name='来源类型', help_text='trade_contract 为大宗交易预留（R3）',
    )
    order_date = models.DateField(verbose_name='订单日期')
    delivery_date = models.DateField(null=True, blank=True, verbose_name='要求交付日期')
    currency = models.ForeignKey(
        'common_doc.Currency', on_delete=models.PROTECT,
        related_name='sales_orders', verbose_name='币种',
    )
    conversion_rate = models.DecimalField(
        max_digits=18, decimal_places=8, default=1, verbose_name='折算汇率',
    )
    price_list = models.ForeignKey(
        'pricing.PriceList', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='sales_orders', verbose_name='价目表',
    )
    payment_term = models.ForeignKey(
        'finance.PaymentTerm', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='sales_orders', verbose_name='账期',
    )
    salesperson = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='sales_orders', verbose_name='销售员',
    )
    total_amount = models.DecimalField(
        max_digits=18, decimal_places=2, default=0, verbose_name='订单金额',
    )
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='sales_orders_created', verbose_name='创建人',
    )
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='sales_orders', verbose_name='所属组织',
    )
    department = models.ForeignKey(
        'roles.Department', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='sales_orders', verbose_name='所属部门',
    )
    confirmed_at = models.DateTimeField(null=True, blank=True, verbose_name='确认时间')
    delivered_at = models.DateTimeField(null=True, blank=True, verbose_name='出库完成时间')
    invoiced_at = models.DateTimeField(null=True, blank=True, verbose_name='开票完成时间')
    closed_at = models.DateTimeField(null=True, blank=True, verbose_name='关闭时间')
    cancelled_at = models.DateTimeField(null=True, blank=True, verbose_name='取消时间')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '销售订单'
        verbose_name_plural = '销售订单'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['status', 'doc_status']),
            models.Index(fields=['partner', 'status']),
        ]

    def __str__(self):
        return f'{self.code}（{self.get_status_display()}）'

    @property
    def all_delivered(self):
        return all(item.delivered_quantity >= item.quantity for item in self.items.all())

    @property
    def all_invoiced(self):
        return all(
            item.invoiced_quantity >= item.delivered_quantity for item in self.items.all()
        )


class SalesOrderItem(models.Model):
    """销售订单明细：承诺数量、已出库数量、已开票数量。"""

    order = models.ForeignKey(
        SalesOrder, on_delete=models.CASCADE,
        related_name='items', verbose_name='销售订单',
    )
    line_no = models.PositiveSmallIntegerField(default=0, verbose_name='行号')
    sku = models.ForeignKey(
        'products.Sku', on_delete=models.PROTECT,
        related_name='sales_order_items', verbose_name='SKU',
    )
    quantity = models.DecimalField(max_digits=18, decimal_places=4, verbose_name='订单数量')
    uom = models.ForeignKey(
        'common_doc.UOM', null=True, blank=True, on_delete=models.PROTECT,
        related_name='sales_order_items', verbose_name='录入单位',
    )
    qty_entered = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='录入数量',
    )
    qty_converted = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='折算后数量',
    )
    unit_price = models.DecimalField(max_digits=18, decimal_places=6, verbose_name='单价')
    discount_percent = models.DecimalField(
        max_digits=9, decimal_places=4, default=0, verbose_name='折扣率(%)',
    )
    tax_rate = models.DecimalField(
        max_digits=6, decimal_places=4, default=0, verbose_name='税率',
    )
    delivered_quantity = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='已出库数量',
    )
    invoiced_quantity = models.DecimalField(
        max_digits=18, decimal_places=4, default=0, verbose_name='已开票数量',
    )
    description = models.CharField(max_length=300, blank=True, default='', verbose_name='摘要')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '销售订单明细'
        verbose_name_plural = '销售订单明细'
        ordering = ['line_no', 'id']
        unique_together = [['order', 'sku']]

    def __str__(self):
        return f'{self.order.code} - {self.sku} x {self.quantity}'

    @property
    def gross_amount(self):
        return (self.quantity * self.unit_price).quantize(MONEY, rounding=ROUND_HALF_UP)

    @property
    def amount(self):
        net = self.gross_amount * (Decimal('1') - self.discount_percent / Decimal('100'))
        return net.quantize(MONEY, rounding=ROUND_HALF_UP)

    @property
    def effective_unit_price(self):
        """折后单价（6 位小数）：开票时落到发票行。"""
        price = self.unit_price * (Decimal('1') - self.discount_percent / Decimal('100'))
        return price.quantize(PRICE, rounding=ROUND_HALF_UP)

    @property
    def undelivered_quantity(self):
        return max(self.quantity - self.delivered_quantity, Decimal('0'))

    @property
    def uninvoiced_quantity(self):
        return max(self.delivered_quantity - self.invoiced_quantity, Decimal('0'))


class SalesOrderLog(models.Model):
    """销售订单操作日志：状态流转、出库与开票留痕。"""

    order = models.ForeignKey(
        SalesOrder, on_delete=models.CASCADE,
        related_name='logs', verbose_name='销售订单',
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='sales_order_logs', verbose_name='操作人',
    )
    action = models.CharField(max_length=50, verbose_name='操作')
    description = models.CharField(max_length=300, blank=True, default='', verbose_name='描述')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='时间')

    class Meta:
        verbose_name = '销售订单日志'
        verbose_name_plural = '销售订单日志'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.order.code} - {self.action}'


# ---------------------------------------------------------------------------
# M3 遗留第 4 项补强：分期开票计划（对标 C_InvoiceSchedule）
# 与 accounting.InvoicePaySchedule（按账期的「付款」到期计划）不同，这里计划的是
# 「什么时候、按什么口径再开一张发票」：按订单行数量比例，或按里程碑显式数量。
# ---------------------------------------------------------------------------

class InvoiceSchedule(models.Model):
    """销售订单分期开票计划：到期由服务生成发票，超额转待交付。"""

    class Basis(models.TextChoices):
        PERCENT = 'percent', '按比例（各行同比例）'
        MILESTONE = 'milestone', '按里程碑数量'

    class Status(models.TextChoices):
        PLANNED = 'planned', '待开票'
        INVOICED = 'invoiced', '已开票'
        BLOCKED = 'blocked', '待交付'
        SKIPPED = 'skipped', '已取消'

    objects = scoped_manager('created_by', 'department', 'org')

    order = models.ForeignKey(
        SalesOrder, on_delete=models.CASCADE,
        related_name='invoice_schedules', verbose_name='销售订单',
    )
    seq = models.PositiveSmallIntegerField(default=1, verbose_name='期次')
    planned_date = models.DateField(verbose_name='计划开票日期')
    title = models.CharField(max_length=100, blank=True, default='', verbose_name='里程碑名称')
    basis = models.CharField(
        max_length=16, choices=Basis.choices, default=Basis.PERCENT, verbose_name='计划口径',
    )
    percent = models.DecimalField(
        max_digits=9, decimal_places=4, null=True, blank=True,
        verbose_name='开票比例(%)', help_text='basis=percent 时必填，全部待开计划合计不超过 100',
    )
    line_plan = models.JSONField(
        default=list, blank=True, verbose_name='里程碑数量',
        help_text='basis=milestone 时使用，[{"item_id": 1, "quantity": "10"}]',
    )
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.PLANNED, verbose_name='状态',
    )
    invoiced_invoice = models.ForeignKey(
        'accounting.Invoice', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='scheduled_from', verbose_name='已开发票',
    )
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='invoice_schedules_created', verbose_name='创建人',
    )
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='invoice_schedules', verbose_name='所属组织',
    )
    department = models.ForeignKey(
        'roles.Department', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='invoice_schedules', verbose_name='所属部门',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '分期开票计划'
        verbose_name_plural = '分期开票计划'
        ordering = ['order_id', 'seq']
        unique_together = [['order', 'seq']]
        indexes = [models.Index(fields=['status', 'planned_date'])]

    def __str__(self):
        return f'{self.order.code} 第{self.seq}期 {self.planned_date}（{self.get_status_display()}）'

    @property
    def is_open(self):
        """未终结（还能被生成或取消）的计划行。"""
        return self.status in (self.Status.PLANNED, self.Status.BLOCKED)


# ---------------------------------------------------------------------------
# M3-5 POS 收银（对标 C_POS / C_POSKey）：开班 → 收银 → 班结
# ---------------------------------------------------------------------------

class PosTerminal(models.Model):
    """POS 收银终端（对标 C_POS）：绑定仓库/零售价目表/默认客户与币种。"""

    code = models.CharField(max_length=50, unique=True, blank=True, verbose_name='终端编码')
    name = models.CharField(max_length=100, verbose_name='终端名称')
    warehouse = models.ForeignKey(
        'warehouse.Warehouse', on_delete=models.PROTECT,
        related_name='pos_terminals', verbose_name='销售仓库',
    )
    price_list = models.ForeignKey(
        'pricing.PriceList', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='pos_terminals', verbose_name='零售价目表',
    )
    customer = models.ForeignKey(
        'partners.BusinessPartner', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='pos_terminals', verbose_name='默认客户',
        help_text='留空时使用「POS 散客」自动创建',
    )
    currency = models.ForeignKey(
        'common_doc.Currency', null=True, blank=True, on_delete=models.PROTECT,
        related_name='pos_terminals', verbose_name='结算币种',
    )
    key_layout = models.ForeignKey(
        'sales.PosKeyLayout', null=True, blank=True, on_delete=models.PROTECT,
        related_name='terminals', verbose_name='键位布局',
        help_text='收银界面按钮网格；留空则用标记为默认的那套布局',
    )
    is_active = models.BooleanField(default=True, verbose_name='启用')
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='pos_terminals_created', verbose_name='创建人',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'POS 终端'
        verbose_name_plural = 'POS 终端'
        ordering = ['code', 'id']

    def __str__(self):
        return f'{self.code} {self.name}'

    def save(self, *args, **kwargs):
        if not self.code:
            from core.services import next_number
            self.code = next_number('pos_terminal')
        super().save(*args, **kwargs)


class PosShift(models.Model):
    """收银班次（对标 POS 班结）：开班现金 → 收银 → 班结现金抽屉平衡。"""

    class Status(models.TextChoices):
        OPEN = 'open', '营业中'
        CLOSED = 'closed', '已班结'

    objects = scoped_manager('opened_by', 'department', 'org')

    code = models.CharField(max_length=50, unique=True, blank=True, verbose_name='班次号')
    terminal = models.ForeignKey(
        PosTerminal, on_delete=models.PROTECT,
        related_name='shifts', verbose_name='收银终端',
    )
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.OPEN, verbose_name='状态',
    )
    opened_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='pos_shifts_opened', verbose_name='收银员',
    )
    opened_at = models.DateTimeField(null=True, blank=True, verbose_name='开班时间')
    opening_cash = models.DecimalField(
        max_digits=14, decimal_places=2, default=0, verbose_name='备用金',
    )
    closed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='pos_shifts_closed', verbose_name='班结人',
    )
    closed_at = models.DateTimeField(null=True, blank=True, verbose_name='班结时间')
    expected_cash = models.DecimalField(
        max_digits=14, decimal_places=2, default=0, verbose_name='应有现金',
    )
    counted_cash = models.DecimalField(
        max_digits=14, decimal_places=2, default=0, verbose_name='实点现金',
    )
    cash_difference = models.DecimalField(
        max_digits=14, decimal_places=2, default=0, verbose_name='现金差异',
    )
    sales_count = models.PositiveIntegerField(default=0, verbose_name='销售笔数')
    sales_total = models.DecimalField(
        max_digits=14, decimal_places=2, default=0, verbose_name='销售总额',
    )
    cash_total = models.DecimalField(
        max_digits=14, decimal_places=2, default=0, verbose_name='现金收款',
    )
    non_cash_total = models.DecimalField(
        max_digits=14, decimal_places=2, default=0, verbose_name='非现金收款',
    )
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='pos_shifts', verbose_name='所属组织',
    )
    department = models.ForeignKey(
        'roles.Department', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='pos_shifts', verbose_name='所属部门',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'POS 班次'
        verbose_name_plural = 'POS 班次'
        ordering = ['-opened_at', '-id']
        constraints = [
            models.UniqueConstraint(
                fields=['terminal'], condition=models.Q(status='open'),
                name='uniq_open_pos_shift_terminal',
            ),
        ]
        indexes = [models.Index(fields=['terminal', 'status'])]

    def __str__(self):
        return f'{self.code}（{self.get_status_display()}）'

    def save(self, *args, **kwargs):
        if not self.code:
            from core.services import next_number
            self.code = next_number('pos_shift')
        super().save(*args, **kwargs)


class PosOrder(models.Model):
    """POS 销售单（即小票）：完成即出库、开票、收款，现金进入班次抽屉。"""

    class Status(models.TextChoices):
        COMPLETED = 'completed', '已完成'
        VOIDED = 'voided', '已作废'

    objects = scoped_manager('cashier', 'department', 'org')

    code = models.CharField(max_length=50, unique=True, blank=True, verbose_name='小票号')
    shift = models.ForeignKey(
        PosShift, on_delete=models.PROTECT,
        related_name='pos_orders', verbose_name='收银班次',
    )
    terminal = models.ForeignKey(
        PosTerminal, on_delete=models.PROTECT,
        related_name='pos_orders', verbose_name='收银终端',
    )
    customer = models.ForeignKey(
        'partners.BusinessPartner', on_delete=models.PROTECT,
        related_name='pos_orders', verbose_name='客户',
    )
    doc_date = models.DateField(verbose_name='销售日期')
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.COMPLETED, verbose_name='状态',
    )
    currency = models.ForeignKey(
        'common_doc.Currency', on_delete=models.PROTECT,
        related_name='pos_orders', verbose_name='币种',
    )
    conversion_rate = models.DecimalField(
        max_digits=18, decimal_places=8, default=1, verbose_name='折算汇率',
    )
    subtotal = models.DecimalField(
        max_digits=18, decimal_places=2, default=0, verbose_name='折后金额',
    )
    discount_amount = models.DecimalField(
        max_digits=18, decimal_places=2, default=0, verbose_name='折扣金额',
    )
    tax_amount = models.DecimalField(
        max_digits=18, decimal_places=2, default=0, verbose_name='税额',
    )
    total_amount = models.DecimalField(
        max_digits=18, decimal_places=2, default=0, verbose_name='价税合计',
    )
    paid_amount = models.DecimalField(
        max_digits=18, decimal_places=2, default=0, verbose_name='实收金额',
    )
    change_amount = models.DecimalField(
        max_digits=18, decimal_places=2, default=0, verbose_name='找零',
    )
    invoice = models.OneToOneField(
        'accounting.Invoice', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='pos_order', verbose_name='销售发票',
    )
    inout = models.OneToOneField(
        'warehouse.InOut', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='pos_order', verbose_name='销售出库',
    )
    cashier = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='pos_orders', verbose_name='收银员',
    )
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='pos_orders', verbose_name='所属组织',
    )
    department = models.ForeignKey(
        'roles.Department', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='pos_orders', verbose_name='所属部门',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'POS 销售单'
        verbose_name_plural = 'POS 销售单'
        ordering = ['-created_at']
        indexes = [models.Index(fields=['shift', 'status'])]

    def __str__(self):
        return f'{self.code}（{self.get_status_display()}）'

    def save(self, *args, **kwargs):
        if not self.code:
            from core.services import next_number
            self.code = next_number('pos_order')
        super().save(*args, **kwargs)


class PosOrderLine(models.Model):
    """POS 小票明细：数量为基本单位（整数出库），单价为折前价。"""

    order = models.ForeignKey(
        PosOrder, on_delete=models.CASCADE,
        related_name='lines', verbose_name='POS 销售单',
    )
    line_no = models.PositiveSmallIntegerField(default=0, verbose_name='行号')
    sku = models.ForeignKey(
        'products.Sku', on_delete=models.PROTECT,
        related_name='pos_order_lines', verbose_name='SKU',
    )
    quantity = models.DecimalField(max_digits=18, decimal_places=4, verbose_name='数量')
    unit_price = models.DecimalField(max_digits=18, decimal_places=6, verbose_name='单价')
    discount_percent = models.DecimalField(
        max_digits=9, decimal_places=4, default=0, verbose_name='折扣率(%)',
    )
    tax_rate = models.DecimalField(
        max_digits=6, decimal_places=4, default=0, verbose_name='税率',
    )
    description = models.CharField(max_length=300, blank=True, default='', verbose_name='摘要')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'POS 小票明细'
        verbose_name_plural = 'POS 小票明细'
        ordering = ['line_no', 'id']
        unique_together = [['order', 'sku']]

    def __str__(self):
        return f'{self.order.code} - {self.sku} x {self.quantity}'

    @property
    def gross_amount(self):
        return (self.quantity * self.unit_price).quantize(MONEY, rounding=ROUND_HALF_UP)

    @property
    def amount(self):
        # 与发票行同口径：折后单价 × 数量后取整
        return (self.quantity * self.effective_unit_price).quantize(
            MONEY, rounding=ROUND_HALF_UP,
        )

    @property
    def tax_amount(self):
        return (self.amount * self.tax_rate).quantize(MONEY, rounding=ROUND_HALF_UP)

    @property
    def effective_unit_price(self):
        price = self.unit_price * (Decimal('1') - self.discount_percent / Decimal('100'))
        return price.quantize(PRICE, rounding=ROUND_HALF_UP)


class PosPayment(models.Model):
    """POS 支付方式明细（现金/卡/微信/支付宝/其他），现金计入班次抽屉。

    `gateway` 非空表示走支付插件的在线收款：结账先生成 `pending` 收款行，
    查单成功才落 `finance.Payment` 并核销应收（`paid`），失败/撤销留痕。
    """

    class Method(models.TextChoices):
        CASH = 'cash', '现金'
        CARD = 'card', '银行卡'
        WECHAT = 'wechat', '微信'
        ALIPAY = 'alipay', '支付宝'
        OTHER = 'other', '其他'

    class Status(models.TextChoices):
        PAID = 'paid', '已收款'
        PENDING = 'pending', '待确认'
        FAILED = 'failed', '支付失败'
        CANCELLED = 'cancelled', '已撤销'

    order = models.ForeignKey(
        PosOrder, on_delete=models.CASCADE,
        related_name='payments', verbose_name='POS 销售单',
    )
    method = models.CharField(max_length=10, choices=Method.choices, verbose_name='支付方式')
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.PAID, verbose_name='收款状态',
    )
    gateway = models.CharField(
        max_length=20, blank=True, default='', verbose_name='支付通道',
        help_text='留空为线下收款；wechat_pay/yspay 走支付插件在线收款',
    )
    out_trade_no = models.CharField(
        max_length=64, blank=True, default='', verbose_name='商户交易号',
    )
    transaction_id = models.CharField(
        max_length=100, blank=True, default='', verbose_name='通道交易号',
    )
    pay_params = models.JSONField(
        null=True, blank=True, verbose_name='唤起支付参数',
        help_text='插件下单返回（prepay_id/支付链接等），供收银端唤起',
    )
    settled_at = models.DateTimeField(null=True, blank=True, verbose_name='确认时间')
    amount = models.DecimalField(max_digits=14, decimal_places=2, verbose_name='收款金额')
    tendered = models.DecimalField(
        max_digits=14, decimal_places=2, default=0, verbose_name='实收/付款额',
    )
    change = models.DecimalField(
        max_digits=14, decimal_places=2, default=0, verbose_name='找零',
    )
    reference = models.CharField(
        max_length=100, blank=True, default='', verbose_name='外部流水号',
    )
    finance_payment = models.OneToOneField(
        'finance.Payment', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='pos_payment', verbose_name='财务收款单',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'POS 支付明细'
        verbose_name_plural = 'POS 支付明细'
        ordering = ['id']

    def __str__(self):
        return f'{self.order.code} {self.get_method_display()} {self.amount}'

    @property
    def is_online(self):
        """在线支付（走支付插件），需要查单确认后才落财务收款。"""
        return bool(self.gateway)


# ---------------------------------------------------------------------------
# M4 补强：POS 键位布局（对标 C_POSKeyLayout / C_POSKey）
# ---------------------------------------------------------------------------

def _unique_layout_code(name):
    """布局编码：取名称里的字母数字，重复时递增后缀（不做拼音转换，避免歧义）。"""
    base = ''.join(ch for ch in (name or '').strip().upper() if ch.isalnum())[:12] or 'PKL'
    code = base
    index = 1
    while PosKeyLayout.objects.filter(code=code).exists():
        code = f'{base}{index}'
        index += 1
    return code


class PosKeyLayout(models.Model):
    """POS 键位布局（对标 C_POSKeyLayout）：一套收银界面按钮网格。

    终端可绑定一套布局（`PosTerminal.key_layout`）；未绑定时取 `is_default`
    标记的全局默认布局（部分唯一约束保证同时只有一套默认）。
    """
    code = models.CharField(max_length=50, unique=True, blank=True, verbose_name='布局编码')
    name = models.CharField(max_length=100, verbose_name='布局名称')
    columns = models.PositiveSmallIntegerField(default=5, verbose_name='网格列数')
    is_default = models.BooleanField(default=False, verbose_name='全局默认')
    is_active = models.BooleanField(default=True, verbose_name='启用')
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='pos_key_layouts_created', verbose_name='创建人',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'POS 键位布局'
        verbose_name_plural = 'POS 键位布局'
        ordering = ['code', 'id']
        constraints = [
            models.UniqueConstraint(
                fields=['is_default'], condition=models.Q(is_default=True),
                name='uniq_default_pos_key_layout',
            ),
        ]

    def __str__(self):
        return f'{self.code} {self.name}'

    def save(self, *args, **kwargs):
        if not self.code:
            self.code = _unique_layout_code(self.name)
        super().save(*args, **kwargs)


class PosKey(models.Model):
    """POS 按键（对标 C_POSKey）：布局上的一个按钮，绑定商品/支付方式/折扣/跳转。

    `action` 决定必填项：product→sku、payment→payment_method、discount→value(折后%)、
    quantity→value(步长)、navigate→target_layout、finish/cancel 无附加参数。
    """

    class Action(models.TextChoices):
        PRODUCT = 'product', '商品'
        PAYMENT = 'payment', '支付方式'
        DISCOUNT = 'discount', '折扣'
        QUANTITY = 'quantity', '数量'
        NAVIGATE = 'navigate', '切换布局'
        FINISH = 'finish', '结账'
        CANCEL = 'cancel', '清屏'

    layout = models.ForeignKey(
        PosKeyLayout, on_delete=models.CASCADE,
        related_name='keys', verbose_name='键位布局',
    )
    seq = models.PositiveSmallIntegerField(default=0, verbose_name='位置')
    name = models.CharField(max_length=100, verbose_name='按钮文字')
    action = models.CharField(
        max_length=20, choices=Action.choices, default=Action.PRODUCT, verbose_name='动作',
    )
    sku = models.ForeignKey(
        'products.Sku', null=True, blank=True, on_delete=models.PROTECT,
        related_name='pos_keys', verbose_name='商品 SKU',
    )
    payment_method = models.CharField(
        max_length=10, blank=True, default='', choices=PosPayment.Method.choices,
        verbose_name='支付方式',
    )
    quantity = models.DecimalField(
        max_digits=18, decimal_places=4, default=1, verbose_name='按下数量',
        help_text='商品键：一次加入购物车的数量',
    )
    value = models.CharField(
        max_length=100, blank=True, default='', verbose_name='按钮值',
        help_text='折扣键填折后百分比（90=九折）；数量键填加减步长',
    )
    target_layout = models.ForeignKey(
        PosKeyLayout, null=True, blank=True, on_delete=models.PROTECT,
        related_name='incoming_keys', verbose_name='跳转布局',
    )
    span = models.PositiveSmallIntegerField(
        default=1, verbose_name='占列数', help_text='对标 C_BUTTON_WIDTH，宽按钮填 2/3',
    )
    shortcut = models.CharField(
        max_length=20, blank=True, default='', verbose_name='快捷键',
    )
    is_active = models.BooleanField(default=True, verbose_name='启用')
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'POS 按键'
        verbose_name_plural = 'POS 按键'
        ordering = ['layout', 'seq', 'id']
        unique_together = [['layout', 'seq']]
        indexes = [models.Index(fields=['layout', 'action'])]

    def __str__(self):
        return f'{self.layout.code}-{self.seq} {self.name}（{self.get_action_display()}）'


# ---------------------------------------------------------------------------
# M3-6 销售员佣金（对标 C_Commission/C_CommissionRun，与平台抽佣 settlement 独立）
# ---------------------------------------------------------------------------

class CommissionRule(models.Model):
    """佣金规则：按销售员/品类匹配，按回款额或开票额的比例计提。

    匹配优先级：销售员+品类 > 销售员 > 品类 > 全局默认；同级按 priority 降序。
    """

    class Basis(models.TextChoices):
        COLLECTION = 'collection', '回款额'
        INVOICE = 'invoice', '开票额'

    name = models.CharField(max_length=100, verbose_name='规则名称')
    salesperson = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.CASCADE,
        related_name='commission_rules', verbose_name='销售员',
        help_text='留空表示适用于全部销售员',
    )
    category = models.ForeignKey(
        'content.Category', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='sales_commission_rules', verbose_name='商品品类',
        help_text='留空表示适用于全部品类',
    )
    basis = models.CharField(
        max_length=20, choices=Basis.choices, default=Basis.COLLECTION, verbose_name='计提基数',
    )
    rate = models.DecimalField(
        max_digits=7, decimal_places=4, default=0, verbose_name='佣金比例(%)',
    )
    priority = models.PositiveSmallIntegerField(default=0, verbose_name='优先级')
    effective_from = models.DateField(null=True, blank=True, verbose_name='生效日期')
    effective_to = models.DateField(null=True, blank=True, verbose_name='失效日期')
    is_active = models.BooleanField(default=True, verbose_name='启用')
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='commission_rules_created', verbose_name='创建人',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '佣金规则'
        verbose_name_plural = '佣金规则'
        ordering = ['-priority', 'id']
        indexes = [models.Index(fields=['basis', 'is_active'])]

    def __str__(self):
        return f'{self.name}（{self.rate}%）'


class CommissionRun(models.Model):
    """佣金单：一个销售员 + 一个周期 + 一种基数，计算后生成应付。"""

    class Status(models.TextChoices):
        DRAFT = 'draft', '草稿'
        CALCULATED = 'calculated', '已计算'
        POSTED = 'posted', '已生成应付'
        CANCELLED = 'cancelled', '已取消'

    objects = scoped_manager('created_by', 'department', 'org')

    code = models.CharField(max_length=50, unique=True, verbose_name='佣金单号')
    salesperson = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name='commission_runs', verbose_name='销售员',
    )
    basis = models.CharField(
        max_length=20, choices=CommissionRule.Basis.choices,
        default=CommissionRule.Basis.COLLECTION, verbose_name='计提基数',
    )
    period_start = models.DateField(verbose_name='周期开始')
    period_end = models.DateField(verbose_name='周期结束')
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.DRAFT, verbose_name='状态',
    )
    total_base = models.DecimalField(
        max_digits=14, decimal_places=2, default=0, verbose_name='计提基数合计',
    )
    total_amount = models.DecimalField(
        max_digits=14, decimal_places=2, default=0, verbose_name='佣金合计',
    )
    line_count = models.PositiveIntegerField(default=0, verbose_name='明细行数')
    payable = models.ForeignKey(
        'finance.Payable', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='commission_runs', verbose_name='应付单',
    )
    calculated_at = models.DateTimeField(null=True, blank=True, verbose_name='计算时间')
    posted_at = models.DateTimeField(null=True, blank=True, verbose_name='生成应付时间')
    cancelled_at = models.DateTimeField(null=True, blank=True, verbose_name='取消时间')
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='commission_runs_created', verbose_name='创建人',
    )
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='commission_runs', verbose_name='所属组织',
    )
    department = models.ForeignKey(
        'roles.Department', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='commission_runs', verbose_name='所属部门',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '佣金单'
        verbose_name_plural = '佣金单'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['salesperson', 'basis', 'status']),
            models.Index(fields=['period_start', 'period_end']),
        ]

    def __str__(self):
        return f'{self.code}（{self.salesperson} {self.total_amount}）'


class CommissionLine(models.Model):
    """佣金明细：回款分摊到发票行，或按开票行计提，保留来源与规则快照。"""

    run = models.ForeignKey(
        CommissionRun, on_delete=models.CASCADE,
        related_name='lines', verbose_name='佣金单',
    )
    source_key = models.CharField(
        max_length=80, verbose_name='来源键', help_text='防重复计提：alloc/invoice + 行 ID',
    )
    invoice = models.ForeignKey(
        'accounting.Invoice', null=True, blank=True, on_delete=models.PROTECT,
        related_name='commission_lines', verbose_name='销售发票',
    )
    invoice_line = models.ForeignKey(
        'accounting.InvoiceLine', null=True, blank=True, on_delete=models.PROTECT,
        related_name='commission_lines', verbose_name='发票行',
    )
    payment_allocation = models.ForeignKey(
        'finance.PaymentAllocate', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='commission_lines', verbose_name='回款核销行',
    )
    category = models.ForeignKey(
        'content.Category', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='sales_commission_lines', verbose_name='商品品类',
    )
    rule = models.ForeignKey(
        CommissionRule, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='commission_lines', verbose_name='适用规则',
    )
    base_amount = models.DecimalField(
        max_digits=14, decimal_places=2, default=0, verbose_name='计提基数',
    )
    rate = models.DecimalField(
        max_digits=7, decimal_places=4, default=0, verbose_name='佣金比例(%)',
    )
    amount = models.DecimalField(
        max_digits=14, decimal_places=2, default=0, verbose_name='佣金金额',
    )
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '佣金明细'
        verbose_name_plural = '佣金明细'
        ordering = ['id']
        constraints = [
            models.UniqueConstraint(fields=['run', 'source_key'], name='uniq_commission_line_source'),
        ]

    def __str__(self):
        return f'{self.run.code} 基数 {self.base_amount} × {self.rate}% = {self.amount}'


# ---------------------------------------------------------------------------
# M3-7 订阅（对标 C_Subscription/C_SubscriptionType，与 tenants 租户订阅独立）
# ---------------------------------------------------------------------------

def _unique_sla_code(name):
    base = ''.join(
        ch for ch in (name or '').strip().upper()
        if ch.isascii() and ch.isalnum()
    )[:12] or 'SLA'
    code = base
    index = 1
    while ServiceLevelPlan.objects.filter(code=code).exists():
        code = f'{base}{index}'
        index += 1
    return code


class ServiceLevelPlan(models.Model):
    """服务级别协议（SLA）：响应/解决时限、可用率承诺与违约赔付比例。

    挂到订阅类型作为默认承诺，订阅可单独覆盖；交付记录按此判定达标与否，
    违约产生的赔付额（`credit_percent` × 周期金额）在下次计费时抵扣。
    """

    class Coverage(models.TextChoices):
        BUSINESS = 'business', '工作时间'
        FULL = 'full_24x7', '7×24'

    code = models.CharField(max_length=50, unique=True, blank=True, verbose_name='SLA 编码')
    name = models.CharField(max_length=100, unique=True, verbose_name='SLA 名称')
    coverage = models.CharField(
        max_length=20, choices=Coverage.choices, default=Coverage.BUSINESS,
        verbose_name='服务时段',
    )
    response_hours = models.DecimalField(
        max_digits=6, decimal_places=2, default=0, verbose_name='响应时限(小时)',
        help_text='0 表示不承诺响应时限',
    )
    resolve_hours = models.DecimalField(
        max_digits=8, decimal_places=2, default=0, verbose_name='解决时限(小时)',
        help_text='0 表示不承诺解决时限',
    )
    uptime_percent = models.DecimalField(
        max_digits=5, decimal_places=2, default=0, verbose_name='可用率承诺(%)',
        help_text='0~100；0 表示不承诺可用率',
    )
    credit_percent = models.DecimalField(
        max_digits=5, decimal_places=2, default=0, verbose_name='违约赔付比例(%)',
        help_text='按周期金额的比例赔付，0 表示只留痕不赔付',
    )
    is_active = models.BooleanField(default=True, verbose_name='启用')
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='service_level_plans_created', verbose_name='创建人',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '服务级别协议'
        verbose_name_plural = '服务级别协议'
        ordering = ['code', 'id']

    def __str__(self):
        return f'{self.code} {self.name}'

    def save(self, *args, **kwargs):
        if not self.code:
            self.code = _unique_sla_code(self.name)
        super().save(*args, **kwargs)

    def allowed_downtime_hours(self, days):
        """承诺可用率下，`days` 天允许的中断小时数（未承诺可用率返回 None）。"""
        if self.uptime_percent <= 0:
            return None
        budget = Decimal(days) * Decimal(24) * (Decimal('100') - self.uptime_percent) / Decimal('100')
        return budget.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


class SubscriptionType(models.Model):
    """订阅类型（服务级别）：绑定计费商品、周期与不含税单价。"""

    class PeriodUnit(models.TextChoices):
        DAY = 'day', '天'
        WEEK = 'week', '周'
        MONTH = 'month', '月'
        YEAR = 'year', '年'

    class BillingBasis(models.TextChoices):
        PERIOD = 'period', '按周期计费'
        DELIVERY = 'delivery', '按交付计费'

    name = models.CharField(max_length=100, unique=True, verbose_name='订阅类型')
    product = models.ForeignKey(
        'products.Product', on_delete=models.PROTECT,
        related_name='subscription_types', verbose_name='计费商品',
    )
    billing_basis = models.CharField(
        max_length=10, choices=BillingBasis.choices, default=BillingBasis.PERIOD,
        verbose_name='计费依据',
        help_text='按周期：到期即开票；按交付：先登记交付记录，再按交付量开票',
    )
    sla = models.ForeignKey(
        'sales.ServiceLevelPlan', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='subscription_types', verbose_name='默认服务级别',
    )
    period_unit = models.CharField(
        max_length=10, choices=PeriodUnit.choices, default=PeriodUnit.MONTH,
        verbose_name='周期单位',
    )
    period_count = models.PositiveSmallIntegerField(default=1, verbose_name='周期数')
    price = models.DecimalField(
        max_digits=14, decimal_places=2, default=0, verbose_name='每周期单价(不含税)',
    )
    tax_rate = models.DecimalField(
        max_digits=6, decimal_places=4, default=0, verbose_name='税率',
    )
    auto_renew = models.BooleanField(default=True, verbose_name='默认自动续费')
    is_active = models.BooleanField(default=True, verbose_name='启用')
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='subscription_types_created', verbose_name='创建人',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '订阅类型'
        verbose_name_plural = '订阅类型'
        ordering = ['name', 'id']

    def __str__(self):
        return f'{self.name}（{self.get_period_unit_display()} × {self.period_count}）'


class Subscription(models.Model):
    """客户订阅：起租 → 周期计费开票 → 暂停/恢复/取消/到期。"""

    class Status(models.TextChoices):
        ACTIVE = 'active', '生效中'
        PAUSED = 'paused', '已暂停'
        CANCELLED = 'cancelled', '已取消'
        EXPIRED = 'expired', '已到期'

    objects = scoped_manager('created_by', 'department', 'org')

    code = models.CharField(max_length=50, unique=True, blank=True, verbose_name='订阅编号')
    partner = models.ForeignKey(
        'partners.BusinessPartner', on_delete=models.PROTECT,
        related_name='subscriptions', verbose_name='客户',
    )
    subscription_type = models.ForeignKey(
        SubscriptionType, on_delete=models.PROTECT,
        related_name='subscriptions', verbose_name='订阅类型',
    )
    sla = models.ForeignKey(
        'sales.ServiceLevelPlan', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='subscriptions', verbose_name='服务级别（覆盖）',
        help_text='留空时沿用订阅类型的默认服务级别',
    )
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.ACTIVE, verbose_name='状态',
    )
    start_date = models.DateField(verbose_name='起租日期')
    next_billing_date = models.DateField(verbose_name='下次计费日期')
    end_date = models.DateField(null=True, blank=True, verbose_name='结束日期')
    quantity = models.DecimalField(
        max_digits=18, decimal_places=4, default=1, verbose_name='订阅数量',
    )
    price = models.DecimalField(
        max_digits=14, decimal_places=2, default=0, verbose_name='每周期单价(不含税)',
    )
    tax_rate = models.DecimalField(
        max_digits=6, decimal_places=4, default=0, verbose_name='税率',
    )
    currency = models.ForeignKey(
        'common_doc.Currency', on_delete=models.PROTECT,
        related_name='subscriptions', verbose_name='币种',
    )
    auto_renew = models.BooleanField(default=True, verbose_name='自动续费')
    last_billed_at = models.DateTimeField(null=True, blank=True, verbose_name='最近计费时间')
    reminded_at = models.DateTimeField(null=True, blank=True, verbose_name='最近提醒时间')
    cancelled_at = models.DateTimeField(null=True, blank=True, verbose_name='取消时间')
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='subscriptions_created', verbose_name='创建人',
    )
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='subscriptions', verbose_name='所属组织',
    )
    department = models.ForeignKey(
        'roles.Department', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='subscriptions', verbose_name='所属部门',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '订阅'
        verbose_name_plural = '订阅'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['status', 'next_billing_date']),
            models.Index(fields=['partner', 'status']),
        ]

    def __str__(self):
        return f'{self.code}（{self.partner.name} {self.get_status_display()}）'

    def save(self, *args, **kwargs):
        if not self.code:
            from core.services import next_number
            self.code = next_number('subscription')
        super().save(*args, **kwargs)

    @property
    def period_amount(self):
        """每周期不含税金额 = 单价 × 订阅数量。"""
        return (self.price * self.quantity).quantize(MONEY, rounding=ROUND_HALF_UP)

    @property
    def effective_sla(self):
        """生效的服务级别：订阅覆盖 → 订阅类型默认 → 无（None）。"""
        return self.sla or self.subscription_type.sla

    @property
    def billing_basis(self):
        return self.subscription_type.billing_basis

    def due_on(self, day):
        """该日期是否应自动计费：生效中、自动续费、已到计费日且未越过结束日期。"""
        if self.status != self.Status.ACTIVE or not self.auto_renew:
            return False
        if self.next_billing_date > day:
            return False
        if self.end_date and self.next_billing_date > self.end_date:
            return False
        return True


class SubscriptionBilling(models.Model):
    """订阅计费台账：一个周期一条，开票后关联销售发票并推进下次计费日。"""

    class Status(models.TextChoices):
        PENDING = 'pending', '待开票'
        INVOICED = 'invoiced', '已开票'
        CANCELLED = 'cancelled', '已取消'

    subscription = models.ForeignKey(
        Subscription, on_delete=models.CASCADE,
        related_name='billings', verbose_name='订阅',
    )
    seq = models.PositiveIntegerField(default=1, verbose_name='期次')
    period_start = models.DateField(verbose_name='周期开始')
    period_end = models.DateField(verbose_name='周期结束')
    due_date = models.DateField(null=True, blank=True, verbose_name='应收日期')
    amount = models.DecimalField(
        max_digits=14, decimal_places=2, default=0, verbose_name='不含税金额',
    )
    tax_amount = models.DecimalField(
        max_digits=14, decimal_places=2, default=0, verbose_name='税额',
    )
    total_amount = models.DecimalField(
        max_digits=14, decimal_places=2, default=0, verbose_name='价税合计',
    )
    gross_amount = models.DecimalField(
        max_digits=14, decimal_places=2, default=0, verbose_name='抵扣前金额',
        help_text='不含税交付金额；`amount` = max(gross_amount - credit_amount, 0)',
    )
    credit_amount = models.DecimalField(
        max_digits=14, decimal_places=2, default=0, verbose_name='SLA 赔付抵扣',
    )
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.PENDING, verbose_name='状态',
    )
    invoice = models.ForeignKey(
        'accounting.Invoice', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='subscription_billings', verbose_name='销售发票',
    )
    invoiced_at = models.DateTimeField(null=True, blank=True, verbose_name='开票时间')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '订阅计费'
        verbose_name_plural = '订阅计费'
        ordering = ['-period_start', '-id']
        constraints = [
            models.UniqueConstraint(
                fields=['subscription', 'period_start'], name='uniq_subscription_billing_period',
            ),
        ]
        indexes = [models.Index(fields=['status', 'due_date'])]

    def __str__(self):
        return f'{self.subscription.code} 第 {self.seq} 期 {self.period_start}~{self.period_end}'


class SubscriptionDelivery(models.Model):
    """订阅交付记录（对标 C_SubscriptionDelivery）：一段服务期做了什么、是否达标。

    状态：待交付 → 已交付 →（开票后）已开票，可取消；`response_at`/`resolved_at`
    用于 SLA 响应/解决时限判定，`downtime_hours` 用于可用率判定；
    `review_sla` 把判定结果落到 `sla_state`/`breach_reason`/`credit_amount`，
    赔付额在下一次计费时统一抵扣（见 `bill_subscription`）。
    """

    class Status(models.TextChoices):
        PENDING = 'pending', '待交付'
        DELIVERED = 'delivered', '已交付'
        INVOICED = 'invoiced', '已开票'
        CANCELLED = 'cancelled', '已取消'

    class SlaState(models.TextChoices):
        NONE = 'none', '未约定'
        OK = 'ok', '达标'
        BREACHED = 'breached', '违约'
        PENDING = 'pending', '待巡检'

    objects = scoped_manager('created_by', 'department', 'org')

    subscription = models.ForeignKey(
        Subscription, on_delete=models.CASCADE,
        related_name='deliveries', verbose_name='订阅',
    )
    seq = models.PositiveIntegerField(default=1, verbose_name='交付序号')
    period_start = models.DateField(verbose_name='服务期开始')
    period_end = models.DateField(verbose_name='服务期结束')
    description = models.CharField(max_length=300, blank=True, default='', verbose_name='交付内容')
    quantity = models.DecimalField(
        max_digits=18, decimal_places=4, default=1, verbose_name='交付数量',
    )
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.PENDING, verbose_name='状态',
    )
    delivered_at = models.DateTimeField(null=True, blank=True, verbose_name='交付时间')
    response_at = models.DateTimeField(null=True, blank=True, verbose_name='首次响应时间')
    resolved_at = models.DateTimeField(null=True, blank=True, verbose_name='解决时间')
    downtime_hours = models.DecimalField(
        max_digits=8, decimal_places=2, default=0, verbose_name='中断时长(小时)',
    )
    sla = models.ForeignKey(
        ServiceLevelPlan, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='deliveries', verbose_name='判定用服务级别',
    )
    sla_state = models.CharField(
        max_length=10, choices=SlaState.choices, default=SlaState.PENDING, verbose_name='SLA 状态',
    )
    breach_reason = models.CharField(
        max_length=300, blank=True, default='', verbose_name='违约原因',
    )
    credit_amount = models.DecimalField(
        max_digits=14, decimal_places=2, default=0, verbose_name='赔付金额',
    )
    credit_applied_at = models.DateTimeField(null=True, blank=True, verbose_name='赔付抵扣时间')
    billing = models.ForeignKey(
        SubscriptionBilling, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='deliveries', verbose_name='关联计费',
    )
    invoice = models.ForeignKey(
        'accounting.Invoice', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='subscription_deliveries', verbose_name='销售发票',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='subscription_deliveries_created', verbose_name='创建人',
    )
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='subscription_deliveries', verbose_name='所属组织',
    )
    department = models.ForeignKey(
        'roles.Department', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='subscription_deliveries', verbose_name='所属部门',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '订阅交付记录'
        verbose_name_plural = '订阅交付记录'
        ordering = ['-period_start', '-id']
        constraints = [
            models.UniqueConstraint(
                fields=['subscription', 'seq'], name='uniq_subscription_delivery_seq',
            ),
        ]
        indexes = [
            models.Index(fields=['subscription', 'status']),
            models.Index(fields=['sla_state', 'status']),
        ]

    def __str__(self):
        return f'{self.subscription.code} 交付 #{self.seq} {self.period_start}~{self.period_end}'

    @property
    def is_open(self):
        """还能继续维护（登记/响应/解决/巡检）的交付记录。"""
        return self.status in (self.Status.PENDING, self.Status.DELIVERED)

    @property
    def credit_outstanding(self):
        """已判定违约但赔付尚未抵扣的金额。"""
        return Decimal('0') if self.credit_applied_at else self.credit_amount


# ---------------------------------------------------------------------------
# M3-8 营销战役与渠道（对标 C_Campaign / C_Channel）
# ---------------------------------------------------------------------------

class Channel(models.Model):
    """销售渠道（线上/线下/抖音/微信/小红书等），战役可按渠道归集。"""

    class Type(models.TextChoices):
        ONLINE = 'online', '线上商城'
        OFFLINE = 'offline', '线下门店'
        DOUYIN = 'douyin', '抖音'
        WECHAT = 'wechat', '微信'
        XIAOHONGSHU = 'xiaohongshu', '小红书'
        OTHER = 'other', '其他'

    code = models.CharField(max_length=50, unique=True, blank=True, verbose_name='渠道编码')
    name = models.CharField(max_length=100, unique=True, verbose_name='渠道名称')
    channel_type = models.CharField(
        max_length=20, choices=Type.choices, default=Type.ONLINE, verbose_name='渠道类型',
    )
    is_active = models.BooleanField(default=True, verbose_name='启用')
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='channels_created', verbose_name='创建人',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '销售渠道'
        verbose_name_plural = '销售渠道'
        ordering = ['name', 'id']

    def __str__(self):
        return f'{self.code} {self.name}'

    def save(self, *args, **kwargs):
        if not self.code:
            from core.services import next_number
            self.code = next_number('channel')
        super().save(*args, **kwargs)


class Campaign(models.Model):
    """营销战役：渠道 + 起止日期 + 预算/实际费用，按组织/部门做数据范围。"""

    class Status(models.TextChoices):
        PLANNED = 'planned', '计划中'
        ACTIVE = 'active', '进行中'
        FINISHED = 'finished', '已结束'
        CANCELLED = 'cancelled', '已取消'

    objects = scoped_manager('created_by', 'department', 'org')

    code = models.CharField(max_length=50, unique=True, blank=True, verbose_name='战役编号')
    name = models.CharField(max_length=100, verbose_name='战役名称')
    channel = models.ForeignKey(
        Channel, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='campaigns', verbose_name='渠道',
    )
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.PLANNED, verbose_name='状态',
    )
    start_date = models.DateField(null=True, blank=True, verbose_name='开始日期')
    end_date = models.DateField(null=True, blank=True, verbose_name='结束日期')
    budget = models.DecimalField(
        max_digits=14, decimal_places=2, default=0, verbose_name='预算',
    )
    actual_cost = models.DecimalField(
        max_digits=14, decimal_places=2, default=0, verbose_name='实际费用',
    )
    description = models.CharField(max_length=300, blank=True, default='', verbose_name='说明')
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='campaigns_created', verbose_name='创建人',
    )
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='campaigns', verbose_name='所属组织',
    )
    department = models.ForeignKey(
        'roles.Department', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='campaigns', verbose_name='所属部门',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '营销战役'
        verbose_name_plural = '营销战役'
        ordering = ['-created_at']
        indexes = [models.Index(fields=['status', 'start_date'])]

    def __str__(self):
        return f'{self.code} {self.name}'

    def save(self, *args, **kwargs):
        if not self.code:
            from core.services import next_number
            self.code = next_number('campaign')
        super().save(*args, **kwargs)
