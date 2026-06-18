from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r'api-specs', views.APISpecViewSet)
router.register(r'api-endpoints', views.APIEndpointViewSet)
router.register(r'api-monitoring', views.APIMonitoringViewSet)
router.register(r'system-health', views.SystemHealthViewSet)
router.register(r'maintenance-tasks', views.MaintenanceTaskViewSet)

urlpatterns = [
    path('', include(router.urls)),
    path('health-check/', views.health_check_view, name='health-check'),
    path('api-usage-stats/', views.api_usage_stats_view, name='api-usage-stats'),
    path('quota-check/<str:api_key>/', views.quota_check_view, name='quota-check'),
    path('audit-api-calls/', views.audit_api_calls_view, name='audit-api-calls'),
]