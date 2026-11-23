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

    # 考勤：班次 / 规则 / 节假日
    path('shifts/', views.shift_list, name='hr_shift_list'),
    path('shifts/create/', views.shift_create, name='hr_shift_create'),
    path('shifts/<int:pk>/', views.shift_detail, name='hr_shift_detail'),
    path('attendance-rule/', views.attendance_rule, name='hr_attendance_rule'),
    path('holidays/', views.holiday_list, name='hr_holiday_list'),
    path('holidays/create/', views.holiday_create, name='hr_holiday_create'),
    path('holidays/<int:pk>/delete/', views.holiday_delete, name='hr_holiday_delete'),

    # 排班 / 打卡 / 月度汇总
    path('shift-assignments/', views.shift_assignment_list,
         name='hr_shift_assignment_list'),
    path('shift-assignments/create/', views.shift_assignment_create,
         name='hr_shift_assignment_create'),
    path('shift-assignments/<int:pk>/', views.shift_assignment_detail,
         name='hr_shift_assignment_detail'),
    path('attendance/', views.attendance_list, name='hr_attendance_list'),
    path('attendance/punch/', views.attendance_punch, name='hr_attendance_punch'),
    path('attendance/generate/', views.attendance_generate,
         name='hr_attendance_generate'),
    path('attendance-summary/', views.attendance_summary_list,
         name='hr_attendance_summary_list'),
    path('attendance-summary/generate/', views.attendance_summary_generate,
         name='hr_attendance_summary_generate'),

    # 请假 / 加班
    path('leaves/', views.leave_list, name='hr_leave_list'),
    path('leaves/create/', views.leave_create, name='hr_leave_create'),
    path('leaves/<int:pk>/', views.leave_detail, name='hr_leave_detail'),
    path('leaves/<int:pk>/action/', views.leave_action, name='hr_leave_action'),
    path('overtimes/', views.overtime_list, name='hr_overtime_list'),
    path('overtimes/create/', views.overtime_create, name='hr_overtime_create'),
    path('overtimes/<int:pk>/action/', views.overtime_action, name='hr_overtime_action'),

    # 个税档案
    path('tax-profiles/', views.tax_profile_list, name='hr_tax_profile_list'),
    path('tax-profiles/<int:employee_id>/', views.tax_profile_detail,
         name='hr_tax_profile_detail'),
]
