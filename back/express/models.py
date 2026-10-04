from django.db import models


class Express(models.Model):
    """快递公司配置"""
    name = models.CharField(max_length=100, unique=True, verbose_name='快递公司名称')
    code = models.CharField(max_length=50, unique=True, verbose_name='快递公司编码')
    logo = models.CharField(max_length=500, blank=True, verbose_name='Logo URL')
    phone = models.CharField(max_length=50, blank=True, verbose_name='客服电话')
    website = models.URLField(blank=True, verbose_name='官网')
    tracking_url_template = models.CharField(
        max_length=500, blank=True,
        verbose_name='物流追踪URL模板（{tracking_no}为占位符）'
    )
    is_active = models.BooleanField(default=True, verbose_name='是否启用')
    sort_order = models.PositiveIntegerField(default=0, verbose_name='排序')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '快递公司'
        verbose_name_plural = '快递公司'
        ordering = ['sort_order', 'id']

    def __str__(self):
        return f'{self.name} ({self.code})'
