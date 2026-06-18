from django.urls import path
from . import views

urlpatterns = [
    # Stores
    path('list/', views.store_list, name='store_list'),
    path('admin/list/', views.store_list_admin, name='store_list_admin'),
    path('admin/create/', views.store_create, name='store_create'),
    path('admin/<int:pk>/update/', views.store_update, name='store_update'),
    path('admin/<int:pk>/delete/', views.store_delete, name='store_delete'),
]
