"""订单支付确认路由（旧确认式通道调试用）"""
from django.urls import path
from . import views_pay

urlpatterns = [
    path('orders/<int:order_id>/pay/confirm/', views_pay.order_pay_confirm, name='order_pay_confirm'),
]
