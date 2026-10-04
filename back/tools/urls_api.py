from django.urls import path
from . import views

urlpatterns = [
    # 定时任务相关 - 暂时注释掉不存在的视图
    # path('tasks/', views.get_scheduled_tasks, name='scheduled-tasks'),
    # path('tasks/<int:pk>/', views.get_scheduled_task_detail, name='scheduled-task-detail'),
    
    # 任务执行日志 - 暂时注释掉不存在的视图
    # path('task-logs/', views.get_task_execution_logs, name='task-logs'),
    # path('task-logs/<int:pk>/', views.get_task_execution_log_detail, name='task-log-detail'),
    
    # Worker状态 - 暂时注释掉不存在的视图
    # path('workers/', views.get_worker_status, name='worker-status'),
]