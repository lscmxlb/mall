from django.urls import path
from . import views

urlpatterns = [
    path('batch-operations/', views.batch_operation_list, name='batch_operation_list'),
    path('batch-operations/create/', views.batch_operation_create, name='batch_operation_create'),
    path('batch-operations/<uuid:pk>/', views.batch_operation_detail, name='batch_operation_detail'),
    path('batch-operations/<uuid:pk>/update/', views.batch_operation_update, name='batch_operation_update'),
    path('batch-operations/<uuid:pk>/delete/', views.batch_operation_delete, name='batch_operation_delete'),
    path('batch-operations/<uuid:operation_id>/items/', views.batch_operation_items, name='batch_operation_items'),
    path('batch-execute/', views.batch_execute, name='batch_execute'),
    
    path('system-configs/', views.system_config_list, name='system_config_list'),
    path('system-configs/<str:key>/', views.system_config_detail, name='system_config_detail'),
    path('system-configs/create/', views.system_config_create, name='system_config_create'),
    path('system-configs/<str:key>/update/', views.system_config_update, name='system_config_update'),
    path('system-configs/<str:key>/delete/', views.system_config_delete, name='system_config_delete'),
    
    path('cache-entries/', views.cache_entries, name='cache_entries'),
    path('cache-entries/create/', views.cache_entry_create, name='cache_entry_create'),
    path('cache-entries/<str:key>/', views.cache_entry_detail, name='cache_entry_detail'),
    path('cache-entries/<str:key>/delete/', views.cache_entry_delete, name='cache_entry_delete'),

    # Config (全局配置)
    path('configs/', views.config_list, name='config_list'),
    path('configs/<int:pk>/', views.config_detail, name='config_detail'),
    path('configs/create/', views.config_create, name='config_create'),
    path('configs/<int:pk>/update/', views.config_update, name='config_update'),
    path('configs/<int:pk>/delete/', views.config_delete, name='config_delete'),
]