from django.urls import path
from . import views

urlpatterns = [
    path('logs/', views.OperationLogListView.as_view(), name='operation_log_list'),
    path('logs/<int:pk>/', views.OperationLogDetailView.as_view(), name='operation_log_detail'),
]