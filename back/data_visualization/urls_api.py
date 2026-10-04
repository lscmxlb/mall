from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views_api_fixed import (
    DashboardViewSet, ChartConfigViewSet, DataMetricViewSet, 
    VisualizationRuleViewSet, ChartDataView, DashboardDataView,
    ExportDashboardView, ClearCacheView, AuditLogVisualizationAPIView,
    WorkflowAnalysisAPIView, UserBehaviorAnalysisAPIView
)

# Create a router for viewsets
router = DefaultRouter()
router.register(r'dashboards', DashboardViewSet)
router.register(r'chart-configs', ChartConfigViewSet)
router.register(r'data-metrics', DataMetricViewSet)
router.register(r'visualization-rules', VisualizationRuleViewSet)

urlpatterns = [
    # ViewSet routes
    path('', include(router.urls)),
    
    # Custom API endpoints
    path('charts/<int:chart_config_id>/data/', ChartDataView.as_view(), name='chart-data'),
    path('dashboards/<int:dashboard_id>/data/', DashboardDataView.as_view(), name='dashboard-data'),
    path('dashboards/<int:dashboard_id>/export/', ExportDashboardView.as_view(), name='export-dashboard'),
    path('cache/clear/', ClearCacheView.as_view(), name='clear-cache'),
    
    # System integration endpoints
    path('audit-logs/', AuditLogVisualizationAPIView.as_view(), name='audit-log-visualization'),
    path('workflow-analysis/', WorkflowAnalysisAPIView.as_view(), name='workflow-analysis'),
    path('user-behavior/', UserBehaviorAnalysisAPIView.as_view(), name='user-behavior-analysis'),
]