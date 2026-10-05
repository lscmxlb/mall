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

    path('orders/<int:pk>/costs/', views.order_costs, name='production_order_costs'),
    path('orders/<int:pk>/costs/add/', views.order_cost_add, name='production_order_cost_add'),
    path('orders/<int:pk>/costs/<int:cost_id>/delete/', views.order_cost_delete,
         name='production_order_cost_delete'),
]
