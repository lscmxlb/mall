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
    # 应收（销售发票过账生成）
    path('receivables/', views.receivable_list, name='receivable_list'),
    path('receivables/<int:pk>/', views.receivable_detail, name='receivable_detail'),
    # 收付款（统一 Payment：收/付/预收/预付）
    path('payments/', views.payment_list, name='payment_list'),
    path('payments/<int:pk>/', views.payment_detail, name='payment_detail'),
    path('payments/<int:pk>/allocate/', views.payment_allocate, name='payment_allocate'),
    path('payments/<int:pk>/reverse/', views.payment_reverse, name='payment_reverse'),
    # 手工核销单（应收↔应付对冲）
    path('allocations/', views.allocation_list, name='allocation_list'),
    path('allocations/<int:pk>/', views.allocation_detail, name='allocation_detail'),
    # 银行 / 对账（M1-5）
    path('banks/', views.bank_list, name='bank_list'),
    path('bank-accounts/', views.bank_account_list, name='bank_account_list'),
    path('bank-accounts/<int:pk>/', views.bank_account_detail, name='bank_account_detail'),
    path('bank-statements/', views.bank_statement_list, name='bank_statement_list'),
    path('bank-statements/<int:pk>/', views.bank_statement_detail, name='bank_statement_detail'),
    path(
        'bank-statements/<int:pk>/auto-match/', views.bank_statement_auto_match,
        name='bank_statement_auto_match',
    ),
    path(
        'bank-statements/<int:pk>/lines/<int:line_id>/match/', views.bank_statement_line_match,
        name='bank_statement_line_match',
    ),
    path(
        'bank-statements/<int:pk>/lines/<int:line_id>/unmatch/', views.bank_statement_line_unmatch,
        name='bank_statement_line_unmatch',
    ),
    path(
        'bank-statements/<int:pk>/lines/<int:line_id>/ignore/', views.bank_statement_line_ignore,
        name='bank_statement_line_ignore',
    ),
    # 现金日记账
    path('cash-books/', views.cash_book_list, name='cash_book_list'),
    path('cash/', views.cash_list, name='cash_list'),
    path('cash/<int:pk>/', views.cash_detail, name='cash_detail'),
    path('cash/<int:pk>/action/', views.cash_action, name='cash_action'),
    # 税种 / 税组 / 申报（M1-5）
    path('taxes/', views.tax_list, name='tax_list'),
    path('taxes/<int:pk>/', views.tax_detail, name='tax_detail'),
    path('tax-categories/', views.tax_category_list, name='tax_category_list'),
    path('tax-declarations/', views.tax_declaration_list, name='tax_declaration_list'),
    path(
        'tax-declarations/summary/', views.tax_summary, name='tax_declaration_summary',
    ),
    path(
        'tax-declarations/<int:pk>/', views.tax_declaration_detail,
        name='tax_declaration_detail',
    ),
    path(
        'tax-declarations/<int:pk>/file/', views.tax_declaration_file,
        name='tax_declaration_file',
    ),
    # 账龄 / 催收（M1-6）
    path('reports/aging/', views.aging_report_view, name='aging_report'),
    path('dunnings/', views.dunning_list, name='dunning_list'),
    path('dunnings/create/', views.dunning_create, name='dunning_create'),
    path('dunnings/<int:pk>/', views.dunning_detail, name='dunning_detail'),
    path('dunning-runs/', views.dunning_run_list, name='dunning_run_list'),
    path('dunning-runs/<int:pk>/', views.dunning_run_detail, name='dunning_run_detail'),
    path('dunning-runs/<int:pk>/letter/', views.dunning_run_letter, name='dunning_run_letter'),
    # 账期（M3）
    path('payment-terms/', views.payment_term_list, name='payment_term_list'),
    path('payment-terms/create/', views.payment_term_create, name='payment_term_create'),
    path('payment-terms/<int:pk>/', views.payment_term_detail, name='payment_term_detail'),
    path('payment-terms/<int:pk>/update/', views.payment_term_update, name='payment_term_update'),
    path('payment-terms/<int:pk>/delete/', views.payment_term_delete, name='payment_term_delete'),
    # 专款基金（M1-8）
    path('funds/', views.fund_list, name='fund_list'),
    path('funds/<int:pk>/', views.fund_detail, name='fund_detail'),
    path('funds/<int:pk>/action/', views.fund_action, name='fund_action'),
    path('funds/<int:pk>/usages/', views.fund_usages, name='fund_usages'),
]
