from django.conf import settings
from django.db import models

from common_doc.doc_status import DocStatus
from common_doc.models import ShadowDocStatusMixin
from roles.data_scope import scoped_manager


class PurchaseOrder(ShadowDocStatusMixin, models.Model):
    """采购单（D9：供应商往来 → 采购单 → 应付）。

    状态机：draft → confirmed →（部分/全部收货）partial_received → received；
    draft/confirmed 且未收货可 cancelled。收货经 warehouse.services.record_movement
    以 purchase_in 流水入账（单一写入口），本表不直接改库存。
    单号统一经 D20 取号（biz_type=purchase_order，服务层生成）。
    """

    class Status(models.TextChoices):
        DRAFT = 'draft', '草稿'
        CONFIRMED = 'confirmed', '已确认'
        PARTIAL_RECEIVED = 'partial_received', '部分收货'
        RECEIVED = 'received', '已收货'
        CANCELLED = 'cancelled', '已取消'

    # doc_status 影子映射（D26）：旧 status 仍是唯一事实源，供商城/采购前端继续使用
    DOC_STATUS_MAP = {
        Status.DRAFT: DocStatus.DRAFTED,
        Status.CONFIRMED: DocStatus.IN_PROGRESS,
        Status.PARTIAL_RECEIVED: DocStatus.IN_PROGRESS,
        Status.RECEIVED: DocStatus.COMPLETED,
        Status.CANCELLED: DocStatus.VOIDED,
    }

    objects = scoped_manager('created_by', 'department', 'org')

    code = models.CharField(max_length=50, unique=True, verbose_name='采购单号')

    partner = models.ForeignKey(
        'partners.BusinessPartner', on_delete=models.PROTECT,
        related_name='purchase_orders', verbose_name='供应商',
    )
    warehouse = models.ForeignKey(
        'warehouse.Warehouse', on_delete=models.PROTECT,
        related_name='purchase_orders', verbose_name='收货仓库',
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT, verbose_name='状态')
    order_date = models.DateField(verbose_name='采购日期')
    expected_date = models.DateField(null=True, blank=True, verbose_name='预计到货日期')
    total_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0, verbose_name='采购金额')
    note = models.CharField(max_length=300, blank=True, default='', verbose_name='备注')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='purchase_orders_created', verbose_name='创建人',
    )
    # 数据权限归属快照（M0）：组织+部门双维，创建时取操作人组织/部门
    org = models.ForeignKey(
        'roles.Org', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='purchase_orders', verbose_name='所属组织',
    )
    department = models.ForeignKey(
        'roles.Department', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='purchase_orders', verbose_name='所属部门',
    )
    confirmed_at = models.DateTimeField(null=True, blank=True, verbose_name='确认时间')
    received_at = models.DateTimeField(null=True, blank=True, verbose_name='收货完成时间')
    cancelled_at = models.DateTimeField(null=True, blank=True, verbose_name='取消时间')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '采购单'
        verbose_name_plural = '采购单'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.code}（{self.get_status_display()}）'

    @property
    def all_received(self):
        return all(item.received_quantity >= item.quantity for item in self.items.all())


class PurchaseOrderItem(models.Model):
    """采购单明细：SKU × 数量 × 单价；received_quantity 为累计收货数。"""

    order = models.ForeignKey(
        PurchaseOrder, on_delete=models.CASCADE,
        related_name='items', verbose_name='采购单',
    )
    sku = models.ForeignKey(
        'products.Sku', on_delete=models.PROTECT,
        related_name='purchase_order_items', verbose_name='SKU',
    )
    quantity = models.PositiveIntegerField(verbose_name='采购数量', help_text='基本单位数量（库存/过账口径）')
    uom = models.ForeignKey(
        'common_doc.UOM', null=True, blank=True, on_delete=models.PROTECT,
        related_name='purchase_order_items', verbose_name='录入单位',
    )
    qty_entered = models.DecimalField(
        max_digits=12, decimal_places=4, default=0, verbose_name='录入数量',
        help_text='按录入单位填写的数量；quantity 为其折算后的基本单位数量',
    )
    qty_converted = models.DecimalField(
        max_digits=12, decimal_places=4, default=0, verbose_name='折算后数量',
        help_text='折算到物料基本单位后的数量（应等于 quantity）',
    )
    unit_price = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='采购单价')
    received_quantity = models.PositiveIntegerField(default=0, verbose_name='累计收货数量')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '采购单明细'
        verbose_name_plural = '采购单明细'
        ordering = ['id']
        unique_together = [['order', 'sku']]

    def __str__(self):
        return f'{self.order.code} - {self.sku} x {self.quantity}'

    @property
    def amount(self):
        return self.unit_price * self.quantity

    @property
    def unreceived_quantity(self):
        return self.quantity - self.received_quantity


class PurchaseOrderLog(models.Model):
    """采购单操作日志：状态流转与收货留痕。"""

    order = models.ForeignKey(
        PurchaseOrder, on_delete=models.CASCADE,
        related_name='logs', verbose_name='采购单',
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='purchase_order_logs', verbose_name='操作人',
    )
    action = models.CharField(max_length=50, verbose_name='操作')
    description = models.CharField(max_length=300, blank=True, default='', verbose_name='描述')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='时间')

    class Meta:
        verbose_name = '采购单日志'
        verbose_name_plural = '采购单日志'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.order.code} - {self.action}'
