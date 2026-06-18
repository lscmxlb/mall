from django.urls import path
from . import views

app_name = 'tools'

urlpatterns = [
    path('tasks/', views.scheduled_tasks_list, name='task_list'),
    path('tasks/<int:pk>/', views.task_detail, name='task_detail'),
    path('tasks/create/', views.create_scheduled_task, name='create_task'),
    path('tasks/<int:pk>/run/', views.run_task_now, name='run_task'),
    path('tasks/<int:pk>/toggle/', views.toggle_task_status, name='toggle_task'),
    # API路由
]