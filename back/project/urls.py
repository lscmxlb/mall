from django.urls import path

from . import views

urlpatterns = [
    path('projects/', views.project_list, name='project_list'),
    path('projects/create/', views.project_create, name='project_create'),
    path('projects/<int:pk>/', views.project_detail, name='project_detail'),
    path('projects/<int:pk>/update/', views.project_update, name='project_update'),
    path('projects/<int:pk>/delete/', views.project_delete, name='project_delete'),
    path('projects/<int:pk>/summary/', views.project_summary, name='project_summary'),
    path('projects/<int:pk>/phases/', views.project_phases, name='project_phases'),
    path('projects/<int:pk>/lines/', views.project_lines, name='project_lines'),
    path('projects/<int:pk>/<str:action>/', views.project_transition, name='project_transition'),

    path('phases/<int:pk>/', views.phase_detail, name='phase_detail'),
    path('phases/<int:pk>/delete/', views.phase_detail, name='phase_delete'),
    path('phases/<int:pk>/tasks/', views.phase_tasks, name='phase_tasks'),
    path('tasks/<int:pk>/', views.task_detail, name='task_detail'),
    path('tasks/<int:pk>/delete/', views.task_detail, name='task_delete'),
    path('lines/<int:pk>/delete/', views.project_line_detail, name='project_line_delete'),

    path('issues/', views.issue_list, name='project_issue_list'),
    path('issues/create/', views.issue_create, name='project_issue_create'),
    path('issues/<int:pk>/', views.issue_detail, name='project_issue_detail'),
    path('issues/<int:pk>/update/', views.issue_update, name='project_issue_update'),
    path('issues/<int:pk>/delete/', views.issue_delete, name='project_issue_delete'),
    path('issues/<int:pk>/<str:action>/', views.issue_action, name='project_issue_action'),

    path('expense-types/', views.expense_type_list, name='expense_type_list'),
    path('expense-types/create/', views.expense_type_create, name='expense_type_create'),
    path('expense-types/<int:pk>/', views.expense_type_detail, name='expense_type_detail'),
    path('expense-types/<int:pk>/update/', views.expense_type_detail, name='expense_type_update'),
    path('expense-types/<int:pk>/delete/', views.expense_type_detail, name='expense_type_delete'),

    path('time-expenses/', views.time_expense_list, name='time_expense_list'),
    path('time-expenses/create/', views.time_expense_create, name='time_expense_create'),
    path('time-expenses/<int:pk>/', views.time_expense_detail, name='time_expense_detail'),
    path('time-expenses/<int:pk>/update/', views.time_expense_update, name='time_expense_update'),
    path('time-expenses/<int:pk>/delete/', views.time_expense_delete,
         name='time_expense_delete'),
    path('time-expenses/<int:pk>/<str:action>/', views.time_expense_action,
         name='time_expense_action'),
]
