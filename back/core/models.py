from django.db import models


class NumberRule(models.Model):
    """统一编号规则（D20）。业务模块禁止自拼编号，一律经 core.services.next_number 取号。"""

    biz_type = models.CharField(max_length=50, unique=True, verbose_name='业务类型')
    name = models.CharField(max_length=100, verbose_name='名称')
    prefix = models.CharField(max_length=20, default='', blank=True, verbose_name='前缀')
    date_pattern = models.CharField(
        max_length=20, blank=True, default='',
        verbose_name='日期段格式', help_text='如 %Y%m%d；留空则单号不含日期段',
    )
    seq_length = models.PositiveSmallIntegerField(default=4, verbose_name='流水号位数')
    seq = models.PositiveIntegerField(default=0, verbose_name='当前流水号')
    is_active = models.BooleanField(default=True, verbose_name='是否启用')
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '编号规则'
        verbose_name_plural = '编号规则'
        ordering = ['biz_type']

    def __str__(self):
        return f'{self.name}（{self.biz_type}）'
