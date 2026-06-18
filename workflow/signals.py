"""
Signals for workflow app to integrate with audit logging.
"""
from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from django.contrib.contenttypes.models import ContentType
from audit.models import OperationLog
from .models import ApprovalFlow, ApprovalNode, ApprovalRecord, ApprovalLog

@receiver(post_save, sender=ApprovalFlow)
def log_approval_flow_save(sender, instance, created, **kwargs):
    """Log approval flow creation and updates"""
    action = 'CREATE' if created else 'UPDATE'
    description = f"{'Created' if created else 'Updated'} approval flow: {instance.name}"
    
    OperationLog.objects.create(
        user=instance.created_by,
        action=action,
        description=description,
        content_type=ContentType.objects.get_for_model(ApprovalFlow),
        object_id=instance.id,
        category='workflow',
        level='AUDIT'
    )

@receiver(post_delete, sender=ApprovalFlow)
def log_approval_flow_delete(sender, instance, **kwargs):
    """Log approval flow deletion"""
    OperationLog.objects.create(
        user=getattr(instance, 'created_by', None),
        action='DELETE',
        description=f"Deleted approval flow: {instance.name}",
        content_type=ContentType.objects.get_for_model(ApprovalFlow),
        object_id=instance.id,
        category='workflow',
        level='AUDIT'
    )

@receiver(post_save, sender=ApprovalNode)
def log_approval_node_save(sender, instance, created, **kwargs):
    """Log approval node creation and updates"""
    action = 'CREATE' if created else 'UPDATE'
    description = f"{'Created' if created else 'Updated'} approval node: {instance.name} in flow {instance.flow.name}"
    
    OperationLog.objects.create(
        user=instance.flow.created_by,
        action=action,
        description=description,
        content_type=ContentType.objects.get_for_model(ApprovalNode),
        object_id=instance.id,
        category='workflow',
        level='AUDIT'
    )

@receiver(post_delete, sender=ApprovalNode)
def log_approval_node_delete(sender, instance, **kwargs):
    """Log approval node deletion"""
    OperationLog.objects.create(
        user=getattr(instance.flow, 'created_by', None),
        action='DELETE',
        description=f"Deleted approval node: {instance.name} from flow {instance.flow.name}",
        content_type=ContentType.objects.get_for_model(ApprovalNode),
        object_id=instance.id,
        category='workflow',
        level='AUDIT'
    )

@receiver(post_save, sender=ApprovalRecord)
def log_approval_record_save(sender, instance, created, **kwargs):
    """Log approval record creation and updates"""
    action = 'CREATE' if created else 'UPDATE'
    description = f"{'Created' if created else 'Updated'} approval record for {instance.content_object}"
    
    OperationLog.objects.create(
        user=instance.created_by,
        action=action,
        description=description,
        content_type=ContentType.objects.get_for_model(ApprovalRecord),
        object_id=instance.id,
        category='workflow',
        level='AUDIT'
    )

@receiver(post_delete, sender=ApprovalRecord)
def log_approval_record_delete(sender, instance, **kwargs):
    """Log approval record deletion"""
    OperationLog.objects.create(
        user=getattr(instance, 'created_by', None),
        action='DELETE',
        description=f"Deleted approval record for {instance.content_object}",
        content_type=ContentType.objects.get_for_model(ApprovalRecord),
        object_id=instance.id,
        category='workflow',
        level='AUDIT'
    )

@receiver(post_save, sender=ApprovalLog)
def log_approval_log_save(sender, instance, created, **kwargs):
    """Log approval log entries"""
    if created:
        OperationLog.objects.create(
            user=instance.user,
            action=instance.action.upper(),
            description=f"Approval action: {instance.get_action_display()} - {instance.comment}",
            content_type=ContentType.objects.get_for_model(ApprovalLog),
            object_id=instance.id,
            category='workflow',
            level='AUDIT'
        )