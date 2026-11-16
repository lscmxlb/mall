from django.urls import path

from . import views

urlpatterns = [
    path('boms/', views.bom_list, name='bom_list'),
    path('boms/create/', views.bom_create, name='bom_create'),
    path('boms/requirements/', views.bom_requirements, name='bom_requirements'),
    path('boms/<int:pk>/', views.bom_detail, name='bom_detail'),
    path('boms/<int:pk>/update/', views.bom_update, name='bom_update'),
    path('boms/<int:pk>/activate/', views.bom_activate, name='bom_activate'),
    path('boms/<int:pk>/delete/', views.bom_delete, name='bom_delete'),

    path('orders/', views.order_list, name='production_order_list'),
    path('orders/create/', views.order_create, name='production_order_create'),
    path('orders/<int:pk>/', views.order_detail, name='production_order_detail'),
    path('orders/<int:pk>/update/', views.order_update, name='production_order_update'),
    path('orders/<int:pk>/confirm/', views.order_confirm, name='production_order_confirm'),
    path('orders/<int:pk>/issue/', views.order_issue, name='production_order_issue'),
    path('orders/<int:pk>/produce/', views.order_produce, name='production_order_produce'),
    path('orders/<int:pk>/cancel/', views.order_cancel, name='production_order_cancel'),
    path('orders/<int:pk>/delete/', views.order_delete, name='production_order_delete'),
    path('orders/<int:pk>/logs/', views.order_logs, name='production_order_logs'),

    path('orders/<int:pk>/post/', views.order_post, name='production_order_post'),

    path('orders/<int:pk>/costs/', views.order_costs, name='production_order_costs'),
    path('orders/<int:pk>/costs/add/', views.order_cost_add, name='production_order_cost_add'),
    path('orders/<int:pk>/costs/<int:cost_id>/delete/', views.order_cost_delete,
         name='production_order_cost_delete'),

    # M4-1 生产计划：独立需求 / 销售预测 / 资源排程 / MRP
    path('demands/', views.demand_list, name='demand_list'),
    path('demands/create/', views.demand_create, name='demand_create'),
    path('demands/<int:pk>/', views.demand_detail, name='demand_detail'),
    path('demands/<int:pk>/update/', views.demand_update, name='demand_update'),
    path('demands/<int:pk>/delete/', views.demand_delete, name='demand_delete'),
    path('demands/<int:pk>/<str:action>/', views.demand_transition, name='demand_transition'),

    path('forecasts/', views.forecast_list, name='forecast_list'),
    path('forecasts/create/', views.forecast_create, name='forecast_create'),
    path('forecasts/<int:pk>/', views.forecast_detail, name='forecast_detail'),
    path('forecasts/<int:pk>/update/', views.forecast_update, name='forecast_update'),
    path('forecasts/<int:pk>/delete/', views.forecast_delete, name='forecast_delete'),
    path('forecasts/<int:pk>/<str:action>/', views.forecast_transition, name='forecast_transition'),

    path('resources/', views.resource_list, name='resource_list'),
    path('resources/create/', views.resource_create, name='resource_create'),
    path('resources/<int:pk>/update/', views.resource_update, name='resource_update'),
    path('resources/<int:pk>/delete/', views.resource_delete, name='resource_delete'),
    path('resources/<int:pk>/schedule/', views.resource_schedule, name='resource_schedule'),
    path('resources/<int:pk>/assign/', views.resource_assign, name='resource_assign'),
    path('assignments/<int:pk>/delete/', views.assignment_delete, name='assignment_delete'),

    path('mrp/', views.mrp_view, name='mrp_view'),
    path('mrp/run/', views.mrp_execute, name='mrp_execute'),
]
