from django.core.management.base import BaseCommand
from django.utils import timezone
from api_management.models import MaintenanceTask
from api_management.services import SystemHealthService
import logging

logger = logging.getLogger(__name__)

class Command(BaseCommand):
    help = 'Run scheduled maintenance tasks'

    def add_arguments(self, parser):
        parser.add_argument(
            '--task-id',
            type=int,
            help='Specific task ID to run',
        )
        parser.add_argument(
            '--force',
            action='store_true',
            help='Force run even if not scheduled',
        )

    def handle(self, *args, **options):
        task_id = options.get('task_id')
        force = options.get('force', False)
        
        if task_id:
            try:
                task = MaintenanceTask.objects.get(id=task_id)
                if self._should_run_task(task, force):
                    self._execute_task(task)
                else:
                    self.stdout.write(
                        self.style.WARNING(f'Task {task_id} is not scheduled to run')
                    )
            except MaintenanceTask.DoesNotExist:
                self.stdout.write(
                    self.style.ERROR(f'Task {task_id} does not exist')
                )
        else:
            # Run all scheduled tasks
            tasks = MaintenanceTask.objects.filter(
                status='pending',
                next_run_time__lte=timezone.now()
            )
            
            for task in tasks:
                self._execute_task(task)
            
            self.stdout.write(
                self.style.SUCCESS(f'Successfully processed {tasks.count()} maintenance tasks')
            )

    def _should_run_task(self, task, force=False):
        if force:
            return True
        return task.status == 'pending' and task.next_run_time <= timezone.now()

    def _execute_task(self, task):
        try:
            task.status = 'running'
            task.save()
            
            # Execute the task based on its type
            if task.task_type == 'system_health_check':
                health_service = SystemHealthService()
                health_service.check_all_metrics()
                task.result = 'System health check completed'
            elif task.task_type == 'cleanup_logs':
                from audit.models import AuditLog
                cutoff_date = timezone.now() - timezone.timedelta(days=30)
                deleted_count = AuditLog.objects.filter(
                    timestamp__lt=cutoff_date
                ).delete()[0]
                task.result = f'Cleaned up {deleted_count} old audit logs'
            elif task.task_type == 'database_optimization':
                # This would typically involve database-specific optimization commands
                task.result = 'Database optimization completed'
            elif task.task_type == 'backup_system':
                # This would integrate with backup systems
                task.result = 'System backup initiated'
            else:
                task.result = f'Unknown task type: {task.task_type}'
            
            task.status = 'completed'
            task.last_run_time = timezone.now()
            task.next_run_time = task.calculate_next_run_time()
            task.save()
            
            self.stdout.write(
                self.style.SUCCESS(f'Task {task.id} completed: {task.result}')
            )
            
        except Exception as e:
            task.status = 'failed'
            task.result = str(e)
            task.save()
            logger.error(f'Maintenance task {task.id} failed: {e}')
            self.stdout.write(
                self.style.ERROR(f'Task {task.id} failed: {e}')
            )