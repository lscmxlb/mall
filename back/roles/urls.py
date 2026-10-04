from django.urls import path

from . import views

urlpatterns = [
    path('', views.role_list, name='role_list'),
    path('create/', views.role_create, name='role_create'),
    path('menus/', views.menu_list, name='menu_list'),
    path('menus/mine/', views.menu_tree_mine, name='menu_tree_mine'),
    path('user/<int:user_id>/roles/', views.user_roles, name='user_roles'),
    path('user/<int:user_id>/roles/update/', views.user_roles_update, name='user_roles_update'),
    path('<int:pk>/', views.role_detail, name='role_detail'),
    path('<int:pk>/update/', views.role_update, name='role_update'),
    path('<int:pk>/delete/', views.role_delete, name='role_delete'),
    path('<int:pk>/menus/', views.role_menus, name='role_menus'),
    path('<int:pk>/menus/update/', views.role_menus_update, name='role_menus_update'),
]
