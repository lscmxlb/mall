from django.conf import settings
from django.db import models

from common_doc.models import DocumentModel
from roles.data_scope import scoped_manager


class Warehouse(models.Model):
    """仓库管理"""
    TYPE_CHOICES = [
        ('self', '自营仓库'),
        ('third_party', '第三方仓库'),
        ('store', '门店仓库'),
    ]

    # 数据权限（M0）：仓库按组织归属，库存聚合视图随仓库组织裁剪
    objects = scoped_manager(user_field=None, org_field='org')

    org = models.ForeignKey(
        'roles.Org', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='warehouses', verbose_name='所属组织',
    )

    name = models.CharField(max_length=100, verbose_name='仓库名称')
    code = models.CharField(max_length=50, unique=True, verbose_name='仓库编码')
    type = models.CharField(max_length=20, choices=TYPE_CHOICES, default='self', verbose_name='仓库类型')
    contact = models.CharField(max_length=100, verbose_name='联系人')
    phone = models.CharField(max_length=20, verbose_name='联系电话')
    province = models.CharField(max_length=50, verbose_name='省份')
    city = models.CharField(max_length=50, verbose_name='城市')
    district = models.CharField(max_length=50, verbose_name='区县')
    address = models.CharField(max_length=300, verbose_name='详细地址')
    latitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True, verbose_name='纬度')
    longitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True, verbose_name='经度')
    is_active = models.BooleanField(default=True, verbose_name='是否启用')
    is_default = models.BooleanField(default=False, verbose_name='是否默认仓库')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '仓库'
        verbose_name_plural = '仓库'
        ordering = ['-is_default', 'id']

    def __str__(self):
        return f'{self.name} ({self.code})'

    def save(self, *args, **kwargs):
        if self.is_default:
            Warehouse.objects.filter(is_default=True).exclude(id=self.id).update(is_default=False)
        super().save(*args, **kwargs)
        # M2-1：每个仓库至少有一个默认库位，单据与流水缺省归入该库位
        if self.pk and not self.locators.exists():
            self.locators.create(
                code='DEFAULT', name='默认库位', is_default=True,
            )

    def default_locator(self):
        return self.locators.filter(is_active=True).order_by('-is_default', 'id').first()


class Locator(models.Model):
    """库位（M2-1）：仓库内 区×架×位，库存维度最小单位。"""
    warehouse = models.ForeignKey(
        Warehouse, on_delete=models.CASCADE, related_name='locators',
        verbose_name='仓库',
    )
    code = models.CharField(max_length=50, verbose_name='库位编码')
    name = models.CharField(max_length=100, blank=True, verbose_name='库位名称')
    area = models.CharField(max_length=50, blank=True, verbose_name='库区')
    aisle = models.CharField(max_length=50, blank=True, verbose_name='货架')
    rack = models.CharField(max_length=50, blank=True, verbose_name='层')
    bin = models.CharField(max_length=50, blank=True, verbose_name='位')
    capacity = models.PositiveIntegerField(default=0, verbose_name='容量', help_text='0 表示不限')
    is_default = models.BooleanField(default=False, verbose_name='是否默认库位')
    is_active = models.BooleanField(default=True, verbose_name='是否启用')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '库位'
        verbose_name_plural = '库位'
        ordering = ['-is_default', 'id']
        unique_together = [['warehouse', 'code']]

    def __str__(self):
        return f'{self.warehouse.code}/{self.code}'

    def save(self, *args, **kwargs):
        if self.is_default:
            Locator.objects.filter(warehouse=self.warehouse, is_default=True).exclude(
                id=self.id,
            ).update(is_default=False)
        super().save(*args, **kwargs)


