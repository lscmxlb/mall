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
    path('contracts/<int:pk>/sampling-window/', views.contract_sampling_preview,
         name='trade_contract_sampling_window'),
    path('contracts/<int:pk>/execution/', views.contract_execution,
         name='trade_contract_execution'),
    path('contracts/<int:pk>/generate-plans/', views.contract_generate_plans,
         name='trade_contract_generate_plans'),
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
    path('weighbridge/health/', views.weighbridge_health,
         name='trade_weighbridge_health'),
    path('weighbridge/simulate/', views.weighbridge_simulate,
         name='trade_weighbridge_simulate'),

    # 质检标准 / 质检单
    path('quality-standards/', views.quality_standard_list,
         name='trade_quality_standard_list'),
    path('quality-standards/presets/', views.quality_standard_presets,
         name='trade_quality_standard_presets'),
    path('quality-standards/from-preset/', views.quality_standard_from_preset,
         name='trade_quality_standard_from_preset'),
    path('quality-standards/<int:pk>/', views.quality_standard_detail,
         name='trade_quality_standard_detail'),
    path('quality-inspections/', views.quality_inspection_list,
         name='trade_quality_inspection_list'),
    path('quality-inspections/<int:pk>/', views.quality_inspection_detail,
         name='trade_quality_inspection_detail'),
    path('quality-inspections/<int:pk>/<str:action>/',
         views.quality_inspection_action, name='trade_quality_inspection_action'),

    # 结算单 / 运费结算
    path('settlements/', views.settlement_list, name='trade_settlement_list'),
    path('settlements/<int:pk>/', views.settlement_detail,
         name='trade_settlement_detail'),
    path('settlements/<int:pk>/<str:action>/', views.settlement_action,
         name='trade_settlement_action'),
    path('freight-settlements/', views.freight_settlement_list,
         name='trade_freight_settlement_list'),
    path('freight-settlements/<int:pk>/', views.freight_settlement_detail,
         name='trade_freight_settlement_detail'),
    path('freight-settlements/<int:pk>/<str:action>/',
         views.freight_settlement_action, name='trade_freight_settlement_action'),

    # 价格补差 / 报表（T5）
    path('adjustments/', views.price_adjustment_list, name='trade_adjustment_list'),
    path('adjustments/<int:pk>/', views.price_adjustment_detail,
         name='trade_adjustment_detail'),
    path('adjustments/<int:pk>/<str:action>/', views.price_adjustment_action,
         name='trade_adjustment_action'),
    path('reports/<str:kind>/', views.trade_report, name='trade_report'),

    # 竞拍
    path('auctions/', views.auction_list, name='trade_auction_list'),
    path('auctions/<int:pk>/', views.auction_detail, name='trade_auction_detail'),
    path('auctions/<int:pk>/lots/', views.auction_lots, name='trade_auction_lots'),
    path('auctions/<int:pk>/deposits/', views.auction_deposits,
         name='trade_auction_deposits'),
    path('auctions/<int:pk>/results/', views.auction_results,
         name='trade_auction_results'),
    path('auctions/<int:pk>/<str:action>/', views.auction_action,
         name='trade_auction_action'),
    path('auction-lots/<int:pk>/', views.auction_lot_detail,
         name='trade_auction_lot_detail'),
    path('auction-lots/<int:pk>/bids/', views.auction_lot_bids,
         name='trade_auction_lot_bids'),
    path('auction-deposits/<int:pk>/<str:action>/',
         views.auction_deposit_action, name='trade_auction_deposit_action'),
]