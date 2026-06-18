from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views
from . import views_dashboard

router = DefaultRouter()
router.register(r'dashboards', views.DashboardViewSet, basename='dashboard')
router.register(r'chart-configs', views.ChartConfigViewSet, basename='chart-config')
router.register(r'data-metrics', views.DataMetricViewSet, basename='data-metric')
router.register(r'visualization-rules', views.VisualizationRuleViewSet, basename='visualization-rule')

urlpatterns = [
    path('', include(router.urls)),
    path('dashboard/<int:dashboard_id>/data/', views.get_dashboard_data, name='dashboard-data'),
    path('dashboard/<int:dashboard_id>/export/', views.export_dashboard, name='dashboard-export'),
    path('charts/<int:chart_config_id>/data/', views.get_chart_data, name='chart-data'),
    path('cache/clear/', views.clear_cache, name='clear-cache'),

    # Platform Dashboard (superuser only)
    path('dashboard/platform/overview/', views_dashboard.platform_overview, name='platform-overview'),
    path('dashboard/platform/order-trend/', views_dashboard.platform_order_trend, name='platform-order-trend'),
    path('dashboard/platform/revenue-trend/', views_dashboard.platform_revenue_trend, name='platform-revenue-trend'),
    path('dashboard/platform/merchant-ranking/', views_dashboard.platform_merchant_ranking, name='platform-merchant-ranking'),
    path('dashboard/platform/category-distribution/', views_dashboard.platform_category_distribution, name='platform-category-distribution'),
    path('dashboard/platform/city-distribution/', views_dashboard.platform_city_distribution, name='platform-city-distribution'),

    # Merchant Dashboard
    path('dashboard/merchant/<int:merchant_id>/overview/', views_dashboard.merchant_overview, name='merchant-overview'),
    path('dashboard/merchant/<int:merchant_id>/order-trend/', views_dashboard.merchant_order_trend, name='merchant-order-trend'),
    path('dashboard/merchant/<int:merchant_id>/revenue-trend/', views_dashboard.merchant_revenue_trend, name='merchant-revenue-trend'),
    path('dashboard/merchant/<int:merchant_id>/rating-trend/', views_dashboard.merchant_rating_trend, name='merchant-rating-trend'),
    path('dashboard/merchant/<int:merchant_id>/review-response-rate/', views_dashboard.merchant_review_response_rate, name='merchant-review-response-rate'),
]