class Lot(models.Model):
    """批次（M2-1）：按 SKU 管理，出入库与成本层共用。"""
    STATUS_CHOICES = [
        ('active', '正常'),
        ('blocked', '冻结'),
    ]

    sku = models.ForeignKey(
        'products.Sku', on_delete=models.CASCADE, related_name='lots', verbose_name='SKU',
    )
    code = models.CharField(max_length=64, verbose_name='批次号')
    produced_at = models.DateField(null=True, blank=True, verbose_name='生产日期')
    expiry_date = models.DateField(null=True, blank=True, verbose_name='有效期至')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active', verbose_name='状态')
    note = models.CharField(max_length=255, blank=True, verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '批次'
        verbose_name_plural = '批次'
        ordering = ['-created_at', '-id']
        unique_together = [['sku', 'code']]

    def __str__(self):
        return f'{self.sku.code}/{self.code}'


class LotControl(models.Model):
    """批次取号规则（M2-1）：对启用批次管理的商品自动生成批次号。"""
    product = models.OneToOneField(
        'products.Product', on_delete=models.CASCADE, related_name='lot_control',
        verbose_name='商品',
    )
    prefix = models.CharField(max_length=20, default='LOT', verbose_name='前缀')
    next_seq = models.PositiveIntegerField(default=1, verbose_name='下一个序号')
    is_active = models.BooleanField(default=True, verbose_name='是否启用')

    class Meta:
        verbose_name = '批次规则'
        verbose_name_plural = '批次规则'

    def next_code(self):
        from django.db import transaction
        with transaction.atomic():
            ctrl = LotControl.objects.select_for_update().get(pk=self.pk)
            code = f'{ctrl.prefix}{ctrl.next_seq:06d}'
            ctrl.next_seq += 1
            ctrl.save(update_fields=['next_seq'])
        return code

    def __str__(self):
        return f'{self.product.title} 批次规则'


class SerialControl(models.Model):
    """序列号取号规则（M2-1）。"""
    product = models.OneToOneField(
        'products.Product', on_delete=models.CASCADE, related_name='serial_control',
        verbose_name='商品',
    )
    prefix = models.CharField(max_length=20, default='SN', verbose_name='前缀')
    next_seq = models.PositiveIntegerField(default=1, verbose_name='下一个序号')
    is_active = models.BooleanField(default=True, verbose_name='是否启用')

    class Meta:
        verbose_name = '序列号规则'
        verbose_name_plural = '序列号规则'

    def next_code(self):
        from django.db import transaction
        with transaction.atomic():
            ctrl = SerialControl.objects.select_for_update().get(pk=self.pk)
            code = f'{ctrl.prefix}{ctrl.next_seq:08d}'
            ctrl.next_seq += 1
            ctrl.save(update_fields=['next_seq'])
        return code

    def __str__(self):
        return f'{self.product.title} 序列号规则'


class AttributeSet(models.Model):
    """属性集定义（M2-1）：批次/序列/保质期/自定义属性的字段集合。"""
    code = models.CharField(max_length=50, unique=True, verbose_name='编码')
    name = models.CharField(max_length=100, verbose_name='名称')
    attributes = models.JSONField(
        default=list, blank=True, verbose_name='属性定义',
        help_text='["批号","生产日期","有效期"] 形式，仅作录入约束与展示',
    )
    is_active = models.BooleanField(default=True, verbose_name='是否启用')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '属性集'
        verbose_name_plural = '属性集'
        ordering = ['id']

    def __str__(self):
        return f'{self.name} ({self.code})'


class AttributeSetInstance(models.Model):
    """属性集实例（M2-1）：一条库存维度记录对应的具体属性值。"""
    sku = models.ForeignKey(
        'products.Sku', null=True, blank=True, on_delete=models.CASCADE,
        related_name='attribute_instances', verbose_name='SKU',
    )
    attribute_set = models.ForeignKey(
        AttributeSet, null=True, blank=True, on_delete=models.PROTECT,
        related_name='instances', verbose_name='属性集',
    )
    code = models.CharField(max_length=64, blank=True, verbose_name='实例编码')
    attributes = models.JSONField(default=dict, blank=True, verbose_name='属性值')
    description = models.CharField(max_length=255, blank=True, verbose_name='描述')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '属性集实例'
        verbose_name_plural = '属性集实例'
        ordering = ['-created_at', '-id']
        unique_together = [['sku', 'code']]

    def __str__(self):
        return f'{self.code or self.pk} {self.description}'.strip()


class WarehouseGoods(models.Model):
    """仓库商品库存（缓存层）：数量/锁定仅允许经 warehouse.services 流水写入口变更，禁直改。"""
    # 数据权限（M0）：库存聚合随仓库组织裁剪
    objects = scoped_manager(user_field=None, org_field='warehouse__org')

    warehouse = models.ForeignKey(
        Warehouse, on_delete=models.CASCADE, related_name='goods',
        verbose_name='仓库'
    )
    locator = models.ForeignKey(
        Locator, on_delete=models.PROTECT, related_name='goods', verbose_name='库位',
    )
    lot = models.ForeignKey(
        Lot, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='goods', verbose_name='批次',
    )
    attribute_instance = models.ForeignKey(
        AttributeSetInstance, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='goods', verbose_name='属性集实例',
    )
    product = models.ForeignKey(
        'products.Product', on_delete=models.CASCADE, related_name='warehouse_stocks',
        verbose_name='商品'
    )
    sku = models.ForeignKey(
        'products.Sku', on_delete=models.CASCADE, null=True, blank=True,
        related_name='warehouse_stocks', verbose_name='SKU'
    )
    quantity = models.IntegerField(default=0, verbose_name='库存数量')
    locked_quantity = models.IntegerField(default=0, verbose_name='锁定数量')
    min_quantity = models.PositiveIntegerField(default=0, verbose_name='最低库存预警')
    location = models.CharField(max_length=100, blank=True, verbose_name='库位编号')
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '仓库商品'
        verbose_name_plural = '仓库商品'
        unique_together = [['warehouse', 'locator', 'sku', 'lot', 'attribute_instance']]
        indexes = [
            models.Index(fields=['warehouse', 'product']),
            models.Index(fields=['sku', 'locator']),
        ]

    def __str__(self):
        return f'{self.warehouse.name} - {self.product.title} x {self.quantity}'


class StockMovement(models.Model):
    """库存流水账（单一事实源）：数量/锁定变动全部落流水，WarehouseGoods 为其汇总缓存。"""
    BIZ_TYPE_CHOICES = [
        ('opening', '期初建账'),        ('purchase_in', '采购入库'),
        ('sale_lock', '销售锁定'),
        ('sale_unlock', '取消释放'),
        ('sale_out', '销售出库'),
        ('refund_in', '退货入库'),
        ('adjust', '手动调整'),
        ('transfer_in', '调拨入'),
        ('transfer_out', '调拨出'),
        ('produce_issue', '生产领料'),
        ('produce_in', '生产入库'),
        ('project_issue', '项目领料'),
        ('supplier_return_out', '供应商退货出库'),
        ('other_in', '其他入库'),
        ('other_out', '其他出库'),
        ('inventory_gain', '盘盈'),
        ('inventory_loss', '盘亏'),
        ('reverse', '单据冲销'),
    ]

    # 数据权限（M0）：流水挂操作人/部门/组织，列表与聚合按双维裁剪
    objects = scoped_manager('operator', 'department', 'org')

    org = models.ForeignKey(
        'roles.Org', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='stock_movements', verbose_name='所属组织',
    )
    department = models.ForeignKey(
        'roles.Department', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='stock_movements', verbose_name='所属部门',
    )
    sku = models.ForeignKey(
        'products.Sku', on_delete=models.CASCADE,
        related_name='stock_movements', verbose_name='SKU'
    )
    warehouse = models.ForeignKey(
        Warehouse, on_delete=models.CASCADE,
        related_name='stock_movements', verbose_name='仓库'
    )
    locator = models.ForeignKey(
        Locator, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='stock_movements', verbose_name='库位',
        help_text='历史流水为空（M2 前未记录库位维度）',
    )
    lot = models.ForeignKey(
        Lot, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='stock_movements', verbose_name='批次',
    )
    attribute_instance = models.ForeignKey(
        AttributeSetInstance, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='stock_movements', verbose_name='属性集实例',
    )
    serial_no = models.CharField(max_length=64, blank=True, verbose_name='序列号')
    biz_type = models.CharField(max_length=20, choices=BIZ_TYPE_CHOICES, verbose_name='业务类型')
    quantity = models.IntegerField(default=0, verbose_name='数量变动（+入/−出）')
    locked_quantity = models.IntegerField(default=0, verbose_name='锁定变动（+锁/−放）')
    before_quantity = models.IntegerField(default=0, verbose_name='变动前数量')
    after_quantity = models.IntegerField(default=0, verbose_name='变动后数量')
    before_locked = models.IntegerField(default=0, verbose_name='变动前锁定')
    after_locked = models.IntegerField(default=0, verbose_name='变动后锁定')
    biz_ref = models.CharField(max_length=100, blank=True, verbose_name='来源单据号')
    unit_cost = models.DecimalField(
        max_digits=14, decimal_places=4, null=True, blank=True, verbose_name='单位成本'
    )
    operator = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        verbose_name='操作人'
    )
    remark = models.CharField(max_length=255, blank=True, verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='发生时间')

    class Meta:
        verbose_name = '库存流水'
        verbose_name_plural = '库存流水'
        ordering = ['-created_at', '-id']
        indexes = [
            models.Index(fields=['sku', '-created_at']),
            models.Index(fields=['biz_type', '-created_at']),
        ]

    def __str__(self):
        return f'{self.sku} {self.get_biz_type_display()} 数量{self.quantity:+d} 锁定{self.locked_quantity:+d}'


