from django.urls import path
from . import views

urlpatterns = [
    # Express (public list)
    path('list/', views.express_list, name='express_list'),
    # Admin endpoints
    path('admin/list/', views.express_list_admin, name='express_list_admin'),
    path('admin/create/', views.express_create, name='express_create'),
    path('admin/<int:pk>/update/', views.express_update, name='express_update'),
    path('admin/<int:pk>/delete/', views.express_delete, name='express_delete'),
]
