from django.urls import path

from . import views_console

urlpatterns = [
    path('service-plugins/', views_console.plugin_list, name='console_service_plugin_list'),
    path('service-plugins/<slug:code>/', views_console.plugin_detail, name='console_service_plugin_detail'),
    path(
        'service-plugins/<slug:code>/platform-config/',
        views_console.plugin_set_platform_config,
        name='console_service_plugin_platform_config',
    ),
    path(
        'tenants/<str:code>/service-plugins/',
        views_console.tenant_plugins_list,
        name='console_tenant_service_plugins',
    ),
    path(
        'tenants/<str:code>/service-plugins/action/',
        views_console.tenant_plugin_action,
        name='console_tenant_service_plugin_action',
    ),
    path(
        'tenants/<str:code>/service-plugins/config/',
        views_console.tenant_plugin_config,
        name='console_tenant_service_plugin_config',
    ),
]
