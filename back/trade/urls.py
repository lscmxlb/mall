from django.urls import path

from . import views

urlpatterns = [
    path('meta/', views.meta, name='trade_meta'),

    # 合同
    path('contracts/', views.contract_list, name='trade_contract_list'),
    path('contracts/<int:pk>/', views.contract_detail, name='trade_contract_detail'),
    path('contracts/<int:pk>/lines/', views.contract_lines, name='trade_contract_lines'),
    path('lines/<int:pk>/', views.contract_line_detail, name='trade_contract_line_detail'),
    path('contracts/<int:pk>/prices/', views.contract_prices, name='trade_contract_prices'),
    path('contracts/<int:pk>/lock-price/', views.contract_price_locks,
         name='trade_contract_lock_price'),
    path('contracts/<int:pk>/payment-nodes/', views.payment_nodes,
         name='trade_payment_nodes'),
    path('contracts/<int:pk>/deposits/', views.deposits, name='trade_deposits'),
    path('contracts/<int:pk>/<str:action>/', views.contract_action,
         name='trade_contract_action'),

    # 付款节点 / 定金
    path('payment-nodes/<int:pk>/<str:action>/', views.payment_node_action,
         name='trade_payment_node_action'),
    path('deposits/<int:pk>/<str:action>/', views.deposit_action,
         name='trade_deposit_action'),

    # 价格指数 / 行情
    path('indexes/', views.index_list, name='trade_index_list'),
    path('indexes/<int:pk>/', views.index_detail, name='trade_index_detail'),
    path('indexes/<int:pk>/quotes/', views.index_quotes, name='trade_index_quotes'),
    path('indexes/<int:pk>/sample/', views.index_sample, name='trade_index_sample'),
    path('quotes/<int:pk>/delete/', views.quote_delete, name='trade_quote_delete'),

    # 客户协议价
    path('agreements/', views.agreement_list, name='trade_agreement_list'),
    path('agreements/<int:pk>/', views.agreement_detail, name='trade_agreement_detail'),

    # 授信
    path('credit-limits/', views.credit_list, name='trade_credit_list'),
    path('credit-limits/set/', views.credit_set, name='trade_credit_set'),
    path('credit-limits/<int:pk>/', views.credit_detail, name='trade_credit_detail'),

    # 提货计划
    path('delivery-plans/', views.delivery_plan_list, name='trade_delivery_plan_list'),
    path('delivery-plans/<int:pk>/', views.delivery_plan_detail,
         name='trade_delivery_plan_detail'),
    path('delivery-plans/<int:pk>/<str:action>/', views.delivery_plan_action,
         name='trade_delivery_plan_action'),

    # 提货单
    path('delivery-orders/', views.delivery_order_list, name='trade_delivery_order_list'),
    path('delivery-orders/<int:pk>/', views.delivery_order_detail,
         name='trade_delivery_order_detail'),
    path('delivery-orders/<int:pk>/weigh-in/', views.delivery_order_weigh_in,
         name='trade_delivery_weigh_in'),
    path('delivery-orders/<int:pk>/weigh-out/', views.delivery_order_weigh_out,
         name='trade_delivery_weigh_out'),
    path('delivery-orders/<int:pk>/<str:action>/', views.delivery_order_action,
         name='trade_delivery_order_action'),

    # 车辆 / 司机 / 派车
    path('vehicles/', views.vehicle_list, name='trade_vehicle_list'),
    path('vehicles/<int:pk>/', views.vehicle_detail, name='trade_vehicle_detail'),
    path('drivers/', views.driver_list, name='trade_driver_list'),
    path('drivers/<int:pk>/', views.driver_detail, name='trade_driver_detail'),
    path('transport-orders/', views.transport_order_list,
         name='trade_transport_order_list'),
    path('transport-orders/<int:pk>/', views.transport_order_detail,
         name='trade_transport_order_detail'),
    path('transport-orders/<int:pk>/<str:action>/', views.transport_order_action,
         name='trade_transport_order_action'),

    # 地磅 / 磅单
    path('weigh-devices/', views.weigh_device_list, name='trade_weigh_device_list'),
    path('weigh-devices/<int:pk>/', views.weigh_device_detail,
         name='trade_weigh_device_detail'),
    path('weigh-tickets/', views.weigh_ticket_list, name='trade_weigh_ticket_list'),
    path('weigh-tickets/<int:pk>/<str:action>/', views.weigh_ticket_action,
         name='trade_weigh_ticket_action'),
    path('weighbridge/callback/', views.weighbridge_callback,
         name='trade_weighbridge_callback'),
    path('weighbridge/poll/', views.weighbridge_poll, name='trade_weighbridge_poll'),
]