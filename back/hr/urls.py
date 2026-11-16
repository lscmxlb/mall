from django.urls import path

from . import views

urlpatterns = [
    path('categories/', views.category_list, name='hr_category_list'),
    path('categories/create/', views.category_create, name='hr_category_create'),
    path('categories/<int:pk>/', views.category_detail, name='hr_category_detail'),

    path('jobs/', views.job_list, name='hr_job_list'),
    path('jobs/create/', views.job_create, name='hr_job_create'),
    path('jobs/<int:pk>/', views.job_detail, name='hr_job_detail'),

    path('assignments/', views.assignment_list, name='hr_assignment_list'),
    path('assignments/create/', views.assignment_create, name='hr_assignment_create'),
    path('assignments/<int:pk>/', views.assignment_detail,
         name='hr_assignment_detail'),
    path('employees/', views.employee_list, name='hr_employee_list'),

    path('types/', views.type_list, name='hr_type_list'),
    path('types/create/', views.type_create, name='hr_type_create'),
    path('types/<int:pk>/', views.type_detail, name='hr_type_detail'),

    path('payrolls/', views.payroll_list, name='hr_payroll_list'),
    path('payrolls/generate/', views.payroll_generate, name='hr_payroll_generate'),
    path('payrolls/<int:pk>/', views.payroll_detail, name='hr_payroll_detail'),
    path('payrolls/<int:pk>/delete/', views.payroll_delete, name='hr_payroll_delete'),
    path('payrolls/<int:pk>/complete/', views.payroll_complete,
         name='hr_payroll_complete'),
    path('payrolls/<int:pk>/void/', views.payroll_void, name='hr_payroll_void'),
]