# ---------------------------------------------------------------------------
# M2-2 库存单据：出入库 / 盘点 / 调拨（DocumentModel，doc_status 由 common_doc 驱动）
# ---------------------------------------------------------------------------

class InOut(DocumentModel):
    """出入库单（对标 M_InOut）：采购入库/销售出库/客户退货/供应商退货/其他出入库。"""

    class Type(models.TextChoices):
        PURCHASE_RECEIPT = 'purchase_receipt', '采购入库'
        SALES_ISSUE = 'sales_issue', '销售出库'
        CUSTOMER_RETURN = 'customer_return', '客户退货'
        SUPPLIER_RETURN = 'supplier_return', '供应商退货'
        OTHER_RECEIPT = 'other_receipt', '其他入库'
        OTHER_ISSUE = 'other_issue', '其他出库'

    RECEIPT_TYPES = frozenset({
        Type.PURCHASE_RECEIPT, Type.CUSTOMER_RETURN, Type.OTHER_RECEIPT,
    })

    doc_type = 'inout'

    objects = scoped_manager('created_by', 'org')

    doc_no = models.CharField(max_length=32, unique=True, verbose_name='单据号')
    io_type = models.CharField(max_length=20, choices=Type.choices, verbose_name='单据类型')
    doc_date = models.DateField(verbose_name='业务日期')
    warehouse = models.ForeignKey(
        Warehouse, on_delete=models.PROTECT, related_name='inouts', verbose_name='仓库',
    )
    partner = models.ForeignKey(
        'partners.BusinessPartner', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='inouts', verbose_name='往来单位',
    )
    source_doc = models.CharField(max_length=100, blank=True, default='', verbose_name='来源单号')
    description = models.CharField(max_length=300, blank=True, default='', verbose_name='摘要')
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='inouts', verbose_name='所属组织',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='inouts_created', verbose_name='制单人',
    )
    completed_at = models.DateTimeField(null=True, blank=True, verbose_name='完成时间')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '出入库单'
        verbose_name_plural = '出入库单'
        ordering = ['-doc_date', '-id']
        indexes = [models.Index(fields=['io_type', 'doc_status'])]

    def __str__(self):
        return f'{self.doc_no}（{self.get_io_type_display()}）'

    @property
    def is_receipt(self):
        return self.io_type in self.RECEIPT_TYPES

    @property
    def total_quantity(self):
        return sum((line.quantity for line in self.lines.all()), start=0)

    def before_complete(self, operator=None, **ctx):
        from . import services_docs

        services_docs.validate_inout(self)

    def after_complete(self, operator=None, **ctx):
        from . import services_docs

        services_docs.apply_inout(self, operator=operator)

    def after_void(self, operator=None, **ctx):
        from . import services_docs

        services_docs.reverse_inout_stock(self, operator=operator, reason='作废')

    def after_reverse(self, operator=None, **ctx):
        from . import services_docs

        services_docs.reverse_inout_stock(self, operator=operator, reason='冲销')


