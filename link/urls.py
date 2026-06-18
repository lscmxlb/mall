from django.urls import path
from . import views

urlpatterns = [
    path('links/', views.link_list_public, name='link_list_public'),
    path('links/admin/list/', views.link_admin_list, name='link_admin_list'),
    path('links/admin/create/', views.link_admin_create, name='link_admin_create'),
    path('links/admin/<int:pk>/update/', views.link_admin_update, name='link_admin_update'),
    path('links/admin/<int:pk>/delete/', views.link_admin_delete, name='link_admin_delete'),
]
