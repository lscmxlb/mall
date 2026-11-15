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


class WarehouseGoods(models.Model):
    """仓库商品库存（缓存层）：数量/锁定仅允许经 warehouse.services 流水写入口变更，禁直改。"""
    # 数据权限（M0）：库存聚合随仓库组织裁剪
    objects = scoped_manager(user_field=None, org_field='warehouse__org')

    warehouse = models.ForeignKey(
        Warehouse, on_delete=models.CASCADE, related_name='goods',
        verbose_name='仓库'
    )
    product = models.ForeignKey(
        'products.Product', on_delete=models.CASCADE, related_name='warehouse_stocks',
        verbose_name='商品'
    )
    sku = models.ForeignKey(
        'products.Sku', on_delete=models.CASCADE, null=True, blank=True,
        related_name='warehouse_stocks', verbose_name='SKU'
    )
    quantity = models.PositiveIntegerField(default=0, verbose_name='库存数量')
    locked_quantity = models.PositiveIntegerField(default=0, verbose_name='锁定数量')
    min_quantity = models.PositiveIntegerField(default=0, verbose_name='最低库存预警')
    location = models.CharField(max_length=100, blank=True, verbose_name='库位编号')
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '仓库商品'
        verbose_name_plural = '仓库商品'
        unique_together = [['warehouse', 'product', 'sku']]
        indexes = [
            models.Index(fields=['warehouse', 'product']),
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
