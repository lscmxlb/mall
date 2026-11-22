from django.urls import path
from . import views

urlpatterns = [
    path('', views.article_list, name='article_list'),
    path('create/', views.article_create, name='article_create'),
    path('<int:pk>/', views.article_detail, name='article_detail'),
    path('<int:pk>/update/', views.article_update, name='article_update'),
    path('<int:pk>/delete/', views.article_delete, name='article_delete'),
    path('<int:article_id>/comments/', views.article_comments, name='article_comments'),
    path('<int:article_id>/comments/create/', views.article_comment_create, name='article_comment_create'),
    path('comments/<int:pk>/status/', views.article_comment_status, name='article_comment_status'),
    path('comments/<int:pk>/delete/', views.article_comment_delete, name='article_comment_delete'),
]