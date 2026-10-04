"""统一编号服务（D20）：事务内取号防重。"""
from django.db import transaction
from django.utils import timezone

from .models import NumberRule


class NumberRuleError(Exception):
    """取号失败（规则缺失或停用）。"""


def next_number(biz_type, now=None):
    """取下一个单号。例：SO202610050001 / SKU000001。

    行锁（select_for_update）保证并发取号不重；调用方无需再包事务。
    """
    with transaction.atomic():
        try:
            rule = NumberRule.objects.select_for_update().get(biz_type=biz_type)
        except NumberRule.DoesNotExist:
            raise NumberRuleError(f'编号规则不存在：{biz_type}')
        if not rule.is_active:
            raise NumberRuleError(f'编号规则已停用：{biz_type}')

        rule.seq += 1
        rule.save(update_fields=['seq', 'updated_at'])

        date_part = ''
        if rule.date_pattern:
            date_part = timezone.localtime(now or timezone.now()).strftime(rule.date_pattern)
        return f'{rule.prefix}{date_part}{str(rule.seq).zfill(rule.seq_length)}'
