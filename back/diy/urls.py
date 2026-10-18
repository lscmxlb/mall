from django.urls import path

from . import views

urlpatterns = [
    # Public
    path('pages/', views.diy_page_list_public, name='diy_page_list_public'),
    path('pages/<str:page_code>/', views.diy_page_detail_public, name='diy_page_detail_public'),
    # Admin
    path('admin/pages/', views.diy_page_list, name='diy_page_list'),
    path('admin/pages/create/', views.diy_page_create, name='diy_page_create'),
    path('admin/pages/<int:pk>/', views.diy_page_detail, name='diy_page_detail'),
    path('admin/pages/<int:pk>/update/', views.diy_page_update, name='diy_page_update'),
    path('admin/pages/<int:pk>/delete/', views.diy_page_delete, name='diy_page_delete'),
    path('admin/pages/<int:pk>/publish/', views.diy_page_publish, name='diy_page_publish'),
    path('admin/pages/<int:pk>/offline/', views.diy_page_offline, name='diy_page_offline'),
]
