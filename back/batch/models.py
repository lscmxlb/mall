from django.db import models
from django.contrib.auth.models import User
from django.contrib.contenttypes.models import ContentType
from django.contrib.contenttypes.fields import GenericForeignKey
from django.utils import timezone
import uuid

class BatchOperation(models.Model):
    """
    批量操作记录模型
    """
    STATUS_CHOICES = [
        ('pending', '待处理'),
        ('processing', '处理中'),
        ('completed', '已完成'),
        ('failed', '失败'),
    ]
    
    OPERATION_TYPES = [
        ('delete', '删除'),
        ('enable', '启用'),
        ('disable', '禁用'),
        ('export', '导出'),
        ('import', '导入'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, verbose_name='操作用户')
    operation_type = models.CharField(max_length=20, choices=OPERATION_TYPES, verbose_name='操作类型')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', verbose_name='状态')
    total_items = models.PositiveIntegerField(default=0, verbose_name='总项目数')
    processed_items = models.PositiveIntegerField(default=0, verbose_name='已处理项目数')
    failed_items = models.PositiveIntegerField(default=0, verbose_name='失败项目数')
    description = models.TextField(verbose_name='描述')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    completed_at = models.DateTimeField(null=True, blank=True, verbose_name='完成时间')
    
    class Meta:
        verbose_name = '批量操作'
        verbose_name_plural = '批量操作'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', '-created_at']),
            models.Index(fields=['status', '-created_at']),
            models.Index(fields=['operation_type', 'status']),
        ]
    
    def __str__(self):
        return f'{self.get_operation_type_display()} - {self.user.username}'

class BatchOperationItem(models.Model):
    """
    批量操作项目模型
    """
    batch_operation = models.ForeignKey(BatchOperation, on_delete=models.CASCADE, verbose_name='批量操作')
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE, verbose_name='内容类型')
    object_id = models.PositiveIntegerField(verbose_name='对象ID')
    content_object = GenericForeignKey('content_type', 'object_id')
    status = models.CharField(
        max_length=20,
        choices=[
            ('pending', '待处理'),
            ('success', '成功'),
            ('failed', '失败'),
        ],
        default='pending',
        verbose_name='状态'
    )
    error_message = models.TextField(blank=True, verbose_name='错误信息')
    processed_at = models.DateTimeField(null=True, blank=True, verbose_name='处理时间')
    
    class Meta:
        verbose_name = '批量操作项目'
        verbose_name_plural = '批量操作项目'
        unique_together = ['batch_operation', 'content_type', 'object_id']
        indexes = [
            models.Index(fields=['batch_operation', 'status']),
        ]
    
    def __str__(self):
        return f'{self.batch_operation} - {self.content_object}'


class SystemConfig(models.Model):
    """
    系统配置模型
    """
    key = models.CharField(max_length=100, unique=True, verbose_name='配置键')
    value = models.JSONField(verbose_name='配置值')
    description = models.TextField(blank=True, verbose_name='描述')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    
    class Meta:
        verbose_name = '系统配置'
        verbose_name_plural = '系统配置'
        ordering = ['key']
    
    def __str__(self):
        return self.key

class CacheEntry(models.Model):
    """
    缓存条目模型
    """
    key = models.CharField(max_length=255, unique=True, verbose_name='缓存键')
    value = models.JSONField(verbose_name='缓存值')
    expires_at = models.DateTimeField(null=True, blank=True, verbose_name='过期时间')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    
    class Meta:
        verbose_name = '缓存条目'
        verbose_name_plural = '缓存条目'
        ordering = ['-created_at']
    
    def __str__(self):
        return self.key
    
    def is_expired(self):
        if self.expires_at:
            return timezone.now() > self.expires_at
        return False
    
    def delete_if_expired(self):
        if self.is_expired():
            self.delete()


class Config(models.Model):
    """全局KV配置"""
    GROUP_CHOICES = [
        ('site', '站点配置'),
        ('payment', '支付配置'),
        ('notification', '通知配置'),
        ('sms', '短信配置'),
        ('integral', '积分配置'),
        ('shipping', '配送配置'),
        ('other', '其他'),
    ]

    key = models.CharField(max_length=100, unique=True, verbose_name='配置键')
    group = models.CharField(max_length=20, choices=GROUP_CHOICES, default='other', verbose_name='配置分组')
    value = models.TextField(verbose_name='配置值')
    value_type = models.CharField(
        max_length=20, default='string',
        choices=[('string', '字符串'), ('number', '数字'), ('json', 'JSON'), ('bool', '布尔值')],
        verbose_name='值类型'
    )
    description = models.TextField(blank=True, verbose_name='描述')
    is_public = models.BooleanField(default=False, verbose_name='是否公开（前端可访问）')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '全局配置'
        verbose_name_plural = '全局配置'
        ordering = ['group', 'key']
        indexes = [
            models.Index(fields=['group', 'is_public']),
        ]

    def __str__(self):
        return f'{self.key} = {self.value[:50]}'