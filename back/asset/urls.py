from django.urls import path

from . import views

urlpatterns = [
    path('groups/', views.group_list, name='asset_group_list'),
    path('groups/create/', views.group_create, name='asset_group_create'),
    path('groups/<int:pk>/', views.group_detail, name='asset_group_detail'),
    path('groups/<int:pk>/update/', views.group_detail, name='asset_group_update'),
    path('groups/<int:pk>/delete/', views.group_detail, name='asset_group_delete'),

    path('assets/', views.asset_list, name='asset_list'),
    path('assets/create/', views.asset_create, name='asset_create'),
    path('assets/<int:pk>/', views.asset_detail, name='asset_detail'),
    path('assets/<int:pk>/update/', views.asset_detail, name='asset_update'),
    path('assets/<int:pk>/delete/', views.asset_detail, name='asset_delete'),
    path('assets/<int:pk>/activate/', views.asset_activate, name='asset_activate'),
    path('assets/<int:pk>/deliver/', views.asset_deliver, name='asset_deliver'),
    path('assets/<int:pk>/registrations/', views.asset_registrations,
         name='asset_registrations'),

    path('deliveries/', views.delivery_list, name='asset_delivery_list'),
    path('deliveries/<int:pk>/return/', views.delivery_return, name='asset_delivery_return'),

    path('depreciations/', views.depreciation_list, name='depreciation_list'),
    path('depreciations/preview/', views.depreciation_preview, name='depreciation_preview'),
    path('depreciations/create/', views.depreciation_create, name='depreciation_create'),
    path('depreciations/run/', views.depreciation_run_monthly, name='depreciation_run'),
    path('depreciations/<int:pk>/', views.depreciation_detail, name='depreciation_detail'),
    path('depreciations/<int:pk>/complete/', views.depreciation_complete,
         name='depreciation_complete'),
    path('depreciations/<int:pk>/void/', views.depreciation_void,
         name='depreciation_void'),
    path('depreciations/<int:pk>/delete/', views.depreciation_detail,
         name='depreciation_delete'),

    path('retirements/', views.retirement_list, name='retirement_list'),
    path('retirements/create/', views.retirement_create, name='retirement_create'),
    path('retirements/<int:pk>/', views.retirement_detail, name='retirement_detail'),
    path('retirements/<int:pk>/complete/', views.retirement_complete,
         name='retirement_complete'),
    path('retirements/<int:pk>/void/', views.retirement_void,
         name='retirement_void'),
    path('retirements/<int:pk>/delete/', views.retirement_detail, name='retirement_delete'),
]