class InOutLine(models.Model):
    """出入库单行：SKU × 数量，可指定库位/批次/属性集/序列号。"""

    inout = models.ForeignKey(
        InOut, on_delete=models.CASCADE, related_name='lines', verbose_name='出入库单',
    )
    line_no = models.PositiveSmallIntegerField(default=0, verbose_name='行号')
    sku = models.ForeignKey(
        'products.Sku', on_delete=models.PROTECT, related_name='inout_lines', verbose_name='SKU',
    )
    locator = models.ForeignKey(
        Locator, null=True, blank=True, on_delete=models.PROTECT,
        related_name='inout_lines', verbose_name='库位',
    )
    lot = models.ForeignKey(
        Lot, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='inout_lines', verbose_name='批次',
    )
    attribute_instance = models.ForeignKey(
        AttributeSetInstance, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='inout_lines', verbose_name='属性集实例',
    )
    serial_no = models.CharField(max_length=1000, blank=True, default='', verbose_name='序列号')
    quantity = models.PositiveIntegerField(verbose_name='数量')
    confirmed_quantity = models.PositiveIntegerField(default=0, verbose_name='已确认数量')
    unit_cost = models.DecimalField(
        max_digits=14, decimal_places=4, null=True, blank=True, verbose_name='单位成本',
    )
    description = models.CharField(max_length=300, blank=True, default='', verbose_name='摘要')

    class Meta:
        verbose_name = '出入库单行'
        verbose_name_plural = '出入库单行'
        ordering = ['line_no', 'id']

    def __str__(self):
        return f'{self.sku.code} x{self.quantity}'

    @property
    def remaining_quantity(self):
        return max(self.quantity - self.confirmed_quantity, 0)


class InOutConfirm(DocumentModel):
    """出入库确认单（对标 M_InOutConfirm）：支持分批确认入库/出库。"""

    doc_type = 'inout_confirm'

    objects = scoped_manager('created_by', 'org')

    doc_no = models.CharField(max_length=32, unique=True, verbose_name='确认单号')
    inout = models.ForeignKey(
        InOut, on_delete=models.CASCADE, related_name='confirms', verbose_name='出入库单',
    )
    doc_date = models.DateField(verbose_name='确认日期')
    description = models.CharField(max_length=300, blank=True, default='', verbose_name='摘要')
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='inout_confirms', verbose_name='所属组织',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='inout_confirms_created', verbose_name='制单人',
    )
    completed_at = models.DateTimeField(null=True, blank=True, verbose_name='确认时间')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '出入库确认单'
        verbose_name_plural = '出入库确认单'
        ordering = ['-doc_date', '-id']

    def __str__(self):
        return f'{self.doc_no} / {self.inout.doc_no}'

    def before_complete(self, operator=None, **ctx):
        from . import services_docs

        services_docs.validate_inout_confirm(self)

    def after_complete(self, operator=None, **ctx):
        from . import services_docs

        services_docs.apply_inout_confirm(self, operator=operator)

    def after_void(self, operator=None, **ctx):
        from . import services_docs

        services_docs.reverse_inout_confirm(self, operator=operator, reason='作废')

    def after_reverse(self, operator=None, **ctx):
        from . import services_docs

        services_docs.reverse_inout_confirm(self, operator=operator, reason='冲销')


