from django.urls import path
from . import views_p1

urlpatterns = [
    # Order detail
    path('orders/<int:order_id>/details/', views_p1.order_detail_list, name='order_detail_list'),
    path('orders/<int:order_id>/address/', views_p1.order_address_detail, name='order_address_detail'),
    # Inventory log
    path('inventory-logs/', views_p1.inventory_log_list, name='inventory_log_list'),
    # Pay request log
    path('pay-requests/', views_p1.pay_request_log_list, name='pay_request_log_list'),
]
