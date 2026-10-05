from django.conf import settings
from django.db import models


class Merchant(models.Model):
    """入驻商档案（D8）：商城内可选的入驻商家，自营商品归属为空。"""
    STATUS_CHOICES = [
        ('pending', '待审核'),
        ('approved', '已通过'),
        ('suspended', '已停用'),
        ('rejected', '已驳回'),
    ]

    code = models.CharField(max_length=32, unique=True, verbose_name='入驻商编码')
    name = models.CharField(max_length=200, verbose_name='入驻商名称')
    logo = models.ForeignKey(
        'content.MediaFile', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='merchant_logos', verbose_name='Logo',
    )
    description = models.TextField(blank=True, verbose_name='简介')
    contact_name = models.CharField(max_length=50, blank=True, verbose_name='联系人')
    phone = models.CharField(max_length=50, blank=True, verbose_name='联系电话')
    business_license = models.ForeignKey(
        'content.MediaFile', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='merchant_licenses', verbose_name='营业执照',
    )
    license_number = models.CharField(max_length=100, blank=True, verbose_name='营业执照号')
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default='pending', verbose_name='状态',
    )
    commission_rate = models.DecimalField(
        max_digits=5, decimal_places=4, null=True, blank=True,
        verbose_name='佣金率覆盖（空=按类目，P4-4 消费）',
    )
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='owned_merchants', verbose_name='主理人账号（P4-5 预留）',
    )

    approved_at = models.DateTimeField(null=True, blank=True, verbose_name='审核通过时间')
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='approved_merchants', verbose_name='审核人',
    )
    review_comment = models.TextField(blank=True, verbose_name='审核意见')

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '入驻商'
        verbose_name_plural = '入驻商'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.name}（{self.get_status_display()}）'
