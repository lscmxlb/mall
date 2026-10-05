"""商品保存 → 自动维护商城 listing（D11「发布即可见」的落点）。

覆盖 ORM/API/admin 全部 Product.save() 路径（含 bulk 场景外的单对象保存）；
queryset.update() 不触发信号，见 util 任务说明。数据迁移中信号不触发，
seed 迁移先于 products.0009 删字段执行，历史数据安全。
"""
from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver
from django.utils import timezone

from products.models import Product

from .services import ensure_mall_listing


@receiver(pre_save, sender=Product)
def _capture_previous_status(sender, instance, **kwargs):
    if instance.pk:
        instance._previous_status = (
            Product.objects.filter(pk=instance.pk).values_list('status', flat=True).first()
        )
    else:
        instance._previous_status = None


@receiver(post_save, sender=Product)
def _sync_mall_listing(sender, instance, created, **kwargs):
    listing = ensure_mall_listing(instance)
    previous = getattr(instance, '_previous_status', None)
    if (
        instance.status == 'published'
        and previous not in (None, 'published')
        and listing.status != 'on_sale'
    ):
        listing.status = 'on_sale'
        listing.on_sale_at = timezone.now()
        listing.save(update_fields=['status', 'on_sale_at', 'updated_at'])
