from django.urls import path

from . import views

urlpatterns = [
    path('', views.form_list_public, name='form_list_public'),
    path('<str:form_code>/', views.form_detail_public, name='form_detail_public'),
    path('<str:form_code>/submit/', views.form_submit, name='form_submit'),
]
