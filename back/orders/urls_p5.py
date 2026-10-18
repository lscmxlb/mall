"""P5 API URLs"""
from django.urls import path
from . import views_p5 as views
from users import views as user_views

urlpatterns = [
    # Order / Payment
    path('orders/<int:order_id>/manual-pay/', views.manual_mark_payment, name='manual_mark_payment'),
    # Integral
    path('users/<int:user_id>/integral/adjust/', views.admin_adjust_integral, name='admin_adjust_integral'),
    # Repurchase
    path('orders/<int:order_id>/repurchase/', views.order_repurchase, name='order_repurchase'),
    # Stats
    path('stats/top-products/', views.stats_top_products, name='stats_top_products'),
    path('stats/payment-distribution/', views.stats_payment_distribution, name='stats_payment_distribution'),
    path('stats/user-trend/', views.stats_user_trend, name='stats_user_trend'),
]
