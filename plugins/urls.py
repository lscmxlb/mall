from django.urls import path
from . import views

urlpatterns = [
    path('plugins/', views.plugin_list_public, name='plugin_list_public'),
    path('plugins/admin/list/', views.plugin_list, name='plugin_list'),
    path('plugins/admin/create/', views.plugin_create, name='plugin_create'),
    path('plugins/admin/<int:pk>/update/', views.plugin_update, name='plugin_update'),
    path('plugins/admin/<int:pk>/delete/', views.plugin_delete, name='plugin_delete'),
    path('plugins/admin/<int:pk>/install/', views.plugin_install, name='plugin_install'),
    path('plugins/admin/<int:pk>/enable/', views.plugin_enable, name='plugin_enable'),
    path('plugins/admin/<int:pk>/disable/', views.plugin_disable, name='plugin_disable'),
]
