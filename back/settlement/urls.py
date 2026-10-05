from django.urls import path

from . import views

urlpatterns = [
    # 抽佣规则
    path('commission-rules/', views.commission_rule_collection, name='commission_rule_list'),
    path('commission-rules/<int:pk>/', views.commission_rule_detail, name='commission_rule_detail'),

    # 结算单
    path('settlements/', views.settlement_list, name='settlement_list'),
    path('settlements/generate/', views.settlement_generate, name='settlement_generate'),
    path('settlements/<int:pk>/', views.settlement_detail, name='settlement_detail'),
    path('settlements/<int:pk>/confirm/', views.settlement_confirm, name='settlement_confirm'),
    path('settlements/<int:pk>/pay/', views.settlement_pay, name='settlement_pay'),

    # 结算台账流水
    path('transactions/', views.transaction_list, name='settlement_entry_list'),
]
