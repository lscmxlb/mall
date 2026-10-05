from django.urls import path
from . import views

urlpatterns = [
    path('', views.product_list, name='product_list'),
    path('create/', views.product_create, name='product_create'),
    path('<int:pk>/', views.product_detail, name='product_detail'),
    path('<int:pk>/update/', views.product_update, name='product_update'),
    path('<int:pk>/delete/', views.product_delete, name='product_delete'),
    path('<int:pk>/listing/', views.product_listing_update, name='product_listing_update'),
    path('<int:pk>/listing/on-sale/', views.product_listing_on_sale, name='product_listing_on_sale'),
    path('<int:pk>/listing/off-sale/', views.product_listing_off_sale, name='product_listing_off_sale'),
    path('categories/', views.product_categories, name='product_categories'),
    path('<int:product_id>/images/', views.product_images, name='product_images'),
    path('<int:product_id>/images/create/', views.product_image_create, name='product_image_create'),
    path('<int:product_id>/images/<int:image_id>/update/', views.product_image_update, name='product_image_update'),
    path('<int:product_id>/images/<int:image_id>/delete/', views.product_image_delete, name='product_image_delete'),
]