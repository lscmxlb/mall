from django.urls import path

from . import views

urlpatterns = [
    path('admin/list/', views.form_list, name='form_list'),
    path('admin/create/', views.form_create, name='form_create'),
    path('admin/<int:pk>/', views.form_detail, name='form_detail'),
    path('admin/<int:pk>/status/', views.form_set_status, name='form_set_status'),
    path('admin/<int:pk>/delete/', views.form_delete, name='form_delete'),
    path('admin/<int:form_id>/submissions/', views.form_submissions, name='form_submissions'),
    path('admin/submissions/<int:pk>/delete/', views.form_submission_delete, name='form_submission_delete'),
]
