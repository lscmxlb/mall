from django.urls import path

from . import views

urlpatterns = [
    # Warehouses (admin only)
    path('list/', views.warehouse_list, name='warehouse_list'),
    path('create/', views.warehouse_create, name='warehouse_create'),
    path('<int:pk>/update/', views.warehouse_update, name='warehouse_update'),
    # Warehouse goods (admin only)
    path('goods/', views.warehouse_goods_list, name='warehouse_goods_list'),
    path('goods/<int:pk>/update/', views.warehouse_goods_update, name='warehouse_goods_update'),
    path('goods/adjust/', views.warehouse_goods_adjust, name='warehouse_goods_adjust'),
    # Stock movements (admin only)
    path('movements/', views.stock_movement_list, name='stock_movement_list'),
    # M2-2 出入库单
    path('inouts/', views.inout_list, name='inout_list'),
    path('inouts/create/', views.inout_create, name='inout_create'),
    path('inouts/<int:pk>/', views.inout_detail, name='inout_detail'),
    path('inouts/<int:pk>/update/', views.inout_update, name='inout_update'),
    path('inouts/<int:pk>/complete/', views.inout_complete, name='inout_complete'),
    path('inouts/<int:pk>/action/<str:action>/', views.inout_action, name='inout_action'),
    path('inouts/<int:pk>/confirm/', views.inout_confirm_create, name='inout_confirm_create'),
    path('inout-confirms/', views.inout_confirm_list, name='inout_confirm_list'),
    path('inout-confirms/<int:pk>/complete/', views.inout_confirm_complete, name='inout_confirm_complete'),
    # M2-2 盘点单
    path('inventories/', views.inventory_list, name='inventory_list'),
    path('inventories/create/', views.inventory_create, name='inventory_create'),
    path('inventories/<int:pk>/', views.inventory_detail, name='inventory_detail'),
    path('inventories/<int:pk>/lines/', views.inventory_update_lines, name='inventory_update_lines'),
    path('inventories/<int:pk>/complete/', views.inventory_complete, name='inventory_complete'),
    path('inventories/<int:pk>/action/<str:action>/', views.inventory_action, name='inventory_action'),
    # M2-2 调拨单
    path('movements/docs/', views.movement_list, name='movement_doc_list'),
    path('movements/docs/create/', views.movement_create, name='movement_doc_create'),
    path('movements/docs/<int:pk>/', views.movement_detail, name='movement_doc_detail'),
    path('movements/docs/<int:pk>/complete/', views.movement_complete, name='movement_doc_complete'),
    path('movements/docs/<int:pk>/action/<str:action>/', views.movement_action, name='movement_doc_action'),
    path('movements/docs/<int:pk>/confirm/', views.movement_confirm_create, name='movement_confirm_create'),
    path('movement-confirms/', views.movement_confirm_list, name='movement_confirm_list'),
    path('movement-confirms/<int:pk>/complete/', views.movement_confirm_complete, name='movement_confirm_complete'),
    # M2 主数据
    path('locators/', views.locator_list, name='locator_list'),
    path('locators/<int:pk>/update/', views.locator_update, name='locator_update'),
    path('lots/', views.lot_list, name='lot_list'),
    path('attribute-sets/', views.attribute_set_list, name='attribute_set_list'),
    path('attribute-instances/', views.attribute_instance_list, name='attribute_instance_list'),
    # M2-3 成本
    path('costs/', views.cost_list, name='cost_list'),
    path('cost-details/', views.cost_detail_list, name='cost_detail_list'),
    path('cost-reference/', views.cost_reference, name='cost_reference'),
    path('valuation/', views.inventory_valuation, name='inventory_valuation'),
    # M2-5 补货
    path('replenish/', views.replenish_list, name='replenish_list'),
    path('replenish/<int:pk>/', views.replenish_delete, name='replenish_delete'),
    path('replenish/run/', views.replenish_run, name='replenish_run'),
    path('replenish-suggestions/', views.replenish_suggestion_list, name='replenish_suggestion_list'),
    path('replenish-suggestions/<int:pk>/', views.replenish_suggestion_update, name='replenish_suggestion_update'),
    # M2-4 追溯
    path('trace/lot/<int:pk>/', views.trace_lot_view, name='trace_lot'),
    path('trace/serial/', views.trace_serial_view, name='trace_serial'),
    path('trace/document/', views.trace_document_view, name='trace_document'),
    # M2-6 仓库科目映射
    path('accounts/', views.warehouse_acct_list, name='warehouse_acct_list'),
]
