from django.urls import path
from . import views

urlpatterns = [
    path('orders/', views.order_list, name='purchase_order_list'),
    path('orders/create/', views.order_create, name='purchase_order_create'),
    path('orders/<int:pk>/', views.order_detail, name='purchase_order_detail'),
    path('orders/<int:pk>/update/', views.order_update, name='purchase_order_update'),
    path('orders/<int:pk>/delete/', views.order_delete, name='purchase_order_delete'),
    path('orders/<int:pk>/confirm/', views.order_confirm, name='purchase_order_confirm'),
    path('orders/<int:pk>/receive/', views.order_receive, name='purchase_order_receive'),
    path('orders/<int:pk>/cancel/', views.order_cancel, name='purchase_order_cancel'),
    path('orders/<int:pk>/logs/', views.order_logs, name='purchase_order_logs'),
]
