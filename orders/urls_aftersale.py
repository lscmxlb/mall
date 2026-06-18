from django.urls import path
from . import views_aftersale

urlpatterns = [
    # 用户端
    path('api/aftersale/apply/', views_aftersale.aftersale_apply, name='aftersale_apply'),
    path('api/aftersale/list/', views_aftersale.aftersale_list, name='aftersale_list'),
    path('api/aftersale/<int:pk>/', views_aftersale.aftersale_detail, name='aftersale_detail'),
    path('api/aftersale/cancel/', views_aftersale.aftersale_cancel, name='aftersale_cancel'),
    # 管理端
    path('api/admin/aftersale/audit/', views_aftersale.admin_aftersale_audit, name='admin_aftersale_audit'),
    path('api/admin/aftersale/confirm_return/', views_aftersale.admin_aftersale_confirm_return, name='admin_aftersale_confirm_return'),
]
