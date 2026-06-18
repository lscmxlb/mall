from django.urls import path
from . import views_p1

urlpatterns = [
    # Spec template
    path('spec-templates/', views_p1.spec_template_list, name='spec_template_list'),
    path('spec-templates/create/', views_p1.spec_template_create, name='spec_template_create'),
    path('spec-templates/<int:pk>/delete/', views_p1.spec_template_delete, name='spec_template_delete'),
    # Params template
    path('params-templates/', views_p1.params_template_list, name='params_template_list'),
    path('params-templates/create/', views_p1.params_template_create, name='params_template_create'),
    path('params-templates/<int:pk>/delete/', views_p1.params_template_delete, name='params_template_delete'),
    # Favor
    path('favors/', views_p1.favor_list, name='favor_list'),
    path('favor/toggle/', views_p1.favor_toggle, name='favor_toggle'),
]
