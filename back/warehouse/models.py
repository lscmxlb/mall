from django.conf import settings
from django.db import models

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
        max_digits=12, decimal_places=2, null=True, blank=True, verbose_name='单位成本'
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
