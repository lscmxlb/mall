from django.urls import path
from . import views

urlpatterns = [
    # 会计档案与开账（建账向导，admin only）
    path('accounting-profile/', views.accounting_profile, name='accounting_profile'),
    path('accounting-profile/open/', views.accounting_open, name='accounting_open'),
    path('tax-rates/', views.tax_rate_list, name='tax_rate_list'),
    # 期初余额（开账前可增删）
    path('opening/inventory/', views.opening_inventory, name='opening_inventory'),
    path('opening/inventory/<int:pk>/', views.opening_inventory_delete, name='opening_inventory_delete'),
    path('opening/receivable-payable/', views.opening_receivable_payable, name='opening_receivable_payable'),
    path('opening/receivable-payable/<int:pk>/', views.opening_receivable_payable_delete, name='opening_receivable_payable_delete'),
    path('opening/fund/', views.opening_fund, name='opening_fund'),
    path('opening/fund/<int:pk>/', views.opening_fund_delete, name='opening_fund_delete'),
    # 应付与付款（D9）
    path('payables/', views.payable_list, name='payable_list'),
    path('payables/<int:pk>/', views.payable_detail, name='payable_detail'),
    path('payables/<int:pk>/pay/', views.payable_pay, name='payable_pay'),
    path('payables/<int:pk>/payments/', views.payable_payments, name='payable_payments'),
    path('payments/', views.payment_list, name='payment_list'),
]
