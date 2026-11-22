from django.db import models
from django.conf import settings


class Review(models.Model):
    """评价"""
    STATUS_CHOICES = [
        ('published', '已发布'),
        ('hidden', '已隐藏'),
        ('pending_review', '待审核'),
    ]

    order = models.ForeignKey(
        'orders.Order', on_delete=models.CASCADE,
        related_name='reviews', verbose_name='关联订单'
    )
    merchant = models.ForeignKey(
        'merchants.Merchant', on_delete=models.CASCADE, null=True, blank=True,
        related_name='reviews', verbose_name='商户'
    )
    product = models.ForeignKey(
        'products.Product', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='reviews', verbose_name='商品/服务'
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='reviews', verbose_name='评价用户'
    )
    rating = models.PositiveIntegerField(verbose_name='评分（1-5）')
    content = models.TextField(verbose_name='评价内容')
    images = models.ManyToManyField('content.MediaFile', blank=True, verbose_name='评价图片')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='published', verbose_name='状态')
    merchant_reply = models.TextField(blank=True, verbose_name='商户回复')
    merchant_reply_at = models.DateTimeField(null=True, blank=True, verbose_name='回复时间')
    like_count = models.PositiveIntegerField(default=0, verbose_name='点赞数')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '评价'
        verbose_name_plural = '评价'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['merchant', '-created_at']),
            models.Index(fields=['user', '-created_at']),
            models.Index(fields=['rating', '-created_at']),
        ]

    def __str__(self):
        merchant_name = self.merchant.name if self.merchant else '自营'
        return f'{self.user.username} -> {merchant_name} ({self.rating}星)'


class ReviewLike(models.Model):
    """评价点赞"""
    review = models.ForeignKey(
        Review, on_delete=models.CASCADE,
        related_name='likes', verbose_name='评价'
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='review_likes', verbose_name='用户'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = '评价点赞'
        verbose_name_plural = '评价点赞'
        unique_together = ['review', 'user']

    def __str__(self):
        return f'{self.user.username} 点赞了评价 #{self.review.id}'
