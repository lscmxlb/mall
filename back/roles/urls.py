from django.urls import path

from . import views

urlpatterns = [
    path('', views.role_list, name='role_list'),
    path('create/', views.role_create, name='role_create'),
    path('menus/', views.menu_list, name='menu_list'),
    path('menus/mine/', views.menu_tree_mine, name='menu_tree_mine'),
    path('user/<int:user_id>/roles/', views.user_roles, name='user_roles'),
    path('user/<int:user_id>/roles/update/', views.user_roles_update, name='user_roles_update'),
    path('orgs/', views.org_list, name='org_list'),
    path('orgs/create/', views.org_create, name='org_create'),
    path('orgs/<int:pk>/update/', views.org_update, name='org_update'),
    path('orgs/<int:pk>/delete/', views.org_delete, name='org_delete'),
    path('depts/', views.dept_list, name='dept_list'),
    path('depts/create/', views.dept_create, name='dept_create'),
    path('depts/<int:pk>/update/', views.dept_update, name='dept_update'),
    path('depts/<int:pk>/delete/', views.dept_delete, name='dept_delete'),
    path('staff/', views.staff_list, name='staff_list'),
    path('staff/<int:user_id>/scope/', views.staff_scope_update, name='staff_scope_update'),
    path('<int:pk>/scope/', views.role_scope_update, name='role_scope_update'),
    path('<int:pk>/', views.role_detail, name='role_detail'),
    path('<int:pk>/update/', views.role_update, name='role_update'),
    path('<int:pk>/delete/', views.role_delete, name='role_delete'),
    path('<int:pk>/menus/', views.role_menus, name='role_menus'),
    path('<int:pk>/menus/update/', views.role_menus_update, name='role_menus_update'),
]