class InOutConfirmLine(models.Model):
    inout_confirm = models.ForeignKey(
        InOutConfirm, on_delete=models.CASCADE, related_name='lines', verbose_name='确认单',
    )
    inout_line = models.ForeignKey(
        InOutLine, on_delete=models.PROTECT, related_name='confirm_lines', verbose_name='出入库行',
    )
    quantity = models.PositiveIntegerField(verbose_name='确认数量')
    locator = models.ForeignKey(
        Locator, null=True, blank=True, on_delete=models.PROTECT,
        related_name='inout_confirm_lines', verbose_name='库位',
    )
    lot = models.ForeignKey(
        Lot, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='inout_confirm_lines', verbose_name='批次',
    )
    serial_no = models.CharField(max_length=1000, blank=True, default='', verbose_name='序列号')

    class Meta:
        verbose_name = '出入库确认行'
        verbose_name_plural = '出入库确认行'
        ordering = ['id']


class Inventory(DocumentModel):
    """盘点单（对标 M_Inventory）：计划冻结账面数 → 实盘 → 差异过账。"""

    doc_type = 'inventory'

    objects = scoped_manager('created_by', 'org')

    doc_no = models.CharField(max_length=32, unique=True, verbose_name='盘点单号')
    doc_date = models.DateField(verbose_name='盘点日期')
    warehouse = models.ForeignKey(
        Warehouse, on_delete=models.PROTECT, related_name='inventories', verbose_name='仓库',
    )
    description = models.CharField(max_length=300, blank=True, default='', verbose_name='摘要')
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='inventories', verbose_name='所属组织',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='inventories_created', verbose_name='制单人',
    )
    frozen_at = models.DateTimeField(null=True, blank=True, verbose_name='冻结时间')
    completed_at = models.DateTimeField(null=True, blank=True, verbose_name='完成时间')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '盘点单'
        verbose_name_plural = '盘点单'
        ordering = ['-doc_date', '-id']

    def __str__(self):
        return f'{self.doc_no}（{self.get_doc_status_display()}）'

    def before_complete(self, operator=None, **ctx):
        from . import services_docs

        services_docs.validate_inventory(self)

    def after_complete(self, operator=None, **ctx):
        from . import services_docs

        services_docs.apply_inventory(self, operator=operator)

    def after_void(self, operator=None, **ctx):
        from . import services_docs

        services_docs.reverse_inventory_stock(self, operator=operator, reason='作废')

    def after_reverse(self, operator=None, **ctx):
        from . import services_docs

        services_docs.reverse_inventory_stock(self, operator=operator, reason='冲销')


class InventoryLine(models.Model):
    inventory = models.ForeignKey(
        Inventory, on_delete=models.CASCADE, related_name='lines', verbose_name='盘点单',
    )
    line_no = models.PositiveSmallIntegerField(default=0, verbose_name='行号')
    sku = models.ForeignKey(
        'products.Sku', on_delete=models.PROTECT, related_name='inventory_lines', verbose_name='SKU',
    )
    locator = models.ForeignKey(
        Locator, null=True, blank=True, on_delete=models.PROTECT,
        related_name='inventory_lines', verbose_name='库位',
    )
    lot = models.ForeignKey(
        Lot, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='inventory_lines', verbose_name='批次',
    )
    attribute_instance = models.ForeignKey(
        AttributeSetInstance, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='inventory_lines', verbose_name='属性集实例',
    )
    book_quantity = models.IntegerField(default=0, verbose_name='账面数量')
    counted_quantity = models.IntegerField(default=0, verbose_name='实盘数量')
    applied_quantity = models.IntegerField(
        default=0, verbose_name='已过账差异', help_text='完成时写入的盘盈/盘亏数量，冲销依据',
    )
    unit_cost = models.DecimalField(
        max_digits=14, decimal_places=4, null=True, blank=True, verbose_name='单位成本',
    )

    class Meta:
        verbose_name = '盘点行'
        verbose_name_plural = '盘点行'
        ordering = ['line_no', 'id']

    def __str__(self):
        return f'{self.sku.code} 账面 {self.book_quantity} / 实盘 {self.counted_quantity}'

    @property
    def difference(self):
        return self.counted_quantity - self.book_quantity


