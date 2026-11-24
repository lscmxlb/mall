from django.urls import path
from . import views

urlpatterns = [
    # Public (authenticated)
    path('coupons/', views.coupon_list_available, name='coupon_list_available'),
    path('coupons/<int:coupon_id>/claim/', views.coupon_claim, name='coupon_claim'),
    path('coupons/my/', views.coupon_my_list, name='coupon_my_list'),
    path('coupons/<int:coupon_user_id>/calculate/', views.coupon_calculate, name='coupon_calculate'),
    path('coupons/<int:coupon_user_id>/share/', views.coupon_share_create, name='coupon_share_create'),
    path('coupons/share/<str:code>/claim/', views.coupon_share_claim, name='coupon_share_claim'),
    path('coupons/<int:coupon_user_id>/redeem-gift/', views.coupon_gift_redeem, name='coupon_gift_redeem'),
    # Admin
    path('coupons/admin/list/', views.coupon_admin_list, name='coupon_admin_list'),
    path('coupons/admin/create/', views.coupon_admin_create, name='coupon_admin_create'),
    path('coupons/admin/<int:pk>/update/', views.coupon_admin_update, name='coupon_admin_update'),
    path('coupons/admin/<int:pk>/delete/', views.coupon_admin_delete, name='coupon_admin_delete'),
    path('coupons/admin/usage-logs/', views.coupon_admin_usage_logs, name='coupon_admin_usage_logs'),
    path('coupons/admin/chains/', views.coupon_admin_chains, name='coupon_admin_chains'),
    path('coupons/admin/chains/create/', views.coupon_admin_chain_create, name='coupon_admin_chain_create'),
    path('coupons/admin/chains/<int:pk>/update/', views.coupon_admin_chain_update, name='coupon_admin_chain_update'),
    path('coupons/admin/chains/<int:pk>/delete/', views.coupon_admin_chain_delete, name='coupon_admin_chain_delete'),
    path('coupons/admin/issue/', views.coupon_admin_issue, name='coupon_admin_issue'),
    path('coupons/admin/chain-issue/', views.coupon_admin_chain_issue, name='coupon_admin_chain_issue'),
    path('coupons/admin/shares/', views.coupon_admin_shares, name='coupon_admin_shares'),
]
