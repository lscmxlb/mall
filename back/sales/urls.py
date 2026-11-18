from django.urls import path

from . import views, views_commission, views_marketing, views_pos, views_subscription

urlpatterns = [
    # 报价单
    path('quotations/', views.quotation_list, name='sales_quotation_list'),
    path('quotations/create/', views.quotation_create, name='sales_quotation_create'),
    path('quotations/<int:pk>/', views.quotation_detail, name='sales_quotation_detail'),
    path('quotations/<int:pk>/update/', views.quotation_update, name='sales_quotation_update'),
    path('quotations/<int:pk>/delete/', views.quotation_delete, name='sales_quotation_delete'),
    path('quotations/<int:pk>/send/', views.quotation_send, name='sales_quotation_send'),
    path('quotations/<int:pk>/accept/', views.quotation_accept, name='sales_quotation_accept'),
    path('quotations/<int:pk>/convert/', views.quotation_convert, name='sales_quotation_convert'),
    path('quotations/<int:pk>/cancel/', views.quotation_cancel, name='sales_quotation_cancel'),
    # 销售订单
    path('orders/', views.order_list, name='sales_order_list'),
    path('orders/create/', views.order_create, name='sales_order_create'),
    path('orders/<int:pk>/', views.order_detail, name='sales_order_detail'),
    path('orders/<int:pk>/update/', views.order_update, name='sales_order_update'),
    path('orders/<int:pk>/delete/', views.order_delete, name='sales_order_delete'),
    path('orders/<int:pk>/confirm/', views.order_confirm, name='sales_order_confirm'),
    path('orders/<int:pk>/deliver/', views.order_deliver, name='sales_order_deliver'),
    path('orders/<int:pk>/invoice/', views.order_invoice, name='sales_order_invoice'),
    path('orders/<int:pk>/close/', views.order_close, name='sales_order_close'),
    path('orders/<int:pk>/cancel/', views.order_cancel, name='sales_order_cancel'),
    path('orders/<int:pk>/logs/', views.order_logs, name='sales_order_logs'),
    # 销售退货（红字销售发票 + 客户退货入库）
    path('invoices/', views.sales_invoice_list, name='sales_return_invoice_list'),
    path('invoices/<int:pk>/', views.sales_invoice_detail, name='sales_return_invoice_detail'),
    path('invoices/<int:pk>/return/', views.sales_invoice_return, name='sales_return_create'),
    # 分期开票计划（M3 遗留第 4 项补强，对标 C_InvoiceSchedule）
    path(
        'orders/<int:pk>/invoice-schedule/', views.order_invoice_schedule,
        name='sales_invoice_schedule_list',
    ),
    path(
        'orders/<int:pk>/invoice-schedule/set/', views.order_invoice_schedule_set,
        name='sales_invoice_schedule_set',
    ),
    path(
        'orders/<int:pk>/invoice-schedule/generate/', views.order_invoice_schedule_generate,
        name='sales_invoice_schedule_generate_order',
    ),
    path(
        'invoice-schedules/', views.invoice_schedule_list,
        name='sales_invoice_schedule_list_all',
    ),
    path(
        'invoice-schedules/generate-due/', views.invoice_schedule_generate_due,
        name='sales_invoice_schedule_generate_due',
    ),
    path(
        'invoice-schedules/<int:pk>/generate/', views.invoice_schedule_generate,
        name='sales_invoice_schedule_generate',
    ),
    path(
        'invoice-schedules/<int:pk>/skip/', views.invoice_schedule_skip,
        name='sales_invoice_schedule_skip',
    ),
    # POS 终端
    path('pos/terminals/', views_pos.terminal_list, name='sales_pos_terminal_list'),
    path('pos/terminals/create/', views_pos.terminal_create, name='sales_pos_terminal_create'),
    path('pos/terminals/<int:pk>/', views_pos.terminal_detail, name='sales_pos_terminal_detail'),
    path(
        'pos/terminals/<int:pk>/update/', views_pos.terminal_update,
        name='sales_pos_terminal_update',
    ),
    path(
        'pos/terminals/<int:pk>/delete/', views_pos.terminal_delete,
        name='sales_pos_terminal_delete',
    ),
    path(
        'pos/terminals/<int:pk>/keys/', views_pos.terminal_keys,
        name='sales_pos_terminal_keys',
    ),
    # POS 键位布局
    path('pos/key-layouts/', views_pos.key_layout_list, name='sales_pos_key_layout_list'),
    path(
        'pos/key-layouts/create/', views_pos.key_layout_create,
        name='sales_pos_key_layout_create',
    ),
    path(
        'pos/key-layouts/<int:pk>/', views_pos.key_layout_detail,
        name='sales_pos_key_layout_detail',
    ),
    path(
        'pos/key-layouts/<int:pk>/update/', views_pos.key_layout_update,
        name='sales_pos_key_layout_update',
    ),
    path(
        'pos/key-layouts/<int:pk>/delete/', views_pos.key_layout_delete,
        name='sales_pos_key_layout_delete',
    ),
    # POS 班次
    path('pos/shifts/', views_pos.shift_list, name='sales_pos_shift_list'),
    path('pos/shifts/open/', views_pos.shift_open, name='sales_pos_shift_open'),
    path('pos/shifts/current/', views_pos.shift_current, name='sales_pos_shift_current'),
    path('pos/shifts/<int:pk>/', views_pos.shift_detail, name='sales_pos_shift_detail'),
    path('pos/shifts/<int:pk>/close/', views_pos.shift_close, name='sales_pos_shift_close'),
    # POS 收银 / 小票
    path('pos/orders/', views_pos.pos_order_list, name='sales_pos_order_list'),
    path('pos/orders/checkout/', views_pos.pos_checkout, name='sales_pos_checkout'),
    path('pos/orders/<int:pk>/', views_pos.pos_order_detail, name='sales_pos_order_detail'),
    path('pos/orders/<int:pk>/receipt/', views_pos.pos_receipt, name='sales_pos_receipt'),
    path('pos/orders/<int:pk>/sync/', views_pos.pos_order_sync, name='sales_pos_order_sync'),
    # POS 在线收款通道
    path('pos/gateways/', views_pos.pos_gateways, name='sales_pos_gateways'),
    path(
        'pos/payments/<int:pk>/query/', views_pos.pos_payment_query,
        name='sales_pos_payment_query',
    ),
    path(
        'pos/payments/<int:pk>/cancel/', views_pos.pos_payment_cancel,
        name='sales_pos_payment_cancel',
    ),
    # 佣金规则
    path('commission-rules/', views_commission.rule_list, name='sales_commission_rule_list'),
    path(
        'commission-rules/create/', views_commission.rule_create,
        name='sales_commission_rule_create',
    ),
    path(
        'commission-rules/<int:pk>/', views_commission.rule_detail,
        name='sales_commission_rule_detail',
    ),
    path(
        'commission-rules/<int:pk>/update/', views_commission.rule_update,
        name='sales_commission_rule_update',
    ),
    path(
        'commission-rules/<int:pk>/delete/', views_commission.rule_delete,
        name='sales_commission_rule_delete',
    ),
    # 佣金单
    path('commission-runs/', views_commission.run_list, name='sales_commission_run_list'),
    path(
        'commission-runs/create/', views_commission.run_create,
        name='sales_commission_run_create',
    ),
    path(
        'commission-runs/<int:pk>/', views_commission.run_detail,
        name='sales_commission_run_detail',
    ),
    path(
        'commission-runs/<int:pk>/calculate/', views_commission.run_calculate,
        name='sales_commission_run_calculate',
    ),
    path(
        'commission-runs/<int:pk>/post/', views_commission.run_post,
        name='sales_commission_run_post',
    ),
    path(
        'commission-runs/<int:pk>/cancel/', views_commission.run_cancel,
        name='sales_commission_run_cancel',
    ),
    path(
        'commission-runs/<int:pk>/delete/', views_commission.run_delete,
        name='sales_commission_run_delete',
    ),
    # 服务级别协议（SLA）
    path(
        'service-level-plans/', views_subscription.sla_list,
        name='sales_service_level_plan_list',
    ),
    path(
        'service-level-plans/create/', views_subscription.sla_create,
        name='sales_service_level_plan_create',
    ),
    path(
        'service-level-plans/<int:pk>/', views_subscription.sla_detail,
        name='sales_service_level_plan_detail',
    ),
    path(
        'service-level-plans/<int:pk>/update/', views_subscription.sla_update,
        name='sales_service_level_plan_update',
    ),
    path(
        'service-level-plans/<int:pk>/delete/', views_subscription.sla_delete,
        name='sales_service_level_plan_delete',
    ),
    # 订阅类型
    path(
        'subscription-types/', views_subscription.type_list,
        name='sales_subscription_type_list',
    ),
    path(
        'subscription-types/create/', views_subscription.type_create,
        name='sales_subscription_type_create',
    ),
    path(
        'subscription-types/<int:pk>/', views_subscription.type_detail,
        name='sales_subscription_type_detail',
    ),
    path(
        'subscription-types/<int:pk>/update/', views_subscription.type_update,
        name='sales_subscription_type_update',
    ),
    path(
        'subscription-types/<int:pk>/delete/', views_subscription.type_delete,
        name='sales_subscription_type_delete',
    ),
    # 订阅
    path(
        'subscriptions/', views_subscription.subscription_list,
        name='sales_subscription_list',
    ),
    path(
        'subscriptions/create/', views_subscription.subscription_create,
        name='sales_subscription_create',
    ),
    path(
        'subscriptions/<int:pk>/', views_subscription.subscription_detail,
        name='sales_subscription_detail',
    ),
    path(
        'subscriptions/<int:pk>/update/', views_subscription.subscription_update,
        name='sales_subscription_update',
    ),
    path(
        'subscriptions/<int:pk>/delete/', views_subscription.subscription_delete,
        name='sales_subscription_delete',
    ),
    path(
        'subscriptions/<int:pk>/pause/', views_subscription.subscription_pause,
        name='sales_subscription_pause',
    ),
    path(
        'subscriptions/<int:pk>/resume/', views_subscription.subscription_resume,
        name='sales_subscription_resume',
    ),
    path(
        'subscriptions/<int:pk>/cancel/', views_subscription.subscription_cancel,
        name='sales_subscription_cancel',
    ),
    path(
        'subscriptions/<int:pk>/bill/', views_subscription.subscription_bill,
        name='sales_subscription_bill',
    ),
    path(
        'subscriptions/<int:pk>/billings/', views_subscription.subscription_billings,
        name='sales_subscription_billings',
    ),
    # 订阅交付记录
    path(
        'subscriptions/<int:pk>/deliveries/', views_subscription.subscription_deliveries,
        name='sales_subscription_delivery_list',
    ),
    path(
        'subscriptions/<int:pk>/deliveries/create/',
        views_subscription.subscription_delivery_create,
        name='sales_subscription_delivery_create',
    ),
    path(
        'deliveries/<int:pk>/', views_subscription.delivery_detail,
        name='sales_delivery_detail',
    ),
    path(
        'deliveries/<int:pk>/update/', views_subscription.delivery_update,
        name='sales_delivery_update',
    ),
    path(
        'deliveries/<int:pk>/delete/', views_subscription.delivery_delete,
        name='sales_delivery_delete',
    ),
    path(
        'deliveries/<int:pk>/deliver/', views_subscription.delivery_mark_delivered,
        name='sales_delivery_mark_delivered',
    ),
    path(
        'deliveries/<int:pk>/respond/', views_subscription.delivery_respond,
        name='sales_delivery_respond',
    ),
    path(
        'deliveries/<int:pk>/resolve/', views_subscription.delivery_resolve,
        name='sales_delivery_resolve',
    ),
    path(
        'deliveries/<int:pk>/review/', views_subscription.delivery_review,
        name='sales_delivery_review',
    ),
    path(
        'deliveries/<int:pk>/cancel/', views_subscription.delivery_cancel,
        name='sales_delivery_cancel',
    ),
    # 营销渠道
    path('channels/', views_marketing.channel_list, name='sales_channel_list'),
    path('channels/create/', views_marketing.channel_create, name='sales_channel_create'),
    path('channels/<int:pk>/', views_marketing.channel_detail, name='sales_channel_detail'),
    path(
        'channels/<int:pk>/update/', views_marketing.channel_update,
        name='sales_channel_update',
    ),
    path(
        'channels/<int:pk>/delete/', views_marketing.channel_delete,
        name='sales_channel_delete',
    ),
    # 营销战役
    path('campaigns/', views_marketing.campaign_list, name='sales_campaign_list'),
    path(
        'campaigns/create/', views_marketing.campaign_create,
        name='sales_campaign_create',
    ),
    path(
        'campaigns/<int:pk>/', views_marketing.campaign_detail,
        name='sales_campaign_detail',
    ),
    path(
        'campaigns/<int:pk>/update/', views_marketing.campaign_update,
        name='sales_campaign_update',
    ),
    path(
        'campaigns/<int:pk>/delete/', views_marketing.campaign_delete,
        name='sales_campaign_delete',
    ),
]
