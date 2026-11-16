"""导入导出路由（M4-14）。"""
from django.urls import path

from . import views

urlpatterns = [
    path('formats/', views.format_list, name='import-format-list'),
    path('formats/<int:pk>/', views.format_detail, name='import-format-detail'),
    path('runs/', views.run_list, name='import-run-list'),
    path('runs/create/', views.run_create, name='import-run-create'),
    path('runs/<int:pk>/', views.run_detail, name='import-run-detail'),
    path('export/', views.export_data, name='import-export'),
    path('stats/', views.stats, name='import-stats'),
]
