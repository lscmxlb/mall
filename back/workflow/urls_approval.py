from django.urls import path

from . import views_approval

urlpatterns = [
    path('approval-policies/', views_approval.policy_list, name='approval_policy_list'),
    path('approval-policies/create/', views_approval.policy_create, name='approval_policy_create'),
    path('approval-policies/<int:pk>/', views_approval.policy_detail, name='approval_policy_detail'),
    path('approval-policies/<int:pk>/update/', views_approval.policy_update, name='approval_policy_update'),
    path('approval-policies/<int:pk>/delete/', views_approval.policy_delete, name='approval_policy_delete'),
    path('approvals/', views_approval.approval_list, name='approval_list'),
    path('approvals/<int:pk>/', views_approval.approval_detail, name='approval_detail'),
    path('approvals/<int:pk>/approve/', views_approval.approval_approve, name='approval_approve'),
    path('approvals/<int:pk>/reject/', views_approval.approval_reject, name='approval_reject'),
    path('approvals/<int:pk>/add-sign/', views_approval.approval_add_sign,
         name='approval_add_sign'),
    path('approvals/<int:pk>/reassign/', views_approval.approval_reassign,
         name='approval_reassign'),
    path('approvals/<int:pk>/return-to/', views_approval.approval_return_to,
         name='approval_return_to'),
    # 企业微信审批对接
    path('wecom/settings/', views_approval.wecom_setting_list, name='wecom_setting_list'),
    path('wecom/settings/<int:pk>/update/', views_approval.wecom_setting_update, name='wecom_setting_update'),
    path('wecom/syncs/', views_approval.wecom_sync_list, name='wecom_sync_list'),
    path('wecom/callback/', views_approval.wecom_callback, name='wecom_callback'),
    # 审批流配置（P2-5，随审批策略配置单元，经 workflow:policy:* 授权）
    path('flows/', views_approval.flow_list, name='workflow_flow_list'),
    path('flows/create/', views_approval.flow_create, name='workflow_flow_create'),
    path('flows/<int:pk>/update/', views_approval.flow_update, name='workflow_flow_update'),
    path('flows/<int:pk>/delete/', views_approval.flow_delete, name='workflow_flow_delete'),
]
