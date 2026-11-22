from django.urls import path
from . import views

urlpatterns = [
    # 渠道
    path('channels/', views.channel_list, name='channel_list'),

    # 订单管理
    path('', views.order_list, name='order_list'),
    path('create/', views.order_create, name='order_create'),
    path('preview/', views.order_preview, name='order_preview'),
    path('<int:pk>/', views.order_detail, name='order_detail'),
    path('<int:pk>/transition/', views.order_transition, name='order_transition'),
    path('<int:pk>/confirm/', views.order_confirm, name='order_confirm'),
    path('<int:pk>/complete/', views.order_complete, name='order_complete'),
    path('<int:pk>/cancel/', views.order_cancel, name='order_cancel'),
    # 门店自提
    path('<int:pk>/store/ready/', views.store_order_ready, name='store_order_ready'),
    path('<int:pk>/store/pickup/', views.store_order_pickup, name='store_order_pickup'),

    # 兼容旧路由
    path('<int:pk>/update/', views.order_update, name='order_update'),
    path('<int:pk>/delete/', views.order_delete, name='order_delete'),
    path('<int:order_id>/items/', views.order_items, name='order_items'),
    path('<int:order_id>/details/', views.order_items, name='order_details'),
    path('<int:order_id>/items/create/', views.order_item_create, name='order_item_create'),
    path('<int:order_id>/logs/', views.order_logs, name='order_logs'),
    path('<int:order_id>/logs/create/', views.order_log_create, name='order_log_create'),

    # 支付
    path('payments/', views.payment_list, name='payment_list'),
    path('payments/create/', views.payment_create, name='payment_create'),
    path('pay-channels/', views.pay_channels, name='pay_channels'),
    path('<int:order_id>/payments/', views.order_payments, name='order_payments'),
    path('<int:order_id>/pay/', views.order_pay, name='order_pay'),
    path('<int:order_id>/pay/sync/', views.order_pay_sync, name='order_pay_sync'),

    # 电子合同（PLG-5：大鸿签）
    path('<int:order_id>/contract/', views.order_contract_detail, name='order_contract_detail'),
    path('<int:order_id>/contract/create/', views.order_contract_create, name='order_contract_create'),
    path('<int:order_id>/contract/sync/', views.order_contract_sync, name='order_contract_sync'),
    path('<int:order_id>/contract/revoke/', views.order_contract_revoke, name='order_contract_revoke'),

    # 退款
    path('refunds/', views.refund_list, name='refund_list'),
    path('refunds/create/', views.refund_create, name='refund_create'),
    path('refunds/<int:pk>/', views.refund_detail, name='refund_detail'),
    path('refunds/<int:pk>/approve/', views.refund_approve, name='refund_approve'),
    path('refunds/<int:pk>/reject/', views.refund_reject, name='refund_reject'),
    path('<int:order_id>/refunds/', views.order_refunds, name='order_refunds'),
]