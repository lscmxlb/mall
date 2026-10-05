from django.urls import path

from . import views

urlpatterns = [
    path('', views.merchant_list, name='merchant_list'),
    path('create/', views.merchant_create, name='merchant_create'),
    path('assign-products/', views.merchant_assign_products, name='merchant_assign_products'),
    path('<int:pk>/', views.merchant_detail, name='merchant_detail'),
    path('<int:pk>/update/', views.merchant_update, name='merchant_update'),
    path('<int:pk>/delete/', views.merchant_delete, name='merchant_delete'),
    path('<int:pk>/approve/', views.merchant_approve, name='merchant_approve'),
    path('<int:pk>/reject/', views.merchant_reject, name='merchant_reject'),
    path('<int:pk>/suspend/', views.merchant_suspend, name='merchant_suspend'),
    path('<int:pk>/resume/', views.merchant_resume, name='merchant_resume'),
    path('<int:pk>/account/', views.merchant_account, name='merchant_account'),
]