class Movement(DocumentModel):
    """调拨单（对标 M_Movement）：仓间/库位间转移。"""

    doc_type = 'movement'

    objects = scoped_manager('created_by', 'org')

    doc_no = models.CharField(max_length=32, unique=True, verbose_name='调拨单号')
    doc_date = models.DateField(verbose_name='业务日期')
    from_warehouse = models.ForeignKey(
        Warehouse, on_delete=models.PROTECT, related_name='movements_out', verbose_name='调出仓库',
    )
    to_warehouse = models.ForeignKey(
        Warehouse, on_delete=models.PROTECT, related_name='movements_in', verbose_name='调入仓库',
    )
    description = models.CharField(max_length=300, blank=True, default='', verbose_name='摘要')
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='movements', verbose_name='所属组织',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='movements_created', verbose_name='制单人',
    )
    completed_at = models.DateTimeField(null=True, blank=True, verbose_name='完成时间')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '调拨单'
        verbose_name_plural = '调拨单'
        ordering = ['-doc_date', '-id']

    def __str__(self):
        return f'{self.doc_no}（{self.from_warehouse.code}→{self.to_warehouse.code}）'

    def before_complete(self, operator=None, **ctx):
        from . import services_docs

        services_docs.validate_movement(self)

    def after_complete(self, operator=None, **ctx):
        from . import services_docs

        services_docs.apply_movement(self, operator=operator)

    def after_void(self, operator=None, **ctx):
        from . import services_docs

        services_docs.reverse_movement_stock(self, operator=operator, reason='作废')

    def after_reverse(self, operator=None, **ctx):
        from . import services_docs

        services_docs.reverse_movement_stock(self, operator=operator, reason='冲销')


class MovementLine(models.Model):
    movement = models.ForeignKey(
        Movement, on_delete=models.CASCADE, related_name='lines', verbose_name='调拨单',
    )
    line_no = models.PositiveSmallIntegerField(default=0, verbose_name='行号')
    sku = models.ForeignKey(
        'products.Sku', on_delete=models.PROTECT, related_name='movement_lines', verbose_name='SKU',
    )
    from_locator = models.ForeignKey(
        Locator, null=True, blank=True, on_delete=models.PROTECT,
        related_name='movement_lines_out', verbose_name='调出库位',
    )
    to_locator = models.ForeignKey(
        Locator, null=True, blank=True, on_delete=models.PROTECT,
        related_name='movement_lines_in', verbose_name='调入库位',
    )
    lot = models.ForeignKey(
        Lot, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='movement_lines', verbose_name='批次',
    )
    attribute_instance = models.ForeignKey(
        AttributeSetInstance, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='movement_lines', verbose_name='属性集实例',
    )
    quantity = models.PositiveIntegerField(verbose_name='数量')
    confirmed_quantity = models.PositiveIntegerField(default=0, verbose_name='已确认数量')
    unit_cost = models.DecimalField(
        max_digits=14, decimal_places=4, null=True, blank=True, verbose_name='单位成本',
    )

    class Meta:
        verbose_name = '调拨行'
        verbose_name_plural = '调拨行'
        ordering = ['line_no', 'id']

    def __str__(self):
        return f'{self.sku.code} x{self.quantity}'

    @property
    def remaining_quantity(self):
        return max(self.quantity - self.confirmed_quantity, 0)


class MovementConfirm(DocumentModel):
    """调拨确认单（对标 M_MovementConfirm）：支持分批确认。"""

    doc_type = 'movement_confirm'

    objects = scoped_manager('created_by', 'org')

    doc_no = models.CharField(max_length=32, unique=True, verbose_name='确认单号')
    movement = models.ForeignKey(
        Movement, on_delete=models.CASCADE, related_name='confirms', verbose_name='调拨单',
    )
    doc_date = models.DateField(verbose_name='确认日期')
    description = models.CharField(max_length=300, blank=True, default='', verbose_name='摘要')
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='movement_confirms', verbose_name='所属组织',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='movement_confirms_created', verbose_name='制单人',
    )
    completed_at = models.DateTimeField(null=True, blank=True, verbose_name='确认时间')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '调拨确认单'
        verbose_name_plural = '调拨确认单'
        ordering = ['-doc_date', '-id']

    def __str__(self):
        return f'{self.doc_no} / {self.movement.doc_no}'

    def before_complete(self, operator=None, **ctx):
        from . import services_docs

        services_docs.validate_movement_confirm(self)

    def after_complete(self, operator=None, **ctx):
        from . import services_docs

        services_docs.apply_movement_confirm(self, operator=operator)

    def after_void(self, operator=None, **ctx):
        from . import services_docs

        services_docs.reverse_movement_confirm(self, operator=operator, reason='作废')

    def after_reverse(self, operator=None, **ctx):
        from . import services_docs

        services_docs.reverse_movement_confirm(self, operator=operator, reason='冲销')


class MovementConfirmLine(models.Model):
    movement_confirm = models.ForeignKey(
        MovementConfirm, on_delete=models.CASCADE, related_name='lines', verbose_name='确认单',
    )
    movement_line = models.ForeignKey(
        MovementLine, on_delete=models.PROTECT, related_name='confirm_lines', verbose_name='调拨行',
    )
    quantity = models.PositiveIntegerField(verbose_name='确认数量')

    class Meta:
        verbose_name = '调拨确认行'
        verbose_name_plural = '调拨确认行'
        ordering = ['id']


