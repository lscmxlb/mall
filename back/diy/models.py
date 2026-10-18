from django.db import models


class DiyPage(models.Model):
    """DIY 页面：区块式可视化装修，发布后由 H5 /diy/<page_code> 渲染。"""

    TYPE_CHOICES = [
        ('home', '首页'),
        ('activity', '活动页'),
        ('custom', '自定义页'),
    ]
    STATUS_CHOICES = [
        ('draft', '草稿'),
        ('published', '已发布'),
        ('offline', '已下线'),
    ]

    name = models.CharField('页面名称', max_length=100)
    page_code = models.CharField('页面标识', max_length=50, unique=True)
    page_type = models.CharField('页面类型', max_length=20, choices=TYPE_CHOICES, default='custom')
    components = models.JSONField('组件配置', default=list, blank=True, help_text='编辑中的区块 JSON 配置')
    published_components = models.JSONField(
        '已发布组件配置', default=list, blank=True, help_text='发布时快照，H5 渲染以此为准',
    )
    status = models.CharField('状态', max_length=20, choices=STATUS_CHOICES, default='draft')
    preview_image = models.CharField('封面图', max_length=500, blank=True, default='')
    publish_at = models.DateTimeField('发布时间', null=True, blank=True)
    sort_order = models.IntegerField('排序', default=0)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        ordering = ['sort_order', '-created_at']
        verbose_name = 'DIY页面'
        verbose_name_plural = verbose_name

    def __str__(self):
        return f'{self.name} ({self.page_code})'
