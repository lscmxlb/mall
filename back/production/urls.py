from django.urls import path

from . import views

urlpatterns = [
    path('boms/', views.bom_list, name='bom_list'),
    path('boms/create/', views.bom_create, name='bom_create'),
    path('boms/requirements/', views.bom_requirements, name='bom_requirements'),
    path('boms/<int:pk>/', views.bom_detail, name='bom_detail'),
    path('boms/<int:pk>/update/', views.bom_update, name='bom_update'),
    path('boms/<int:pk>/activate/', views.bom_activate, name='bom_activate'),
    path('boms/<int:pk>/delete/', views.bom_delete, name='bom_delete'),
]
