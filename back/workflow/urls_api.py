from django.urls import path
from .views_api_fixed_simple import (
    get_approval_processes,
    get_approval_process_detail,
    get_approval_records,
    get_approval_record_detail,
)

urlpatterns = [
    path('processes/', get_approval_processes, name='get_approval_processes'),
    path('processes/<int:pk>/', get_approval_process_detail, name='get_approval_process_detail'),
    path('records/', get_approval_records, name='get_approval_records'),
    path('records/<int:pk>/', get_approval_record_detail, name='get_approval_record_detail'),
]