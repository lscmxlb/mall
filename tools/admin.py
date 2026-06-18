from django.contrib import admin
from .models import ScheduledTask, TaskExecutionLog, WorkerStatus

class TaskExecutionLogInline(admin.TabularInline):
    model = TaskExecutionLog
    extra = 0
    readonly_fields = ['start_time', 'end_time', 'duration_seconds', 'status', 'output', 'error_message']
    can_delete = False

class ScheduledTaskAdmin(admin.ModelAdmin):
    list_display = ['name', 'description', 'status', 'cron_expression', 'last_run', 'next_run', 'created_by', 'created_at']
    list_filter = ['status', 'name', 'created_at']
    search_fields = ['name', 'description']
    inlines = [TaskExecutionLogInline]
    readonly_fields = ['created_at', 'updated_at']

class TaskExecutionLogAdmin(admin.ModelAdmin):
    list_display = ['task', 'status', 'start_time', 'end_time', 'duration_seconds']
    list_filter = ['status', 'start_time', 'task']
    search_fields = ['task__name', 'output', 'error_message']
    readonly_fields = ['start_time', 'end_time', 'duration_seconds', 'output', 'error_message']

class WorkerStatusAdmin(admin.ModelAdmin):
    list_display = ['hostname', 'status', 'active_tasks', 'total_tasks', 'last_heartbeat', 'created_at']
    list_filter = ['status', 'last_heartbeat']
    search_fields = ['hostname']
    readonly_fields = ['created_at', 'updated_at']

admin.site.register(ScheduledTask, ScheduledTaskAdmin)
admin.site.register(TaskExecutionLog, TaskExecutionLogAdmin)
admin.site.register(WorkerStatus, WorkerStatusAdmin)