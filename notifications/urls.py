from django.urls import path
from . import views

urlpatterns = [
    # SMS logs (admin)
    path('sms/', views.sms_log_list, name='sms_log_list'),
    # Email logs (admin)
    path('email/', views.email_log_list, name='email_log_list'),
]
