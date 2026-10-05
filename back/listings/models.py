from django.db import models


class MallListing(models.Model):
    """商城渠道商品（D11/§7.2）：一种渠道一张 listing 表，listing 挂 SPU、价格挂 SKU。"""
    STATUS_CHOICES = [
        ('on_sale', '在售'),
        ('off_sale', '下架'),
    ]

    product = models.OneToOneField(
        'products.Product', on_delete=models.CASCADE,
        related_name='mall_listing', verbose_name='商品（SPU）',
    )
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default='on_sale', verbose_name='商城状态',
    )
    is_featured = models.BooleanField(default=False, verbose_name='是否推荐')
    sort_order = models.IntegerField(default=0, verbose_name='排序')
    merchant = models.ForeignKey(
        'merchants.Merchant', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='mall_listings', verbose_name='入驻商（自营为空）',
    )
    on_sale_at = models.DateTimeField(null=True, blank=True, verbose_name='上架时间')
    off_sale_at = models.DateTimeField(null=True, blank=True, verbose_name='下架时间')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        verbose_name = '商城渠道商品'
        verbose_name_plural = '商城渠道商品'
        ordering = ['sort_order', '-created_at']

    def __str__(self):
        return f'{self.product.title}（{self.get_status_display()}）'
