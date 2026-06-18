from django.urls import path
from . import views_p1

urlpatterns = [
    # Config
    path('config/public/', views_p1.config_public_list, name='config_public_list'),
    path('config/', views_p1.config_list, name='config_list'),
    path('config/create/', views_p1.config_create, name='config_create'),
    path('config/<int:pk>/update/', views_p1.config_update, name='config_update'),
    path('config/<int:pk>/delete/', views_p1.config_delete, name='config_delete'),
]
