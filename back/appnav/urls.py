from django.urls import path
from . import views

urlpatterns = [
    # Public
    path('tabbar/', views.app_tabbar_list, name='app_tabbar_list'),
    path('home/', views.app_home_nav_list, name='app_home_nav_list'),
    path('center/', views.app_center_nav_list, name='app_center_nav_list'),
    # Admin - Tabbar
    path('admin/tabbar/', views.app_tabbar_admin_list, name='app_tabbar_admin_list'),
    path('admin/tabbar/create/', views.app_tabbar_create, name='app_tabbar_create'),
    path('admin/tabbar/<int:pk>/update/', views.app_tabbar_update, name='app_tabbar_update'),
    path('admin/tabbar/<int:pk>/delete/', views.app_tabbar_delete, name='app_tabbar_delete'),
    # Admin - HomeNav
    path('admin/home/', views.app_home_nav_admin_list, name='app_home_nav_admin_list'),
    path('admin/home/create/', views.app_home_nav_create, name='app_home_nav_create'),
    path('admin/home/<int:pk>/update/', views.app_home_nav_update, name='app_home_nav_update'),
    path('admin/home/<int:pk>/delete/', views.app_home_nav_delete, name='app_home_nav_delete'),
    # Admin - CenterNav
    path('admin/center/', views.app_center_nav_admin_list, name='app_center_nav_admin_list'),
    path('admin/center/create/', views.app_center_nav_create, name='app_center_nav_create'),
    path('admin/center/<int:pk>/update/', views.app_center_nav_update, name='app_center_nav_update'),
    path('admin/center/<int:pk>/delete/', views.app_center_nav_delete, name='app_center_nav_delete'),
]
