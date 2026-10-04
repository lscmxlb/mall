from django.db import models


class Plugin(models.Model):
    """插件注册表 - 插件市场"""
    TYPE_CHOICES = [
        ('payment', '支付插件'),
        ('shipping', '物流插件'),
        ('notification', '通知插件'),
        ('storage', '存储插件'),
        ('marketing', '营销插件'),
        ('tool', '工具插件'),
        ('other', '其他'),
    ]
    STATUS_CHOICES = [
        ('inactive', '未安装'),
        ('installed', '已安装'),
        ('enabled', '已启用'),
        ('disabled', '已禁用'),
    ]

    name = models.CharField('插件名称', max_length=100)
    plugin_code = models.CharField('插件标识', max_length=50, unique=True)
    version = models.CharField('版本号', max_length=20, default='1.0.0')
    plugin_type = models.CharField('插件类型', max_length=20, choices=TYPE_CHOICES, default='other')
    description = models.TextField('插件描述', blank=True, default='')
    author = models.CharField('作者', max_length=100, blank=True, default='')
    icon = models.CharField('图标', max_length=255, blank=True, default='')
    config = models.JSONField('插件配置', default=dict, blank=True)
    status = models.CharField('状态', max_length=20, choices=STATUS_CHOICES, default='inactive')
    price = models.DecimalField('价格', max_digits=8, decimal_places=2, null=True, blank=True)
    installed_at = models.DateTimeField('安装时间', null=True, blank=True)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = '插件'
        verbose_name_plural = verbose_name

    def __str__(self):
        return f'{self.name} ({self.plugin_code} v{self.version})'
