from django.urls import path
from . import views

urlpatterns = [
    # Public
    path('appnav/tabbar/', views.app_tabbar_list, name='app_tabbar_list'),
    path('appnav/home/', views.app_home_nav_list, name='app_home_nav_list'),
    path('appnav/center/', views.app_center_nav_list, name='app_center_nav_list'),
    # Admin - Tabbar
    path('appnav/admin/tabbar/', views.app_tabbar_admin_list, name='app_tabbar_admin_list'),
    path('appnav/admin/tabbar/create/', views.app_tabbar_create, name='app_tabbar_create'),
    path('appnav/admin/tabbar/<int:pk>/update/', views.app_tabbar_update, name='app_tabbar_update'),
    path('appnav/admin/tabbar/<int:pk>/delete/', views.app_tabbar_delete, name='app_tabbar_delete'),
    # Admin - HomeNav
    path('appnav/admin/home/', views.app_home_nav_admin_list, name='app_home_nav_admin_list'),
    path('appnav/admin/home/create/', views.app_home_nav_create, name='app_home_nav_create'),
    path('appnav/admin/home/<int:pk>/update/', views.app_home_nav_update, name='app_home_nav_update'),
    path('appnav/admin/home/<int:pk>/delete/', views.app_home_nav_delete, name='app_home_nav_delete'),
    # Admin - CenterNav
    path('appnav/admin/center/', views.app_center_nav_admin_list, name='app_center_nav_admin_list'),
    path('appnav/admin/center/create/', views.app_center_nav_create, name='app_center_nav_create'),
    path('appnav/admin/center/<int:pk>/update/', views.app_center_nav_update, name='app_center_nav_update'),
    path('appnav/admin/center/<int:pk>/delete/', views.app_center_nav_delete, name='app_center_nav_delete'),
]
