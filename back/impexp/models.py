"""数据导入导出（M4-14，对标 Compiere impexp/ImpFormat）。

ImportFormat 以「目标字段 → 源列（表头或 1 基序号）」声明映射，
CSV/Excel 任意文件按格式落往来单位/商品/期初库存；导入过程逐行留痕。
"""
from django.conf import settings
from django.db import models


class ImportFormat(models.Model):
    class Target(models.TextChoices):
        PARTNER = 'partner', '往来单位'
        PRODUCT = 'product', '商品'
        OPENING_STOCK = 'opening_stock', '期初库存'

    class FileType(models.TextChoices):
        CSV = 'csv', 'CSV'
        XLSX = 'xlsx', 'Excel (xlsx)'

    code = models.CharField(max_length=50, unique=True, verbose_name='格式编码')
    name = models.CharField(max_length=100, verbose_name='名称')
    target = models.CharField(max_length=20, choices=Target.choices, verbose_name='导入目标')
    file_type = models.CharField(
        max_length=10, choices=FileType.choices, default=FileType.CSV,
        verbose_name='文件类型',
    )
    delimiter = models.CharField(
        max_length=5, blank=True, default=',', verbose_name='CSV 分隔符',
    )
    has_header = models.BooleanField(default=True, verbose_name='首行为表头')
    mapping = models.JSONField(
        default=dict, blank=True,
        verbose_name='字段映射',
        help_text='{"目标字段": "源列名或1基序号"}；为空时按同名表头直接映射',
    )
    defaults = models.JSONField(
        default=dict, blank=True, verbose_name='默认值',
        help_text='源文件缺失时的兜底值，如 {"type": "customer"}',
    )
    description = models.CharField(
        max_length=300, blank=True, default='', verbose_name='说明')
    is_active = models.BooleanField(default=True, verbose_name='启用')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '导入格式'
        verbose_name_plural = '导入格式'
        ordering = ['code']

    def __str__(self):
        return f'{self.code} {self.name}'


class ImportRun(models.Model):
    class Status(models.TextChoices):
        RUNNING = 'running', '执行中'
        COMPLETED = 'completed', '已完成'
        FAILED = 'failed', '失败'

    format = models.ForeignKey(
        ImportFormat, on_delete=models.PROTECT, related_name='runs',
        verbose_name='导入格式',
    )
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.RUNNING,
        verbose_name='状态',
    )
    file_name = models.CharField(max_length=200, blank=True, default='', verbose_name='文件名')
    total_rows = models.PositiveIntegerField(default=0, verbose_name='总行数')
    success_rows = models.PositiveIntegerField(default=0, verbose_name='成功行数')
    failed_rows = models.PositiveIntegerField(default=0, verbose_name='失败行数')
    log = models.TextField(blank=True, default='', verbose_name='逐行日志')
    error = models.TextField(blank=True, default='', verbose_name='错误信息')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='import_runs', verbose_name='操作人',
    )
    started_at = models.DateTimeField(auto_now_add=True, verbose_name='开始时间')
    finished_at = models.DateTimeField(null=True, blank=True, verbose_name='结束时间')

    class Meta:
        verbose_name = '导入记录'
        verbose_name_plural = '导入记录'
        ordering = ['-id']

    def __str__(self):
        return f'{self.format.code} #{self.pk} {self.status}'
