from django.urls import path

from . import views, views_inventory, views_reports

urlpatterns = [
    path('bootstrap/', views.bootstrap, name='mobile_erp_bootstrap'),
    path('badges/', views.badges, name='mobile_erp_badges'),
    path('scan/resolve/', views.scan_resolve, name='mobile_erp_scan_resolve'),
    # M5-4 库存查询与扫码出入库
    path('inventory/warehouses/', views_inventory.inventory_warehouses,
         name='mobile_erp_inventory_warehouses'),
    path('inventory/locators/', views_inventory.inventory_locators,
         name='mobile_erp_inventory_locators'),
    path('inventory/lots/', views_inventory.inventory_lots,
         name='mobile_erp_inventory_lots'),
    path('inventory/stock/', views_inventory.inventory_stock,
         name='mobile_erp_inventory_stock'),
    path('inventory/summary/', views_inventory.inventory_summary,
         name='mobile_erp_inventory_summary'),
    path('inventory/inout/', views_inventory.inventory_quick_inout,
         name='mobile_erp_inventory_inout'),
    # M5-4 经营报表
    path('reports/summary/', views_reports.report_summary,
         name='mobile_erp_report_summary'),
]
