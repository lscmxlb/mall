from django.urls import path
from . import views

urlpatterns = [
    # Public
    path('form/list/', views.form_list_public, name='form_list_public'),
    path('form/<str:form_code>/', views.form_detail_public, name='form_detail_public'),
    path('form/<str:form_code>/submit/', views.form_submit, name='form_submit'),
    # Admin
    path('form/admin/list/', views.form_list, name='form_list'),
    path('form/admin/create/', views.form_create, name='form_create'),
    path('form/admin/<int:pk>/update/', views.form_update, name='form_update'),
    path('form/admin/<int:pk>/delete/', views.form_delete, name='form_delete'),
    path('form/admin/<int:form_id>/submissions/', views.form_submissions, name='form_submissions'),
    path('form/admin/submissions/<int:pk>/delete/', views.form_submission_delete, name='form_submission_delete'),
]
