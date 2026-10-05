"""入驻商工作台路由（P4-5）：挂载于 /api/merchant/（单数，区别于平台侧 /api/merchants/）。"""
from django.urls import path

from . import console_views

urlpatterns = [
    path('products/', console_views.my_product_list, name='merchant_console_products'),
    path('products/<int:pk>/shelf/', console_views.my_product_shelf, name='merchant_console_product_shelf'),
    path('orders/', console_views.my_order_list, name='merchant_console_orders'),
    path('orders/<int:pk>/confirm/', console_views.my_order_confirm, name='merchant_console_order_confirm'),
    path('orders/<int:pk>/ship/', console_views.my_order_ship, name='merchant_console_order_ship'),
    path('settlements/', console_views.my_settlement_list, name='merchant_console_settlements'),
    path('settlements/<int:pk>/', console_views.my_settlement_detail, name='merchant_console_settlement_detail'),
]
