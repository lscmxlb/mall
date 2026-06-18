from django.db import models
from django.conf import settings


class SearchHistory(models.Model):
    """搜索历史"""
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, blank=True,
        related_name='search_history', verbose_name='用户'
    )
    keyword = models.CharField(max_length=200, verbose_name='搜索关键词')
    source = models.CharField(max_length=20, default='product', verbose_name='搜索来源')
    ip_address = models.GenericIPAddressField(null=True, blank=True, verbose_name='IP地址')
    search_count = models.PositiveIntegerField(default=1, verbose_name='搜索次数')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='首次搜索时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='最后搜索时间')

    class Meta:
        verbose_name = '搜索历史'
        verbose_name_plural = '搜索历史'
        ordering = ['-updated_at']
        indexes = [
            models.Index(fields=['user', '-updated_at']),
            models.Index(fields=['keyword', '-updated_at']),
        ]

    def __str__(self):
        return f'{self.keyword} ({self.search_count}次)'


class GoodsBrowse(models.Model):
    """商品浏览记录"""
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='browse_history', verbose_name='用户'
    )
    product = models.ForeignKey(
        'products.Product', on_delete=models.CASCADE,
        verbose_name='商品'
    )
    browse_count = models.PositiveIntegerField(default=1, verbose_name='浏览次数')
    last_browse_at = models.DateTimeField(auto_now=True, verbose_name='最后浏览时间')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='首次浏览时间')

    class Meta:
        verbose_name = '浏览记录'
        verbose_name_plural = '浏览记录'
        unique_together = [['user', 'product']]
        ordering = ['-last_browse_at']
        indexes = [
            models.Index(fields=['user', '-last_browse_at']),
        ]

    def __str__(self):
        return f'{self.user.username} 浏览 {self.product.title}'


class Message(models.Model):
    """站内消息"""
    TYPE_CHOICES = [
        ('system', '系统通知'),
        ('order', '订单通知'),
        ('aftersale', '售后通知'),
        ('promotion', '促销通知'),
        ('personal', '私信'),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='messages', verbose_name='接收用户'
    )
    type = models.CharField(max_length=20, choices=TYPE_CHOICES, default='system', verbose_name='消息类型')
    title = models.CharField(max_length=200, verbose_name='标题')
    content = models.TextField(verbose_name='内容')
    is_read = models.BooleanField(default=False, verbose_name='是否已读')
    related_type = models.CharField(max_length=50, blank=True, verbose_name='关联类型')
    related_id = models.PositiveIntegerField(null=True, blank=True, verbose_name='关联ID')
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='sent_messages', verbose_name='发送者'
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='发送时间')
    read_at = models.DateTimeField(null=True, blank=True, verbose_name='阅读时间')

    class Meta:
        verbose_name = '站内消息'
        verbose_name_plural = '站内消息'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', 'is_read', '-created_at']),
        ]

    def __str__(self):
        return f'{self.user.username} - {self.title}'
