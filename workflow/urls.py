from django.urls import path, include
from . import views

app_name = 'workflow'

urlpatterns = [
    # 审批流程管理
    path('flows/', views.approval_flow_list, name='flow_list'),
    path('flows/<int:pk>/', views.approval_flow_detail, name='flow_detail'),
    path('flows/create/', views.create_approval_flow, name='create_flow'),
    
    # 审批记录管理
    path('records/', views.approval_record_list, name='record_list'),
    path('records/<int:pk>/', views.approval_record_detail, name='record_detail'),
    
    # 审批操作
    path('submit/<int:content_type_id>/<int:object_id>/', views.submit_for_approval, name='submit_approval'),
    path('approve/<int:record_id>/', views.approve_request, name='approve'),
    path('reject/<int:record_id>/', views.reject_request, name='reject'),
    
    # API路由（通过主项目urls.py引入）
]