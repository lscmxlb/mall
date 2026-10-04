from django.db import models


class ScreeningPrice(models.Model):
    """价格筛选区间"""
    label = models.CharField('区间标签', max_length=50, help_text='如: 0-50, 50-100')
    min_price = models.DecimalField('最低价格', max_digits=10, decimal_places=2, default=0)
    max_price = models.DecimalField('最高价格', max_digits=10, decimal_places=2, null=True, blank=True, help_text='NULL表示无上限')
    sort_order = models.IntegerField('排序', default=0)
    is_active = models.BooleanField('是否启用', default=True)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)

    class Meta:
        ordering = ['sort_order']
        verbose_name = '价格筛选'
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.label
