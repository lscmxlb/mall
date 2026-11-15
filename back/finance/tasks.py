"""商城订单过账补偿（spec §5.4）：支付/退款时同步过账失败后按小时桶重试。"""
import logging
from celery import shared_task
from django.utils import timezone

from scheduling.tasks import TenantTask, task_run

logger = logging.getLogger(__name__)

PAID_STATUSES = ('confirmed', 'shipped', 'delivered')


@shared_task(bind=True, base=TenantTask)
def post_pending_orders(self, tenant_code='', period=''):
    """补偿已支付/已退款但缺少对应 Fact 的商城订单。"""
    from orders.models import Order
    from orders.posting import has_original, has_reversal, post_mall_order, reverse_mall_order

    bucket = period or timezone.now().strftime('%Y%m%d%H')
    summary = {'posted': 0, 'reversed': 0, 'failed': 0, 'skipped': 0}

    for order in Order.objects.filter(status__in=PAID_STATUSES).order_by('pk').iterator(chunk_size=200):
        if has_original(order):
            continue
        with task_run(
            self.name, tenant_code=tenant_code, biz_type='mall_order',
            biz_id=str(order.pk), period=bucket,
        ) as run:
            if run is None:
                summary['skipped'] += 1
                continue
            try:
                post_mall_order(order)
            except Exception as exc:
                logger.exception('商城订单补偿过账失败 %s', order.order_number)
                run.output = f'失败：{exc}'[:2000]
                summary['failed'] += 1
            else:
                run.output = '已过账'
                summary['posted'] += 1

    for order in Order.objects.filter(status='refunded').order_by('pk').iterator(chunk_size=200):
        if not has_original(order) or has_reversal(order):
            continue
        with task_run(
            self.name, tenant_code=tenant_code, biz_type='mall_order_refund',
            biz_id=str(order.pk), period=bucket,
        ) as run:
            if run is None:
                summary['skipped'] += 1
                continue
            try:
                reverse_mall_order(order)
            except Exception as exc:
                logger.exception('商城订单补偿冲销失败 %s', order.order_number)
                run.output = f'失败：{exc}'[:2000]
                summary['failed'] += 1
            else:
                run.output = '已冲销'
                summary['reversed'] += 1

    return summary
