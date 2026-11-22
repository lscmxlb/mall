from django.urls import path

from . import views

urlpatterns = [
    path('bootstrap/', views.bootstrap, name='mobile_erp_bootstrap'),
    path('badges/', views.badges, name='mobile_erp_badges'),
    path('scan/resolve/', views.scan_resolve, name='mobile_erp_scan_resolve'),
]