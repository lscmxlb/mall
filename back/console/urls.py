from django.urls import include, path

from . import views

urlpatterns = [
    path('auth/login/', views.login, name='console_login'),
    path('auth/logout/', views.logout, name='console_logout'),
    path('auth/user/', views.current_user, name='console_current_user'),
    path('menus/mine/', views.menus_mine, name='console_menus_mine'),
    path('dashboard/stats/', views.dashboard_stats, name='console_dashboard_stats'),
    path('tenants/', views.tenant_list, name='console_tenant_list'),
    path('tenants/create/', views.tenant_create, name='console_tenant_create'),
    path('tenants/<str:code>/status/', views.tenant_set_status, name='console_tenant_status'),
    path('tenants/<str:code>/wechat/', views.tenant_set_wechat, name='console_tenant_wechat'),
    path('tenants/<str:code>/modules/', views.tenant_modules_list, name='console_tenant_modules'),
    path('tenants/<str:code>/modules/toggle/', views.tenant_module_toggle, name='console_tenant_module_toggle'),
    path('modules/', views.module_list, name='console_module_list'),
    path('domains/', views.domain_list, name='console_domain_list'),
    path('domains/create/', views.domain_create, name='console_domain_create'),
    path('domains/<int:pk>/', views.domain_delete, name='console_domain_delete'),
    path('subscriptions/', views.subscription_list, name='console_subscription_list'),
    path('subscriptions/create/', views.subscription_create, name='console_subscription_create'),
    # 插件层控制台（D25）
    path('', include('service_plugins.urls_console')),
]
