from django.urls import path
from . import views

urlpatterns = [
    path('api/cart/items/', views.cart_list, name='cart_list'),
    path('api/cart/add/', views.cart_add, name='cart_add'),
    path('api/cart/update/', views.cart_update, name='cart_update'),
    path('api/cart/remove/', views.cart_remove, name='cart_remove'),
    path('api/cart/remove_batch/', views.cart_remove_batch, name='cart_remove_batch'),
    path('api/cart/clear/', views.cart_clear, name='cart_clear'),
    path('api/cart/count/', views.cart_count, name='cart_count'),
]
