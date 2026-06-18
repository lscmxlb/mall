from django.db import models


class Link(models.Model):
    """友情链接"""
    name = models.CharField('链接名称', max_length=100)
    url = models.URLField('链接地址')
    icon = models.CharField('图标', max_length=255, blank=True, default='')
    description = models.TextField('描述', blank=True, default='')
    sort_order = models.IntegerField('排序', default=0)
    is_active = models.BooleanField('是否启用', default=True)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)

    class Meta:
        ordering = ['sort_order']
        verbose_name = '友情链接'
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.name
