from django.urls import path

from . import views

urlpatterns = [
    path('callback/<slug:plugin_code>/', views.plugin_callback, name='service_plugin_callback'),
]
