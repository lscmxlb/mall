"""
API Management Services
- System health monitoring
- API monitoring and statistics
- Maintenance task execution
"""

import psutil
import time
import logging
from datetime import datetime, timedelta
from django.db import connection
from django.core.mail import send_mail
from django.conf import settings
from .models import SystemHealth, APIMonitoring, MaintenanceTask

logger = logging.getLogger(__name__)

class SystemHealthService:
    """System health monitoring service"""
    
    @staticmethod
    def check_system_health():
        """Check system health metrics"""
        try:
            # CPU usage
            cpu_percent = psutil.cpu_percent(interval=1)
            
            # Memory usage
            memory = psutil.virtual_memory()
            memory_percent = memory.percent
            
            # Disk usage
            disk = psutil.disk_usage('/')
            disk_percent = (disk.used / disk.total) * 100
            
            # Database connection
            db_status = True
            db_response_time = 0
            try:
                start_time = time.time()
                with connection.cursor() as cursor:
                    cursor.execute("SELECT 1")
                db_response_time = (time.time() - start_time) * 1000  # ms
            except Exception as e:
                logger.error(f"Database connection failed: {e}")
                db_status = False
                db_response_time = -1
            
            # Create system health record
            health = SystemHealth.objects.create(
                cpu_usage=cpu_percent,
                memory_usage=memory_percent,
                disk_usage=disk_percent,
                database_status=db_status,
                database_response_time=db_response_time,
                status='healthy' if all([
                    cpu_percent < 80,
                    memory_percent < 85,
                    disk_percent < 90,
                    db_status
                ]) else 'warning'
            )
            
            return health
            
        except Exception as e:
            logger.error(f"Error checking system health: {e}")
            return None
    
    @staticmethod
    def get_health_history(hours=24):
        """Get system health history for the last N hours"""
        since = datetime.now() - timedelta(hours=hours)
        return SystemHealth.objects.filter(
            created_at__gte=since
        ).order_by('-created_at')


class APIMonitoringService:
    """API monitoring and statistics service"""
    
    @staticmethod
    def log_api_call(endpoint_id, user_id=None, response_time=None, 
                     status_code=None, error_message=None):
        """Log an API call"""
        try:
            monitoring = APIMonitoring.objects.create(
                endpoint_id=endpoint_id,
                user_id=user_id,
                response_time=response_time,
                status_code=status_code,
                error_message=error_message,
                success=status_code and 200 <= status_code < 400
            )
            return monitoring
        except Exception as e:
            logger.error(f"Error logging API call: {e}")
            return None
    
    @staticmethod
    def get_api_statistics(endpoint_id=None, hours=24):
        """Get API statistics for the last N hours"""
        since = datetime.now() - timedelta(hours=hours)
        queryset = APIMonitoring.objects.filter(created_at__gte=since)
        
        if endpoint_id:
            queryset = queryset.filter(endpoint_id=endpoint_id)
        
        total_calls = queryset.count()
        successful_calls = queryset.filter(success=True).count()
        failed_calls = total_calls - successful_calls
        
        avg_response_time = queryset.exclude(response_time__isnull=True).aggregate(
            avg_time=models.Avg('response_time')
        )['avg_time'] or 0
        
        return {
            'total_calls': total_calls,
            'successful_calls': successful_calls,
            'failed_calls': failed_calls,
            'success_rate': (successful_calls / total_calls * 100) if total_calls > 0 else 0,
            'avg_response_time': avg_response_time
        }


class MaintenanceTaskService:
    """Maintenance task execution service"""
    
    @staticmethod
    def execute_maintenance_task(task_id):
        """Execute a maintenance task"""
        try:
            task = MaintenanceTask.objects.get(id=task_id)
            if task.status != 'pending':
                return False
            
            task.status = 'running'
            task.started_at = datetime.now()
            task.save()
            
            # Execute the task based on type
            success = False
            error_message = None
            
            try:
                if task.task_type == 'cleanup':
                    success = MaintenanceTaskService._execute_cleanup(task.parameters)
                elif task.task_type == 'backup':
                    success = MaintenanceTaskService._execute_backup(task.parameters)
                elif task.task_type == 'optimize':
                    success = MaintenanceTaskService._execute_optimize(task.parameters)
                elif task.task_type == 'health_check':
                    success = MaintenanceTaskService._execute_health_check(task.parameters)
                else:
                    error_message = f"Unknown task type: {task.task_type}"
                
            except Exception as e:
                error_message = str(e)
                success = False
            
            # Update task status
            task.status = 'completed' if success else 'failed'
            task.completed_at = datetime.now()
            task.error_message = error_message
            task.save()
            
            # Send notification if task failed
            if not success:
                MaintenanceTaskService._send_failure_notification(task)
            
            return success
            
        except MaintenanceTask.DoesNotExist:
            logger.error(f"Maintenance task {task_id} not found")
            return False
        except Exception as e:
            logger.error(f"Error executing maintenance task {task_id}: {e}")
            return False
    
    @staticmethod
    def _execute_cleanup(parameters):
        """Execute cleanup task"""
        # This would be implemented based on specific cleanup requirements
        # For now, just simulate success
        return True
    
    @staticmethod
    def _execute_backup(parameters):
        """Execute backup task"""
        # This would be implemented based on specific backup requirements
        # For now, just simulate success
        return True
    
    @staticmethod
    def _execute_optimize(parameters):
        """Execute optimization task"""
        # This would be implemented based on specific optimization requirements
        # For now, just simulate success
        return True
    
    @staticmethod
    def _execute_health_check(parameters):
        """Execute health check task"""
        health = SystemHealthService.check_system_health()
        return health is not None
    
    @staticmethod
    def _send_failure_notification(task):
        """Send notification for failed maintenance task"""
        try:
            if hasattr(settings, 'MAINTENANCE_NOTIFICATION_EMAIL'):
                send_mail(
                    subject=f'Maintenance Task Failed: {task.name}',
                    message=f'Task {task.name} (ID: {task.id}) failed with error: {task.error_message}',
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[settings.MAINTENANCE_NOTIFICATION_EMAIL],
                    fail_silently=True
                )
        except Exception as e:
            logger.error(f"Error sending maintenance failure notification: {e}")


# Utility functions for integration with other modules
def integrate_with_audit(action, user_id, details=None):
    """Integrate with audit module for API call auditing"""
    try:
        from audit.models import AuditLog
        AuditLog.objects.create(
            action=action,
            user_id=user_id,
            details=details or {}
        )
    except Exception as e:
        logger.error(f"Error integrating with audit module: {e}")


def integrate_with_workflow(task_type, parameters, requester_id):
    """Integrate with workflow module for maintenance task approval"""
    try:
        from workflow.models import Workflow
        workflow = Workflow.objects.create(
            workflow_type='maintenance_approval',
            status='pending',
            requester_id=requester_id,
            data={
                'task_type': task_type,
                'parameters': parameters
            }
        )
        return workflow.id
    except Exception as e:
        logger.error(f"Error integrating with workflow module: {e}")
        return None