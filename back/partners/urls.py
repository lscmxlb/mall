from django.urls import path

from . import views

urlpatterns = [
    path('', views.partner_list, name='partner_list'),
    path('create/', views.partner_create, name='partner_create'),
    path('<int:pk>/', views.partner_detail, name='partner_detail'),
    path('<int:pk>/update/', views.partner_update, name='partner_update'),
    path('<int:pk>/delete/', views.partner_delete, name='partner_delete'),
]
