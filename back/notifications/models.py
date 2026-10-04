from django.db import models


class SMSLog(models.Model):
    """短信发送日志"""
    STATUS_CHOICES = [
        ('pending', '待发送'),
        ('success', '发送成功'),
        ('failed', '发送失败'),
    ]

    TEMPLATE_CHOICES = [
        ('verify_code', '验证码'),
        ('order_notify', '订单通知'),
        ('aftersale_notify', '售后通知'),
        ('marketing', '营销短信'),
        ('custom', '自定义'),
    ]

    phone = models.CharField(max_length=20, verbose_name='手机号')
    template = models.CharField(max_length=20, choices=TEMPLATE_CHOICES, default='custom', verbose_name='模板类型')
    content = models.TextField(verbose_name='短信内容')
    params = models.JSONField(default=dict, blank=True, verbose_name='模板参数')
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='pending', verbose_name='发送状态')
    provider = models.CharField(max_length=50, blank=True, verbose_name='服务商')
    provider_msg_id = models.CharField(max_length=100, blank=True, verbose_name='服务商消息ID')
    error_msg = models.TextField(blank=True, verbose_name='错误信息')
    sent_at = models.DateTimeField(null=True, blank=True, verbose_name='发送时间')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')

    class Meta:
        verbose_name = '短信日志'
        verbose_name_plural = '短信日志'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['phone', '-created_at']),
            models.Index(fields=['status', '-created_at']),
        ]

    def __str__(self):
        return f'短信 {self.phone} - {self.get_status_display()}'


class EmailLog(models.Model):
    """邮件发送日志"""
    STATUS_CHOICES = [
        ('pending', '待发送'),
        ('success', '发送成功'),
        ('failed', '发送失败'),
    ]

    to_email = models.EmailField(verbose_name='收件人邮箱')
    subject = models.CharField(max_length=200, verbose_name='邮件主题')
    content = models.TextField(verbose_name='邮件内容')
    html_content = models.TextField(blank=True, verbose_name='HTML内容')
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='pending', verbose_name='发送状态')
    provider = models.CharField(max_length=50, blank=True, verbose_name='服务商')
    error_msg = models.TextField(blank=True, verbose_name='错误信息')
    sent_at = models.DateTimeField(null=True, blank=True, verbose_name='发送时间')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')

    class Meta:
        verbose_name = '邮件日志'
        verbose_name_plural = '邮件日志'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['to_email', '-created_at']),
        ]

    def __str__(self):
        return f'邮件 {self.to_email} - {self.subject}'
