from django.urls import path

from . import views

urlpatterns = [
    path('measures/', views.measure_list, name='perf_measure_list'),
    path('measures/create/', views.measure_create, name='perf_measure_create'),
    path('measures/<int:pk>/', views.measure_detail, name='perf_measure_detail'),

    path('goals/', views.goal_list, name='perf_goal_list'),
    path('goals/create/', views.goal_create, name='perf_goal_create'),
    path('goals/<int:pk>/', views.goal_detail, name='perf_goal_detail'),

    path('ratios/', views.ratio_list, name='perf_ratio_list'),
    path('ratios/create/', views.ratio_create, name='perf_ratio_create'),
    path('ratios/<int:pk>/', views.ratio_detail, name='perf_ratio_detail'),

    path('benchmarks/', views.benchmark_list, name='perf_benchmark_list'),
    path('benchmarks/create/', views.benchmark_create, name='perf_benchmark_create'),
    path('benchmarks/<int:pk>/', views.benchmark_detail, name='perf_benchmark_detail'),

    path('achievements/', views.achievement_list, name='perf_achievement_list'),

    path('reports/', views.report_list, name='perf_report_list'),
    path('reports/create/', views.report_create, name='perf_report_create'),
    path('reports/<int:pk>/', views.report_detail, name='perf_report_detail'),
    path('reports/<int:pk>/complete/', views.report_complete, name='perf_report_complete'),

    path('criteria/', views.criteria_list, name='perf_criteria_list'),
    path('criteria/create/', views.criteria_create, name='perf_criteria_create'),
    path('criteria/<int:pk>/', views.criteria_detail, name='perf_criteria_detail'),

    path('sla-goals/', views.sla_goal_list, name='perf_sla_goal_list'),
    path('sla-goals/create/', views.sla_goal_create, name='perf_sla_goal_create'),
    path('sla-goals/<int:pk>/', views.sla_goal_detail, name='perf_sla_goal_detail'),

    path('sla-measures/', views.sla_measure_list, name='perf_sla_measure_list'),
    path('stats/', views.perf_stats, name='perf_stats'),
]
