"""
Signals for data visualization app to integrate with audit logging.
"""
from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from django.contrib.auth.models import User
from .models import Dashboard, ChartConfig, DataMetric, MetricDataPoint, VisualizationRule
from audit.models import OperationLog

@receiver(post_save, sender=Dashboard)
def log_dashboard_operations(sender, instance, created, **kwargs):
    """Log dashboard creation and updates"""
    action = 'CREATE' if created else 'UPDATE'
    description = f"{'Created' if created else 'Updated'} dashboard: {instance.name}"
    
    try:
        OperationLog.objects.create(
            user=instance.owner,
            action=action,
            description=description,
            category='data_op'
        )
    except Exception as e:
        # Don't break main functionality if logging fails
        pass

@receiver(post_delete, sender=Dashboard)
def log_dashboard_deletion(sender, instance, **kwargs):
    """Log dashboard deletion"""
    try:
        OperationLog.objects.create(
            user=instance.owner,
            action='DELETE',
            description=f"Deleted dashboard: {instance.name}",
            category='data_op'
        )
    except Exception as e:
        # Don't break main functionality if logging fails
        pass

@receiver(post_save, sender=ChartConfig)
def log_chart_config_operations(sender, instance, created, **kwargs):
    """Log chart configuration creation and updates"""
    action = 'CREATE' if created else 'UPDATE'
    description = f"{'Created' if created else 'Updated'} chart config: {instance.name} in dashboard {instance.dashboard.name}"
    
    try:
        OperationLog.objects.create(
            user=instance.dashboard.owner,
            action=action,
            description=description,
            category='data_op'
        )
    except Exception as e:
        # Don't break main functionality if logging fails
        pass

@receiver(post_delete, sender=ChartConfig)
def log_chart_config_deletion(sender, instance, **kwargs):
    """Log chart configuration deletion"""
    try:
        OperationLog.objects.create(
            user=instance.dashboard.owner,
            action='DELETE',
            description=f"Deleted chart config: {instance.name} from dashboard {instance.dashboard.name}",
            category='data_op'
        )
    except Exception as e:
        # Don't break main functionality if logging fails
        pass

@receiver(post_save, sender=DataMetric)
def log_data_metric_operations(sender, instance, created, **kwargs):
    """Log data metric creation and updates"""
    action = 'CREATE' if created else 'UPDATE'
    description = f"{'Created' if created else 'Updated'} data metric: {instance.name}"
    
    try:
        # Try to get the user from the request context if available
        from audit.middleware import get_current_request
        request = get_current_request()
        user = request.user if request and hasattr(request, 'user') and request.user.is_authenticated else None
        
        OperationLog.objects.create(
            user=user,
            action=action,
            description=description,
            category='data_op'
        )
    except Exception as e:
        # Don't break main functionality if logging fails
        pass

@receiver(post_delete, sender=DataMetric)
def log_data_metric_deletion(sender, instance, **kwargs):
    """Log data metric deletion"""
    try:
        from audit.middleware import get_current_request
        request = get_current_request()
        user = request.user if request and hasattr(request, 'user') and request.user.is_authenticated else None
        
        OperationLog.objects.create(
            user=user,
            action='DELETE',
            description=f"Deleted data metric: {instance.name}",
            category='data_op'
        )
    except Exception as e:
        # Don't break main functionality if logging fails
        pass

@receiver(post_save, sender=VisualizationRule)
def log_visualization_rule_operations(sender, instance, created, **kwargs):
    """Log visualization rule creation and updates"""
    action = 'CREATE' if created else 'UPDATE'
    description = f"{'Created' if created else 'Updated'} visualization rule: {instance.name}"
    
    try:
        OperationLog.objects.create(
            user=instance.owner,
            action=action,
            description=description,
            category='data_op'
        )
    except Exception as e:
        # Don't break main functionality if logging fails
        pass

@receiver(post_delete, sender=VisualizationRule)
def log_visualization_rule_deletion(sender, instance, **kwargs):
    """Log visualization rule deletion"""
    try:
        OperationLog.objects.create(
            user=instance.owner,
            action='DELETE',
            description=f"Deleted visualization rule: {instance.name}",
            category='data_op'
        )
    except Exception as e:
        # Don't break main functionality if logging fails
        pass