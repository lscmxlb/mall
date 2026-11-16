from django.urls import path

from . import views

urlpatterns = [
    path('formats/', views.format_list, name='print_format_list'),
    path('formats/create/', views.format_create, name='print_format_create'),
    path('formats/<int:pk>/', views.format_detail, name='print_format_detail'),
    path('formats/<int:pk>/update/', views.format_detail, name='print_format_update'),
    path('formats/<int:pk>/delete/', views.format_detail, name='print_format_delete'),

    path('render/pdf/', views.render_pdf, name='print_render_pdf'),
    path('render/html/', views.render_html, name='print_render_html'),
    path('render/excel/', views.render_excel, name='print_render_excel'),

    path('archives/', views.archive_list, name='print_archive_list'),
    path('archives/create/', views.archive_create, name='print_archive_create'),
    path('archives/<int:pk>/download/', views.archive_download, name='print_archive_download'),
]
