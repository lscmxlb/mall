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


class StoreListing(models.Model):
    """门店渠道商品（D11/D16）：同城门店独立 listing，商品可多门店铺货。

    门店订单走订单核心 `channel=store`，本表只负责「哪个商品在哪个门店可售」；
    价格仍挂 SKU（与商城/抖音同口径）。
    """
    STATUS_CHOICES = [
        ('on_sale', '在售'),
        ('off_sale', '下架'),
    ]

    store = models.ForeignKey(
        'store.Store', on_delete=models.CASCADE,
        related_name='listings', verbose_name='门店',
    )
    product = models.ForeignKey(
        'products.Product', on_delete=models.CASCADE,
        related_name='store_listings', verbose_name='商品（SPU）',
    )
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default='off_sale', verbose_name='门店在售状态',
    )
    sort_order = models.IntegerField(default=0, verbose_name='排序')
    on_sale_at = models.DateTimeField(null=True, blank=True, verbose_name='上架时间')
    off_sale_at = models.DateTimeField(null=True, blank=True, verbose_name='下架时间')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        verbose_name = '门店渠道商品'
        verbose_name_plural = '门店渠道商品'
        unique_together = [('store', 'product')]
        ordering = ['sort_order', '-created_at']
        indexes = [
            models.Index(fields=['store', 'status']),
        ]

    def __str__(self):
        return f'{self.store.name} - {self.product.title}（{self.get_status_display()}）'


class DouyinListing(models.Model):
    """抖音渠道商品（D11/D15）：自媒体渠道独立 listing 表，挂 SPU。

    同步与上架/下架一律经 service_plugins 的 douyin 渠道插件（invoke_plugin），
    external_id/external_status 为抖音侧标识与状态快照，本表 status 为本地镜像。
    """
    STATUS_CHOICES = [
        ('on_sale', '在售'),
        ('off_sale', '下架'),
    ]

    product = models.OneToOneField(
        'products.Product', on_delete=models.CASCADE,
        related_name='douyin_listing', verbose_name='商品（SPU）',
    )
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default='off_sale', verbose_name='抖音状态（本地镜像）',
    )
    external_id = models.CharField(
        max_length=64, blank=True, default='', db_index=True, verbose_name='抖音商品ID',
    )
    external_status = models.CharField(
        max_length=32, blank=True, default='', verbose_name='抖音平台状态快照',
    )
    last_synced_at = models.DateTimeField(null=True, blank=True, verbose_name='最近同步时间')
    sync_message = models.CharField(max_length=255, blank=True, default='', verbose_name='同步信息')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        verbose_name = '抖音渠道商品'
        verbose_name_plural = '抖音渠道商品'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.product.title}（{self.get_status_display()}）'


class WechatChannelsListing(models.Model):
    """视频号渠道商品（D11/D15）：一种渠道一张 listing 表，挂 SPU。

    同步与上架/下架经 service_plugins 的 wechat_channels 渠道插件；
    external_id/external_status 为视频号侧标识与状态快照，本表 status 为本地镜像。
    """
    STATUS_CHOICES = [
        ('on_sale', '在售'),
        ('off_sale', '下架'),
    ]

    product = models.OneToOneField(
        'products.Product', on_delete=models.CASCADE,
        related_name='wechat_channels_listing', verbose_name='商品（SPU）',
    )
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default='off_sale', verbose_name='视频号状态（本地镜像）',
    )
    external_id = models.CharField(
        max_length=64, blank=True, default='', db_index=True, verbose_name='视频号商品ID',
    )
    external_status = models.CharField(
        max_length=32, blank=True, default='', verbose_name='视频号平台状态快照',
    )
    last_synced_at = models.DateTimeField(null=True, blank=True, verbose_name='最近同步时间')
    sync_message = models.CharField(max_length=255, blank=True, default='', verbose_name='同步信息')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        verbose_name = '视频号渠道商品'
        verbose_name_plural = '视频号渠道商品'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.product.title}（{self.get_status_display()}）'


class XiaohongshuListing(models.Model):
    """小红书渠道商品（D11/D15）：一种渠道一张 listing 表，挂 SPU。

    同步与上架/下架经 service_plugins 的 xiaohongshu 渠道插件；
    external_id/external_status 为小红书侧标识与状态快照，本表 status 为本地镜像。
    """
    STATUS_CHOICES = [
        ('on_sale', '在售'),
        ('off_sale', '下架'),
    ]

    product = models.OneToOneField(
        'products.Product', on_delete=models.CASCADE,
        related_name='xiaohongshu_listing', verbose_name='商品（SPU）',
    )
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default='off_sale', verbose_name='小红书状态（本地镜像）',
    )
    external_id = models.CharField(
        max_length=64, blank=True, default='', db_index=True, verbose_name='小红书商品ID',
    )
    external_status = models.CharField(
        max_length=32, blank=True, default='', verbose_name='小红书平台状态快照',
    )
    last_synced_at = models.DateTimeField(null=True, blank=True, verbose_name='最近同步时间')
    sync_message = models.CharField(max_length=255, blank=True, default='', verbose_name='同步信息')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        verbose_name = '小红书渠道商品'
        verbose_name_plural = '小红书渠道商品'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.product.title}（{self.get_status_display()}）'
