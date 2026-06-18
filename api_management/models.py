from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from django.core.validators import MinValueValidator, MaxValueValidator
from audit.models import OperationLog as AuditLog
from workflow.models import ApprovalFlow as Workflow
import json


class APISpec(models.Model):
    """API规范模型 - 存储API的OpenAPI/Swagger规范"""
    name = models.CharField(max_length=200, unique=True, help_text="API规范名称")
    version = models.CharField(max_length=50, help_text="API版本号")
    description = models.TextField(blank=True, help_text="API描述")
    spec_data = models.JSONField(help_text="OpenAPI/Swagger规范JSON数据")
    is_active = models.BooleanField(default=True, help_text="是否激活")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='api_specs')
    
    class Meta:
        verbose_name = "API规范"
        verbose_name_plural = "API规范"
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.name} v{self.version}"


class APIEndpoint(models.Model):
    """API端点模型 - 存储具体的API端点信息"""
    METHOD_CHOICES = [
        ('GET', 'GET'),
        ('POST', 'POST'),
        ('PUT', 'PUT'),
        ('PATCH', 'PATCH'),
        ('DELETE', 'DELETE'),
        ('HEAD', 'HEAD'),
        ('OPTIONS', 'OPTIONS'),
    ]
    
    name = models.CharField(max_length=200, help_text="端点名称")
    path = models.CharField(max_length=500, help_text="API路径")
    method = models.CharField(max_length=10, choices=METHOD_CHOICES, help_text="HTTP方法")
    api_spec = models.ForeignKey(APISpec, on_delete=models.CASCADE, related_name='endpoints')
    description = models.TextField(blank=True, help_text="端点描述")
    is_public = models.BooleanField(default=False, help_text="是否公开访问")
    requires_authentication = models.BooleanField(default=True, help_text="是否需要认证")
    rate_limit = models.IntegerField(
        default=1000,
        validators=[MinValueValidator(1), MaxValueValidator(10000)],
        help_text="每小时调用次数限制"
    )
    timeout = models.IntegerField(
        default=30,
        validators=[MinValueValidator(1), MaxValueValidator(300)],
        help_text="超时时间（秒）"
    )
    is_active = models.BooleanField(default=True, help_text="是否激活")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='api_endpoints')
    
    class Meta:
        verbose_name = "API端点"
        verbose_name_plural = "API端点"
        unique_together = ['path', 'method', 'api_spec']
        ordering = ['path', 'method']
    
    def __str__(self):
        return f"{self.method} {self.path}"


class APIMonitoring(models.Model):
    """API监控模型 - 记录API调用的监控数据"""
    endpoint = models.ForeignKey(APIEndpoint, on_delete=models.CASCADE, related_name='monitoring_records')
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='api_calls')
    ip_address = models.GenericIPAddressField(null=True, blank=True, help_text="客户端IP地址")
    user_agent = models.TextField(blank=True, help_text="用户代理")
    response_time = models.FloatField(help_text="响应时间（毫秒）")
    status_code = models.IntegerField(help_text="HTTP状态码")
    request_size = models.IntegerField(default=0, help_text="请求大小（字节）")
    response_size = models.IntegerField(default=0, help_text="响应大小（字节）")
    success = models.BooleanField(default=True, help_text="是否成功")
    error_message = models.TextField(blank=True, help_text="错误信息")
    timestamp = models.DateTimeField(default=timezone.now, help_text="调用时间")
    correlation_id = models.CharField(max_length=100, blank=True, help_text="关联ID，用于跟踪请求链")
    
    class Meta:
        verbose_name = "API监控记录"
        verbose_name_plural = "API监控记录"
        indexes = [
            models.Index(fields=['timestamp']),
            models.Index(fields=['endpoint', 'timestamp']),
            models.Index(fields=['user', 'timestamp']),
            models.Index(fields=['status_code']),
        ]
        ordering = ['-timestamp']
    
    def __str__(self):
        return f"{self.endpoint} - {self.status_code} - {self.timestamp}"


