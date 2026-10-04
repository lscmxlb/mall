from django.db.models.signals import post_save, pre_delete
from django.dispatch import receiver
from django.contrib.contenttypes.models import ContentType
from .models import ScheduledTask, TaskExecutionLog
from audit.models import OperationLog
from django.utils import timezone

@receiver(post_save, sender=ScheduledTask)
def create_task_log(sender, instance, created, **kwargs):
    """创建或更新定时任务时生成操作日志"""
    if created:
        # 记录创建定时任务
        OperationLog.objects.create(
            user=instance.created_by,
            action='CREATE',
            content_type=ContentType.objects.get_for_model(instance),
            object_id=instance.id,
            description=f'创建定时任务: {instance.get_name_display()}',
            category='system',
            level='INFO',
            changes={
                'name': instance.name,
                'description': instance.description,
                'cron_expression': instance.cron_expression,
                'status': instance.status
            }
        )
    else:
        # 记录更新定时任务
        OperationLog.objects.create(
            user=instance.created_by,
            action='UPDATE',
            content_type=ContentType.objects.get_for_model(instance),
            object_id=instance.id,
            description=f'更新定时任务: {instance.get_name_display()}',
            category='system',
            level='INFO',
            changes={
                'name': instance.name,
                'description': instance.description,
                'cron_expression': instance.cron_expression,
                'status': instance.status
            }
        )

@receiver(pre_delete, sender=ScheduledTask)
def delete_task_log(sender, instance, **kwargs):
    """删除定时任务时生成操作日志"""
    OperationLog.objects.create(
        user=instance.created_by,
        action='DELETE',
        content_type=ContentType.objects.get_for_model(instance),
        object_id=instance.id,
        description=f'删除定时任务: {instance.get_name_display()}',
        category='system',
        level='WARNING',
        changes={
            'name': instance.name,
            'description': instance.description,
            'cron_expression': instance.cron_expression,
            'status': instance.status
        }
    )