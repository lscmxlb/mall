from django.urls import path
from . import views

urlpatterns = [
    # Stores（C 端）
    path('list/', views.store_list, name='store_list'),
    path('<int:pk>/', views.store_detail, name='store_detail'),
    path('<int:pk>/products/<int:product_id>/', views.store_product_detail, name='store_product_detail'),

    # Stores（管理端）
    path('admin/list/', views.store_list_admin, name='store_list_admin'),
    path('admin/create/', views.store_create, name='store_create'),
    path('admin/<int:pk>/update/', views.store_update, name='store_update'),
    path('admin/<int:pk>/delete/', views.store_delete, name='store_delete'),

    # 门店商品（StoreListing）
    path('admin/<int:pk>/products/', views.store_listings_admin, name='store_listings_admin'),
    path('admin/<int:pk>/listings/toggle/', views.store_listing_toggle, name='store_listing_toggle'),

    # 门店订单
    path('admin/orders/', views.store_orders_admin, name='store_orders_admin'),
]
