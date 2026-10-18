from django.urls import include, path

from . import views

urlpatterns = [
    path('callback/<slug:plugin_code>/', views.plugin_callback, name='service_plugin_callback'),
    path('market/', include('service_plugins.urls_market')),
]
