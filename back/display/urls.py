from django.urls import path
from . import views

urlpatterns = [
    # Slides
    path('slides/', views.slide_list, name='slide_list'),
    path('admin/slides/', views.slide_list_admin, name='slide_list_admin'),
    path('admin/slides/create/', views.slide_create, name='slide_create'),
    path('admin/slides/<int:pk>/update/', views.slide_update, name='slide_update'),
    path('admin/slides/<int:pk>/delete/', views.slide_delete, name='slide_delete'),
    # Navigation
    path('navigation/', views.navigation_list, name='navigation_list'),
    path('admin/navigation/', views.navigation_list_admin, name='navigation_list_admin'),
    path('admin/navigation/create/', views.navigation_create, name='navigation_create'),
    path('admin/navigation/<int:pk>/update/', views.navigation_update, name='navigation_update'),
    path('admin/navigation/<int:pk>/delete/', views.navigation_delete, name='navigation_delete'),
    # QuickNav
    path('quick-nav/', views.quick_nav_list, name='quick_nav_list'),
    path('admin/quick-nav/create/', views.quick_nav_create, name='quick_nav_create'),
    path('admin/quick-nav/<int:pk>/update/', views.quick_nav_update, name='quick_nav_update'),
    path('admin/quick-nav/<int:pk>/delete/', views.quick_nav_delete, name='quick_nav_delete'),
]
