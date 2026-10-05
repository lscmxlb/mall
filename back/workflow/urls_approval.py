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
]
