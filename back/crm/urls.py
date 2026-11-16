from django.urls import path

from . import views

urlpatterns = [
    path('stages/', views.stage_list, name='crm_stage_list'),
    path('stages/<int:pk>/', views.stage_detail, name='crm_stage_detail'),
    path('sources/', views.source_list, name='crm_source_list'),

    path('leads/', views.lead_list, name='crm_lead_list'),
    path('leads/create/', views.lead_create, name='crm_lead_create'),
    path('leads/<int:pk>/', views.lead_detail, name='crm_lead_detail'),
    path('leads/<int:pk>/update/', views.lead_detail, name='crm_lead_update'),
    path('leads/<int:pk>/delete/', views.lead_detail, name='crm_lead_delete'),
    path('leads/<int:pk>/qualify/', views.lead_qualify, name='crm_lead_qualify'),
    path('leads/<int:pk>/convert/', views.lead_convert, name='crm_lead_convert'),
    path('leads/<int:pk>/lose/', views.lead_lose, name='crm_lead_lose'),

    path('opportunities/', views.opportunity_list, name='crm_opportunity_list'),
    path('opportunities/create/', views.opportunity_create, name='crm_opportunity_create'),
    path('opportunities/<int:pk>/', views.opportunity_detail, name='crm_opportunity_detail'),
    path('opportunities/<int:pk>/update/', views.opportunity_detail,
         name='crm_opportunity_update'),
    path('opportunities/<int:pk>/delete/', views.opportunity_detail,
         name='crm_opportunity_delete'),
    path('opportunities/<int:pk>/advance/', views.opportunity_advance,
         name='crm_opportunity_advance'),
    path('opportunities/<int:pk>/win/', views.opportunity_win, name='crm_opportunity_win'),
    path('opportunities/<int:pk>/lose/', views.opportunity_lose, name='crm_opportunity_lose'),
    path('opportunities/<int:pk>/quote/', views.opportunity_quote,
         name='crm_opportunity_quote'),
    path('opportunities/<int:pk>/contract/', views.opportunity_contract,
         name='crm_opportunity_contract'),
    path('funnel/', views.funnel, name='crm_funnel'),

    path('activities/', views.activity_list, name='crm_activity_list'),
    path('activities/<int:pk>/', views.activity_detail, name='crm_activity_detail'),
    path('activities/<int:pk>/complete/', views.activity_complete,
         name='crm_activity_complete'),
    path('activities/<int:pk>/cancel/', views.activity_cancel,
         name='crm_activity_cancel'),

    path('contracts/', views.contract_list, name='crm_contract_list'),
    path('contracts/<int:pk>/', views.contract_detail, name='crm_contract_detail'),
    path('contracts/<int:pk>/update/', views.contract_detail, name='crm_contract_update'),
    path('contracts/<int:pk>/delete/', views.contract_detail, name='crm_contract_delete'),
]