class SystemHealth(models.Model):
    """系统健康检查模型 - 记录系统健康状态"""
    HEALTH_STATUS_CHOICES = [
        ('healthy', '健康'),
        ('warning', '警告'),
        ('critical', '严重'),
        ('unknown', '未知'),
    ]
    
    component = models.CharField(max_length=100, help_text="组件名称")
    status = models.CharField(max_length=20, choices=HEALTH_STATUS_CHOICES, default='unknown')
    cpu_usage = models.FloatField(null=True, blank=True, help_text="CPU使用率（百分比）")
    memory_usage = models.FloatField(null=True, blank=True, help_text="内存使用率（百分比）")
    disk_usage = models.FloatField(null=True, blank=True, help_text="磁盘使用率（百分比）")
    database_connections = models.IntegerField(null=True, blank=True, help_text="数据库连接数")
    response_time = models.FloatField(null=True, blank=True, help_text="系统响应时间（毫秒）")
    uptime = models.BigIntegerField(null=True, blank=True, help_text="运行时间（秒）")
    details = models.JSONField(default=dict, blank=True, help_text="详细健康信息")
    checked_at = models.DateTimeField(default=timezone.now, help_text="检查时间")
    
    class Meta:
        verbose_name = "系统健康状态"
        verbose_name_plural = "系统健康状态"
        indexes = [
            models.Index(fields=['component', 'checked_at']),
            models.Index(fields=['status', 'checked_at']),
        ]
        ordering = ['-checked_at']
    
    def __str__(self):
        return f"{self.component} - {self.status} - {self.checked_at}"


class MaintenanceTask(models.Model):
    """维护任务模型 - 管理系统维护任务"""
    TASK_TYPE_CHOICES = [
        ('cleanup', '清理'),
        ('backup', '备份'),
        ('optimize', '优化'),
        ('update', '更新'),
        ('repair', '修复'),
        ('custom', '自定义'),
    ]
    
    STATUS_CHOICES = [
        ('pending', '待处理'),
        ('approved', '已批准'),
        ('running', '运行中'),
        ('completed', '已完成'),
        ('failed', '失败'),
        ('cancelled', '已取消'),
    ]
    
    name = models.CharField(max_length=200, help_text="任务名称")
    task_type = models.CharField(max_length=20, choices=TASK_TYPE_CHOICES, help_text="任务类型")
    description = models.TextField(blank=True, help_text="任务描述")
    schedule_time = models.DateTimeField(null=True, blank=True, help_text="计划执行时间")
    execute_immediately = models.BooleanField(default=False, help_text="立即执行")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    parameters = models.JSONField(default=dict, blank=True, help_text="任务参数")
    result = models.JSONField(default=dict, blank=True, help_text="执行结果")
    started_at = models.DateTimeField(null=True, blank=True, help_text="开始时间")
    completed_at = models.DateTimeField(null=True, blank=True, help_text="完成时间")
    duration = models.FloatField(null=True, blank=True, help_text="执行时间（秒）")
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='maintenance_tasks')
    workflow = models.ForeignKey(Workflow, on_delete=models.SET_NULL, null=True, blank=True, related_name='maintenance_tasks')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = "维护任务"
        verbose_name_plural = "维护任务"
        indexes = [
            models.Index(fields=['status', 'schedule_time']),
            models.Index(fields=['task_type', 'created_at']),
            models.Index(fields=['created_by', 'created_at']),
        ]
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.name} ({self.task_type}) - {self.status}"
    
    def is_scheduled(self):
        """检查任务是否已计划"""
        return self.schedule_time is not None and not self.execute_immediately
    
    def should_execute_now(self):
        """检查任务是否应该立即执行"""
        if self.execute_immediately and self.status == 'pending':
            return True
        if self.schedule_time and self.schedule_time <= timezone.now() and self.status == 'approved':
            return True
        return False