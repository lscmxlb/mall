"""告警 API 路由（M4-13）。"""
from django.urls import path

from . import views

urlpatterns = [
    path('stats/', views.alert_stats, name='alert-stats'),
    path('run-all/', views.alert_run_all, name='alert-run-all'),
    path('rules/', views.rule_list, name='alert-rule-list'),
    path('rules/create/', views.rule_create, name='alert-rule-create'),
    path('rules/<int:pk>/', views.rule_detail, name='alert-rule-detail'),
    path('rules/<int:pk>/run/', views.rule_run, name='alert-rule-run'),
    path('rules/<int:pk>/recipients/', views.rule_recipients, name='alert-recipients'),
    path('recipients/<int:pk>/', views.recipient_delete, name='alert-recipient-delete'),
    path('alerts/', views.alert_list, name='alert-list'),
    path('alerts/<int:pk>/acknowledge/', views.alert_acknowledge, name='alert-ack'),
    path('alerts/<int:pk>/close/', views.alert_close, name='alert-close'),
]
