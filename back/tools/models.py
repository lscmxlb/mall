from django.db import models
from django.contrib.auth.models import User
from django.urls import reverse
from django.utils import timezone
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType

class ScheduledTask(models.Model):
    """定时任务定义"""
    STATUS_CHOICES = [
        ('active', '启用'),
        ('inactive', '禁用'),
        ('failed', '失败'),
        ('completed', '已完成'),
    ]
    
    NAME_CHOICES = [
        ('backup_db', '数据库备份'),
        ('clean_logs', '清理旧日志'),
        ('send_daily_report', '发送日报'),
        ('check_system_health', '系统健康检查'),
        ('sync_data', '数据同步'),
        ('generate_reports', '生成报表'),
    ]
    
    name = models.CharField(
        max_length=50, 
        choices=NAME_CHOICES,
        verbose_name='任务名称'
    )
    description = models.TextField(blank=True, verbose_name='描述')
    status = models.CharField(
        max_length=20, 
        choices=STATUS_CHOICES,
        default='active',
        verbose_name='状态'
    )
    cron_expression = models.CharField(
        max_length=100,
        verbose_name='Cron表达式',
        help_text='例如: "0 2 * * *" 表示每天凌晨2点执行'
    )
    celery_task = models.CharField(
        max_length=200,
        blank=True,
        default='',
        verbose_name='Celery 任务路径',
        help_text='如 scheduling.tasks.workflow_expire_timeouts；留空则「立即执行」拒绝提交'
    )
    last_run = models.DateTimeField(null=True, blank=True, verbose_name='最后执行时间')
    next_run = models.DateTimeField(null=True, blank=True, verbose_name='下次执行时间')
    created_by = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL,
        null=True,
        related_name='scheduled_tasks_created',
        verbose_name='创建人'
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    
    class Meta:
        verbose_name = '定时任务'
        verbose_name_plural = '定时任务'
        ordering = ['-created_at']
    
    def __str__(self):
        return f'{self.get_name_display()} - {self.get_status_display()}'

class TaskExecutionLog(models.Model):
    """任务执行日志"""
    task = models.ForeignKey(
        ScheduledTask, 
        on_delete=models.CASCADE,
        verbose_name='任务'
    )
    status = models.CharField(
        max_length=20,
        choices=[
            ('started', '开始'),
            ('success', '成功'),
            ('failed', '失败'),
            ('timeout', '超时'),
        ],
        verbose_name='状态'
    )
    start_time = models.DateTimeField(verbose_name='开始时间')
    end_time = models.DateTimeField(null=True, blank=True, verbose_name='结束时间')
    duration_seconds = models.FloatField(null=True, blank=True, verbose_name='持续时间(秒)')
    output = models.TextField(blank=True, verbose_name='输出日志')
    error_message = models.TextField(blank=True, verbose_name='错误信息')
    
    class Meta:
        verbose_name = '任务执行日志'
        verbose_name_plural = '任务执行日志'
        ordering = ['-start_time']
    
    def __str__(self):
        return f'{self.task} - {self.get_status_display()}'

class WorkerStatus(models.Model):
    """Celery Worker状态"""
    hostname = models.CharField(max_length=100, verbose_name='主机名')
    status = models.CharField(
        max_length=20,
        choices=[
            ('online', '在线'),
            ('offline', '离线'),
            ('busy', '忙碌'),
            ('idle', '空闲'),
        ],
        verbose_name='状态'
    )
    active_tasks = models.PositiveIntegerField(default=0, verbose_name='活跃任务数')
    total_tasks = models.PositiveIntegerField(default=0, verbose_name='总任务数')
    last_heartbeat = models.DateTimeField(verbose_name='最后心跳时间')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    
    class Meta:
        verbose_name = 'Worker状态'
        verbose_name_plural = 'Worker状态'
        unique_together = ['hostname']
    
    def __str__(self):
        return f'{self.hostname} - {self.get_status_display()}'