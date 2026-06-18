from django.db import models


class Warehouse(models.Model):
    """仓库管理"""
    TYPE_CHOICES = [
        ('self', '自营仓库'),
        ('third_party', '第三方仓库'),
        ('store', '门店仓库'),
    ]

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
    """仓库商品库存"""
    warehouse = models.ForeignKey(
        Warehouse, on_delete=models.CASCADE, related_name='goods',
        verbose_name='仓库'
    )
    product = models.ForeignKey(
        'products.Product', on_delete=models.CASCADE, related_name='warehouse_stocks',
        verbose_name='商品'
    )
    sku = models.ForeignKey(
        'products.GoodsSpecBase', on_delete=models.CASCADE, null=True, blank=True,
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
