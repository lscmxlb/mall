from django.urls import path
from . import views

urlpatterns = [
    # 商户管理（平台端）
    path('', views.merchant_list, name='merchant_list'),
    path('<int:pk>/', views.merchant_detail, name='merchant_detail'),
    path('create/', views.merchant_create, name='merchant_create'),
    path('<int:pk>/update/', views.merchant_update, name='merchant_update'),
    path('<int:pk>/suspend/', views.merchant_suspend, name='merchant_suspend'),
    path('<int:pk>/resume/', views.merchant_resume, name='merchant_resume'),

    # 入驻申请（平台端）
    path('applications/', views.application_list, name='application_list'),
    path('applications/<int:pk>/', views.application_detail, name='application_detail'),
    path('applications/<int:pk>/approve/', views.application_approve, name='application_approve'),
    path('applications/<int:pk>/reject/', views.application_reject, name='application_reject'),

    # 入驻申请（商户端）
    path('apply/', views.submit_application, name='submit_application'),

    # 商户员工
    path('<int:merchant_id>/staff/', views.merchant_staff_list, name='merchant_staff_list'),
    path('staff/<int:staff_id>/delete/', views.merchant_staff_delete, name='merchant_staff_delete'),

    # 商户类目
    path('categories/', views.merchant_category_list, name='merchant_category_list'),
    path('categories/manage/', views.merchant_category_manage, name='merchant_category_manage_list'),
    path('categories/manage/<int:pk>/', views.merchant_category_manage, name='merchant_category_manage'),
]
