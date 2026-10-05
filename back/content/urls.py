from django.urls import path
from . import views

urlpatterns = [
    # Category
    path('categories/', views.category_list, name='category_list'),
    path('categories/flat/', views.category_all_flat, name='category_all_flat'),
    path('categories/create/', views.category_create, name='category_create'),
    path('categories/<int:pk>/update/', views.category_update, name='category_update'),
    path('categories/<int:pk>/delete/', views.category_delete, name='category_delete'),
    # Tag
    path('tags/', views.tag_list, name='tag_list'),
    path('tags/create/', views.tag_create, name='tag_create'),
    path('tags/<int:pk>/delete/', views.tag_delete, name='tag_delete'),
    # MediaFile
    path('media/', views.media_upload, name='media_upload'),
]
