from django.urls import path
from . import views_p2

urlpatterns = [
    # Spec Type
    path('<int:product_id>/spec-types/', views_p2.spec_type_list, name='spec_type_list'),
    path('<int:product_id>/spec-types/create/', views_p2.spec_type_create, name='spec_type_create'),
    path('spec-types/<int:pk>/delete/', views_p2.spec_type_delete, name='spec_type_delete'),
    # Spec Value
    path('spec-values/<int:spec_type_id>/create/', views_p2.spec_value_create, name='spec_value_create'),
    path('spec-values/<int:pk>/delete/', views_p2.spec_value_delete, name='spec_value_delete'),
    # SKU
    path('<int:product_id>/skus/', views_p2.sku_list, name='sku_list'),
    path('<int:product_id>/skus/save/', views_p2.sku_save, name='sku_save'),
    path('skus/<int:pk>/', views_p2.sku_delete, name='sku_delete'),
    path('skus/<int:pk>/inventory/', views_p2.sku_inventory_update, name='sku_inventory_update'),
]
