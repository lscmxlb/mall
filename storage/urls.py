from django.urls import path
from . import views

urlpatterns = [
    path('storage/admin/files/', views.file_list, name='file_list'),
    path('storage/admin/files/create/', views.file_create, name='file_create'),
    path('storage/admin/files/<int:pk>/delete/', views.file_delete, name='file_delete'),
]
