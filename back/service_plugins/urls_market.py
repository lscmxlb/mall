from django.urls import path

from . import views_market

urlpatterns = [
    path('', views_market.market_list, name='service_plugin_market_list'),
    path('<slug:code>/', views_market.market_detail, name='service_plugin_market_detail'),
    path('<slug:code>/apply/', views_market.market_apply, name='service_plugin_market_apply'),
    path('<slug:code>/config/', views_market.market_config, name='service_plugin_market_config'),
    path('<slug:code>/toggle/', views_market.market_toggle, name='service_plugin_market_toggle'),
]