# ---------------------------------------------------------------------------
# M2-3 成本引擎：成本类型/要素/成本主档/成本明细/成本队列
# ---------------------------------------------------------------------------

class CostType(models.Model):
    """成本类型（对标 M_CostType）：标准成本/实际成本等口径。"""
    code = models.CharField(max_length=20, unique=True, verbose_name='编码')
    name = models.CharField(max_length=50, verbose_name='名称')
    is_standard = models.BooleanField(default=False, verbose_name='标准成本')
    is_active = models.BooleanField(default=True, verbose_name='启用')

    class Meta:
        verbose_name = '成本类型'
        verbose_name_plural = '成本类型'
        ordering = ['code']

    def __str__(self):
        return f'{self.name}（{self.code}）'


class CostElement(models.Model):
    """成本要素（对标 M_CostElement）：材料/人工/制造费用。"""

    class Type(models.TextChoices):
        MATERIAL = 'material', '材料'
        LABOR = 'labor', '人工'
        OVERHEAD = 'overhead', '制造费用'
        OTHER = 'other', '其他'

    code = models.CharField(max_length=20, unique=True, verbose_name='编码')
    name = models.CharField(max_length=50, verbose_name='名称')
    element_type = models.CharField(
        max_length=20, choices=Type.choices, default=Type.MATERIAL, verbose_name='要素类型',
    )
    is_active = models.BooleanField(default=True, verbose_name='启用')

    class Meta:
        verbose_name = '成本要素'
        verbose_name_plural = '成本要素'
        ordering = ['code']

    def __str__(self):
        return f'{self.name}（{self.code}）'


class Cost(models.Model):
    """成本主档（对标 M_Cost）：仓×SKU×批次 的当前数量/金额/单位成本。"""
    METHOD_CHOICES = [
        ('moving_average', '移动加权平均'),
        ('fifo', '先进先出'),
    ]

    warehouse = models.ForeignKey(
        Warehouse, on_delete=models.CASCADE, related_name='costs', verbose_name='仓库',
    )
    sku = models.ForeignKey(
        'products.Sku', on_delete=models.CASCADE, related_name='costs', verbose_name='SKU',
    )
    lot = models.ForeignKey(
        Lot, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='costs', verbose_name='批次',
    )
    method = models.CharField(
        max_length=20, choices=METHOD_CHOICES, default='moving_average', verbose_name='计价方法',
    )
    quantity = models.DecimalField(max_digits=18, decimal_places=4, default=0, verbose_name='成本数量')
    total_value = models.DecimalField(max_digits=18, decimal_places=2, default=0, verbose_name='库存金额')
    unit_cost = models.DecimalField(max_digits=18, decimal_places=4, default=0, verbose_name='单位成本')
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '成本主档'
        verbose_name_plural = '成本主档'
        unique_together = [['warehouse', 'sku', 'lot']]
        ordering = ['warehouse_id', 'sku_id', 'id']

    def __str__(self):
        return f'{self.warehouse.code}/{self.sku.code} qty={self.quantity} cost={self.unit_cost}'


