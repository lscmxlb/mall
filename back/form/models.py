from django.db import models
from django.conf import settings


class FormInput(models.Model):
    """自定义表单定义 - 可视化表单设计器"""
    TYPE_CHOICES = [
        ('feedback', '意见反馈'),
        ('survey', '问卷调查'),
        ('registration', '报名表单'),
        ('custom', '自定义'),
    ]
    STATUS_CHOICES = [
        ('draft', '草稿'),
        ('active', '启用'),
        ('inactive', '停用'),
    ]

    name = models.CharField('表单名称', max_length=100)
    form_code = models.CharField('表单标识', max_length=50, unique=True)
    form_type = models.CharField('表单类型', max_length=20, choices=TYPE_CHOICES, default='custom')
    description = models.TextField('表单描述', blank=True, default='')
    fields = models.JSONField('字段配置', default=list, blank=True, help_text='表单字段的JSON配置')
    status = models.CharField('状态', max_length=20, choices=STATUS_CHOICES, default='draft')
    submit_count = models.IntegerField('提交次数', default=0)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = '自定义表单'
        verbose_name_plural = verbose_name

    def __str__(self):
        return f'{self.name} ({self.form_code})'


class FormInputData(models.Model):
    """表单提交数据"""
    form = models.ForeignKey(FormInput, on_delete=models.CASCADE, related_name='submissions', verbose_name='所属表单')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, verbose_name='提交用户')
    data = models.JSONField('表单数据', default=dict, blank=True)
    ip_address = models.CharField('IP地址', max_length=50, blank=True, default='')
    created_at = models.DateTimeField('提交时间', auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = '表单提交'
        verbose_name_plural = verbose_name

    def __str__(self):
        return f'{self.form.name} - 提交 #{self.id}'
