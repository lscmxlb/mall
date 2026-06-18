from django.urls import path
from . import views

urlpatterns = [
    # Search history
    path('search/record/', views.search_record, name='search_record'),
    path('search/history/', views.search_history_list, name='search_history_list'),
    path('search/history/clear/', views.search_history_clear, name='search_history_clear'),
    path('search/hot/', views.hot_search_list, name='hot_search_list'),
    # Browse history
    path('browse/history/', views.browse_history_list, name='browse_history_list'),
    path('browse/history/clear/', views.browse_history_clear, name='browse_history_clear'),
    # Messages
    path('messages/', views.message_list, name='message_list'),
    path('messages/<int:pk>/', views.message_detail, name='message_detail'),
    path('messages/mark-read/', views.message_mark_read, name='message_mark_read'),
    path('messages/clear/', views.message_clear, name='message_clear'),
]
