from django.urls import path
from . import views_admin

urlpatterns = [
    path('api/admin/users/', views_admin.admin_user_list, name='admin_user_list'),
    path('api/admin/users/<int:pk>/', views_admin.admin_user_detail, name='admin_user_detail'),
    path('api/admin/users/<int:pk>/update/', views_admin.admin_user_update, name='admin_user_update'),
    path('api/admin/users/<int:pk>/toggle_status/', views_admin.admin_user_toggle_status, name='admin_user_toggle_status'),
    path('api/admin/users/<int:user_id>/addresses/', views_admin.admin_user_addresses, name='admin_user_addresses'),
    path('api/admin/users/<int:user_id>/addresses/create/', views_admin.admin_user_address_create, name='admin_user_address_create'),
    path('api/admin/users/<int:user_id>/addresses/<int:address_id>/update/', views_admin.admin_user_address_update, name='admin_user_address_update'),
    path('api/admin/users/<int:user_id>/addresses/<int:address_id>/delete/', views_admin.admin_user_address_delete, name='admin_user_address_delete'),
    path('api/admin/dashboard/', views_admin.admin_dashboard, name='admin_dashboard'),
]
