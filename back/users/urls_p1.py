from django.urls import path
from . import views_p1

urlpatterns = [
    # Integral
    path('integral/balance/', views_p1.integral_balance, name='integral_balance'),
    path('integral/logs/', views_p1.integral_log_list, name='integral_log_list'),
    # Address
    path('addresses/', views_p1.address_list, name='address_list'),
    path('address/create/', views_p1.address_create, name='address_create'),
    path('address/<int:pk>/update/', views_p1.address_update, name='address_update'),
    path('address/<int:pk>/delete/', views_p1.address_delete, name='address_delete'),
    # Platform
    path('platforms/', views_p1.platform_list, name='platform_list'),
    path('platform/unbind/', views_p1.platform_unbind, name='platform_unbind'),
]
