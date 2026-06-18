"""
微信支付相关路由
"""
from django.urls import path
from . import views_pay

urlpatterns = [
    # 微信支付回调通知
    path('orders/wechat/notify/', views_pay.wechat_notify, name='wechat_notify'),
    # 前端确认支付完成
    path('orders/<int:order_id>/pay/confirm/', views_pay.order_pay_confirm, name='order_pay_confirm'),
]
