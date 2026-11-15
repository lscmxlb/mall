from django.urls import path

from . import views

urlpatterns = [
    path('uoms/', views.uom_list, name='uom_list'),
    path('uoms/create/', views.uom_create, name='uom_create'),
    path('uoms/<int:pk>/update/', views.uom_update, name='uom_update'),
    path('uoms/<int:pk>/delete/', views.uom_delete, name='uom_delete'),
    path('uom-conversions/', views.uom_conversion_list, name='uom_conversion_list'),
    path('uom-conversions/create/', views.uom_conversion_create, name='uom_conversion_create'),
    path('uom-conversions/<int:pk>/delete/', views.uom_conversion_delete,
         name='uom_conversion_delete'),
    path('currencies/', views.currency_list, name='currency_list'),
    path('currencies/create/', views.currency_create, name='currency_create'),
    path('currencies/<int:pk>/update/', views.currency_update, name='currency_update'),
    path('currencies/<int:pk>/delete/', views.currency_delete, name='currency_delete'),
    path('conversion-rates/', views.conversion_rate_list, name='conversion_rate_list'),
    path('conversion-rates/create/', views.conversion_rate_create, name='conversion_rate_create'),
    path('conversion-rates/<int:pk>/delete/', views.conversion_rate_delete,
         name='conversion_rate_delete'),
    path('fx/convert/', views.fx_convert, name='fx_convert'),
]
