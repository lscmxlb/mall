"""财务会计 URL（/api/accounting/）。"""
from django.urls import path

from . import views

urlpatterns = [
    path('accounts/', views.account_list, name='accounting_account_list'),
    path('accounts/create/', views.account_create, name='accounting_account_create'),
    path('accounts/<int:pk>/', views.account_detail, name='accounting_account_detail'),
    path('schemas/', views.schema_list, name='accounting_schema_list'),
    path('schemas/create/', views.schema_create, name='accounting_schema_create'),
    path('schemas/<int:pk>/', views.schema_detail, name='accounting_schema_detail'),
    path('schemas/<int:pk>/defaults/', views.schema_defaults, name='accounting_schema_defaults'),
    path('periods/', views.period_list, name='accounting_period_list'),
    path('periods/ensure-year/', views.period_ensure_year, name='accounting_period_ensure_year'),
    path('periods/<int:pk>/', views.period_detail, name='accounting_period_detail'),
    path('periods/<int:pk>/action/', views.period_action, name='accounting_period_action'),
    path('periods/<int:pk>/controls/', views.period_control_set, name='accounting_period_control'),
    path('journals/', views.journal_list, name='accounting_journal_list'),
    path('journals/create/', views.journal_create, name='accounting_journal_create'),
    path('journals/<int:pk>/', views.journal_detail, name='accounting_journal_detail'),
    path('journals/<int:pk>/action/', views.journal_action, name='accounting_journal_action'),
    path('journals/<int:pk>/repost/', views.journal_repost, name='accounting_journal_repost'),
    path('journal-batches/', views.journal_batch_list, name='accounting_journal_batch_list'),
    path('journal-batches/create/', views.journal_batch_create, name='accounting_journal_batch_create'),
    path('invoices/', views.invoice_list, name='accounting_invoice_list'),
    path('invoices/create/', views.invoice_create, name='accounting_invoice_create'),
    path('invoices/<int:pk>/', views.invoice_detail, name='accounting_invoice_detail'),
    path('invoices/<int:pk>/action/', views.invoice_action, name='accounting_invoice_action'),
    path('invoices/<int:pk>/repost/', views.invoice_repost, name='accounting_invoice_repost'),
    path('ledger/summary/', views.ledger_summary, name='accounting_ledger_summary'),
    path('ledger/lines/', views.ledger_detail, name='accounting_ledger_detail'),
    path('reports/trial-balance/', views.report_trial_balance, name='accounting_report_trial_balance'),
    path('reports/balance-sheet/', views.report_balance_sheet, name='accounting_report_balance_sheet'),
    path('reports/income-statement/', views.report_income_statement, name='accounting_report_income_statement'),
    path('periods/<int:pk>/closing/', views.period_close_with_checks, name='accounting_period_closing'),
    path('year-end/', views.year_end_close, name='accounting_year_end'),
]