class CostDetail(models.Model):
    """成本明细账（对标 M_CostDetail）：每次数量变动对应一条成本流水。"""

    class Direction(models.TextChoices):
        IN = 'in', '入库'
        OUT = 'out', '出库'

    cost = models.ForeignKey(
        Cost, on_delete=models.CASCADE, related_name='details', verbose_name='成本主档',
    )
    movement = models.ForeignKey(
        StockMovement, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='cost_details', verbose_name='库存流水',
    )
    direction = models.CharField(max_length=8, choices=Direction.choices, verbose_name='方向')
    quantity = models.DecimalField(max_digits=18, decimal_places=4, verbose_name='数量')
    unit_cost = models.DecimalField(max_digits=18, decimal_places=4, verbose_name='单位成本')
    amount = models.DecimalField(max_digits=18, decimal_places=2, verbose_name='金额')
    before_quantity = models.DecimalField(max_digits=18, decimal_places=4, default=0, verbose_name='变动前数量')
    after_quantity = models.DecimalField(max_digits=18, decimal_places=4, default=0, verbose_name='变动后数量')
    before_value = models.DecimalField(max_digits=18, decimal_places=2, default=0, verbose_name='变动前金额')
    after_value = models.DecimalField(max_digits=18, decimal_places=2, default=0, verbose_name='变动后金额')
    cost_element = models.ForeignKey(
        CostElement, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='details', verbose_name='成本要素',
    )
    note = models.CharField(max_length=255, blank=True, default='', verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '成本明细'
        verbose_name_plural = '成本明细'
        ordering = ['-created_at', '-id']
        indexes = [models.Index(fields=['cost', '-created_at'])]

    def __str__(self):
        return f'{self.cost} {self.direction} {self.quantity}@{self.unit_cost}'


class CostQueue(models.Model):
    """FIFO 成本层（对标 M_CostQueue）：入库一层，出库按层消耗。"""
    cost = models.ForeignKey(
        Cost, on_delete=models.CASCADE, related_name='queues', verbose_name='成本主档',
    )
    lot = models.ForeignKey(
        Lot, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='cost_queues', verbose_name='批次',
    )
    quantity = models.DecimalField(max_digits=18, decimal_places=4, verbose_name='层数量')
    remaining_quantity = models.DecimalField(max_digits=18, decimal_places=4, verbose_name='剩余数量')
    unit_cost = models.DecimalField(max_digits=18, decimal_places=4, verbose_name='层单位成本')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '成本队列'
        verbose_name_plural = '成本队列'
        ordering = ['created_at', 'id']
        indexes = [models.Index(fields=['cost', 'remaining_quantity'])]

    def __str__(self):
        return f'{self.cost_id} layer {self.remaining_quantity}@{self.unit_cost}'


class WarehouseAcct(models.Model):
    """仓库科目映射（对标 M_Warehouse_Acct）：库存/盘损/成本差异等按仓覆盖默认科目。"""

    class Key(models.TextChoices):
        INVENTORY = 'inventory', '库存商品'
        INVENTORY_ADJUSTMENT = 'inventory_adjustment', '待处理财产损溢'
        GRIR = 'grir', '应付暂估（GRIR）'
        COGS = 'cogs', '主营业务成本'
        PRODUCTION_WIP = 'production_wip', '生产成本—基本生产成本'

    warehouse = models.ForeignKey(
        Warehouse, on_delete=models.CASCADE, related_name='accounts', verbose_name='仓库',
    )
    schema = models.ForeignKey(
        'accounting.AcctSchema', null=True, blank=True, on_delete=models.CASCADE,
        related_name='warehouse_accounts', verbose_name='会计方案',
    )
    key = models.CharField(max_length=32, choices=Key.choices, verbose_name='科目用途')
    account = models.ForeignKey(
        'accounting.Account', on_delete=models.PROTECT,
        related_name='warehouse_accounts', verbose_name='科目',
    )

    class Meta:
        verbose_name = '仓库科目映射'
        verbose_name_plural = '仓库科目映射'
        unique_together = [['warehouse', 'schema', 'key']]

    def __str__(self):
        return f'{self.warehouse.code}:{self.key}->{self.account.code}'


# ---------------------------------------------------------------------------
# M2-5 补货规则与净需求建议
# ---------------------------------------------------------------------------

class Replenish(models.Model):
    """补货规则（对标 M_Replenish）：仓×SKU 的最小/最大/安全库存与补货点。"""
    warehouse = models.ForeignKey(
        Warehouse, on_delete=models.CASCADE, related_name='replenishes', verbose_name='仓库',
    )
    sku = models.ForeignKey(
        'products.Sku', on_delete=models.CASCADE, related_name='replenishes', verbose_name='SKU',
    )
    min_qty = models.PositiveIntegerField(default=0, verbose_name='最小库存')
    max_qty = models.PositiveIntegerField(default=0, verbose_name='最大库存')
    safety_qty = models.PositiveIntegerField(default=0, verbose_name='安全库存')
    reorder_point = models.PositiveIntegerField(default=0, verbose_name='补货点')
    is_active = models.BooleanField(default=True, verbose_name='启用')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '补货规则'
        verbose_name_plural = '补货规则'
        unique_together = [['warehouse', 'sku']]
        ordering = ['warehouse_id', 'sku_id']

    def __str__(self):
        return f'{self.warehouse.code}/{self.sku.code} min={self.min_qty} max={self.max_qty}'


class ReplenishSuggestion(models.Model):
    """补货建议（M2-5）：净需求计算结果的持久化，供采购/生产转换。"""

    class Status(models.TextChoices):
        OPEN = 'open', '待处理'
        CONVERTED = 'converted', '已转换'
        IGNORED = 'ignored', '已忽略'

    warehouse = models.ForeignKey(
        Warehouse, on_delete=models.CASCADE, related_name='replenish_suggestions', verbose_name='仓库',
    )
    sku = models.ForeignKey(
        'products.Sku', on_delete=models.CASCADE, related_name='replenish_suggestions', verbose_name='SKU',
    )
    on_hand = models.IntegerField(default=0, verbose_name='现库存')
    in_transit = models.IntegerField(default=0, verbose_name='在途数量')
    safety_qty = models.PositiveIntegerField(default=0, verbose_name='安全库存')
    suggested_qty = models.PositiveIntegerField(default=0, verbose_name='建议补货数量')
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.OPEN, verbose_name='状态',
    )
    note = models.CharField(max_length=255, blank=True, default='', verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '补货建议'
        verbose_name_plural = '补货建议'
        ordering = ['-created_at', '-id']

    def __str__(self):
        return f'{self.warehouse.code}/{self.sku.code} 建议 {self.suggested_qty}'
