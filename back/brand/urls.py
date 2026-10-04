from django.urls import path
from . import views

urlpatterns = [
    # Brand categories (admin only)
    path('categories/', views.brand_category_list, name='brand_category_list'),
    path('categories/create/', views.brand_category_create, name='brand_category_create'),
    # Brands
    path('list/', views.brand_list, name='brand_list'),
    path('create/', views.brand_create, name='brand_create'),
    path('<int:pk>/update/', views.brand_update, name='brand_update'),
    path('<int:pk>/delete/', views.brand_delete, name='brand_delete'),
]
