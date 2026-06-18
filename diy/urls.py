from django.urls import path
from . import views

urlpatterns = [
    # Public
    path('diy/pages/', views.diy_page_list_public, name='diy_page_list_public'),
    path('diy/pages/<str:page_code>/', views.diy_page_detail_public, name='diy_page_detail_public'),
    # Admin
    path('diy/admin/pages/', views.diy_page_list, name='diy_page_list'),
    path('diy/admin/pages/create/', views.diy_page_create, name='diy_page_create'),
    path('diy/admin/pages/<int:pk>/update/', views.diy_page_update, name='diy_page_update'),
    path('diy/admin/pages/<int:pk>/delete/', views.diy_page_delete, name='diy_page_delete'),
    path('diy/admin/pages/<int:pk>/publish/', views.diy_page_publish, name='diy_page_publish'),
]
