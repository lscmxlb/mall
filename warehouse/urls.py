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
]
