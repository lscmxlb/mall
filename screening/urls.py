from django.urls import path
from . import views

urlpatterns = [
    path('screening/prices/', views.screening_price_list, name='screening_price_list'),
    path('screening/admin/prices/', views.screening_price_admin_list, name='screening_price_admin_list'),
    path('screening/admin/prices/create/', views.screening_price_create, name='screening_price_create'),
    path('screening/admin/prices/<int:pk>/update/', views.screening_price_update, name='screening_price_update'),
    path('screening/admin/prices/<int:pk>/delete/', views.screening_price_delete, name='screening_price_delete'),
]
