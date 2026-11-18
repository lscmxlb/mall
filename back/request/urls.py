from django.urls import path

from . import views

urlpatterns = [
    path('types/', views.type_list, name='request_type_list'),
    path('types/create/', views.type_create, name='request_type_create'),
    path('types/<int:pk>/', views.type_detail, name='request_type_detail'),

    path('tickets/', views.ticket_list, name='request_ticket_list'),
    path('tickets/create/', views.ticket_create, name='request_ticket_create'),
    path('tickets/from-email/', views.ticket_from_email, name='request_ticket_from_email'),
    path('tickets/from-aftersale/', views.ticket_from_aftersale,
         name='request_ticket_from_aftersale'),
    path('tickets/stats/', views.ticket_stats, name='request_ticket_stats'),
    path('tickets/sla-scan/', views.ticket_sla_scan, name='request_ticket_sla_scan'),
    path('tickets/<int:pk>/', views.ticket_detail, name='request_ticket_detail'),
    path('tickets/<int:pk>/assign/', views.ticket_assign, name='request_ticket_assign'),
    path('tickets/<int:pk>/updates/', views.ticket_updates, name='request_ticket_updates'),
    path('tickets/<int:pk>/resolve/', views.ticket_resolve, name='request_ticket_resolve'),
    path('tickets/<int:pk>/close/', views.ticket_close, name='request_ticket_close'),
    path('tickets/<int:pk>/cancel/', views.ticket_cancel, name='request_ticket_cancel'),
    path('tickets/<int:pk>/escalate/', views.ticket_escalate,
         name='request_ticket_escalate'),
    path('tickets/<int:pk>/link-aftersale/', views.ticket_link_aftersale,
         name='request_ticket_link_aftersale'),
    path('tickets/<int:pk>/to-aftersale/', views.ticket_to_aftersale,
         name='request_ticket_to_aftersale'),
]
