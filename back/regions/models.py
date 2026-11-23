from django.db import models


class Region(models.Model):
    """运营地区（SPEC_20261008）：单租户下的业务维度，不是租户。"""

    name = models.CharField(max_length=50, verbose_name='地区名')
    code = models.CharField(max_length=32, unique=True, verbose_name='地区编码')
    cities = models.JSONField(default=list, blank=True, verbose_name='覆盖城市')
    is_default = models.BooleanField(default=False, verbose_name='是否默认地区')
    default_store = models.ForeignKey(
        'store.Store', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='default_regions', verbose_name='默认门店',
    )
    split_account_id = models.BigIntegerField(default=0, verbose_name='收款主体ID')
    deposit_custodian_account_id = models.BigIntegerField(
        default=0, verbose_name='押金代管主体ID',
    )
    ysepay_merc_id = models.CharField(max_length=64, blank=True, default='', verbose_name='银盛商户号')
    split_open = models.BooleanField(default=False, verbose_name='启用银盛分账')
    split_fee_merc_id = models.CharField(max_length=64, blank=True, default='', verbose_name='手续费主体商户号')
    status = models.BooleanField(default=True, verbose_name='是否启用')
    remark = models.CharField(max_length=255, blank=True, default='', verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '运营地区'
        verbose_name_plural = '运营地区'
        ordering = ['-is_default', 'id']

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if self.is_default:
            Region.objects.filter(is_default=True).exclude(pk=self.pk).update(is_default=False)
        super().save(*args, **kwargs)


class RegionStore(models.Model):
    """地区-门店归属；同一门店可服务多个地区。"""

    region = models.ForeignKey(
        Region, on_delete=models.CASCADE, related_name='region_stores', verbose_name='地区',
    )
    store = models.ForeignKey(
        'store.Store', on_delete=models.CASCADE, related_name='region_links', verbose_name='门店',
    )
    is_default = models.BooleanField(default=False, verbose_name='地区默认门店')
    status = models.BooleanField(default=True, verbose_name='是否启用')
    sort_order = models.IntegerField(default=0, verbose_name='排序')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '地区门店'
        verbose_name_plural = '地区门店'
        ordering = ['sort_order', 'id']
        constraints = [
            models.UniqueConstraint(fields=['region', 'store'], name='uk_region_store'),
        ]

    def __str__(self):
        return f'{self.region.name}/{self.store.name}'


class RegionProduct(models.Model):
    """地区-商品可用性与地区价覆盖。"""

    region = models.ForeignKey(
        Region, on_delete=models.CASCADE, related_name='region_products', verbose_name='地区',
    )
    product = models.ForeignKey(
        'products.Product', on_delete=models.CASCADE,
        related_name='region_links', verbose_name='商品',
    )
    is_available = models.BooleanField(default=True, verbose_name='是否可用')
    price_override = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True,
        verbose_name='地区价',
    )
    sort_order = models.IntegerField(default=0, verbose_name='排序')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '地区商品'
        verbose_name_plural = '地区商品'
        ordering = ['sort_order', 'id']
        constraints = [
            models.UniqueConstraint(fields=['region', 'product'], name='uk_region_product'),
        ]

    def __str__(self):
        return f'{self.region.name}/{self.product.title}'