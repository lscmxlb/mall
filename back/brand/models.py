from django.db import models


class BrandCategory(models.Model):
    """品牌分类（国际品牌/国产品牌/新锐品牌等）"""
    name = models.CharField(max_length=100, unique=True, verbose_name='分类名称')
    slug = models.SlugField(unique=True, verbose_name='URL标识')
    sort_order = models.PositiveIntegerField(default=0, verbose_name='排序')
    description = models.TextField(blank=True, verbose_name='描述')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '品牌分类'
        verbose_name_plural = '品牌分类'
        ordering = ['sort_order', 'id']

    def __str__(self):
        return self.name


class Brand(models.Model):
    """品牌管理"""
    name = models.CharField(max_length=100, unique=True, verbose_name='品牌名称')
    slug = models.SlugField(unique=True, verbose_name='URL标识')
    category = models.ForeignKey(
        BrandCategory, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='brands', verbose_name='品牌分类'
    )
    logo = models.CharField(max_length=500, blank=True, verbose_name='品牌Logo URL')
    description = models.TextField(blank=True, verbose_name='品牌描述')
    country = models.CharField(max_length=100, blank=True, verbose_name='国家/地区')
    website = models.URLField(blank=True, verbose_name='官网')
    is_active = models.BooleanField(default=True, verbose_name='是否启用')
    sort_order = models.PositiveIntegerField(default=0, verbose_name='排序')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '品牌'
        verbose_name_plural = '品牌'
        ordering = ['sort_order', 'id']
        indexes = [
            models.Index(fields=['is_active', 'name']),
        ]

    def __str__(self):
        return self.name
