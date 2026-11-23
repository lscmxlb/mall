from django.urls import path

from . import views

urlpatterns = [
    path('categories/', views.category_list, name='knowledge_category_list'),
    path('categories/create/', views.category_create, name='knowledge_category_create'),
    path('categories/<int:pk>/', views.category_detail, name='knowledge_category_detail'),

    path('entries/', views.entry_list, name='knowledge_entry_list'),
    path('entries/create/', views.entry_create, name='knowledge_entry_create'),
    path('entries/search/', views.entry_search, name='knowledge_entry_search'),
    path('entries/reindex/', views.entry_reindex, name='knowledge_entry_reindex'),
    path('entries/<int:pk>/', views.entry_detail, name='knowledge_entry_detail'),
    path('entries/<int:pk>/publish/', views.entry_publish, name='knowledge_entry_publish'),
    path('entries/<int:pk>/archive/', views.entry_archive, name='knowledge_entry_archive'),
    path('entries/<int:pk>/comments/', views.entry_comments, name='knowledge_entry_comments'),

    path('comments/<int:pk>/', views.comment_delete, name='knowledge_comment_delete'),

    path('synonyms/', views.synonym_list, name='knowledge_synonym_list'),
    path('synonyms/<int:pk>/', views.synonym_delete, name='knowledge_synonym_delete'),

    path('stopwords/', views.stopword_list, name='knowledge_stopword_list'),
    path('stopwords/<int:pk>/', views.stopword_delete, name='knowledge_stopword_delete'),

    path('stats/', views.knowledge_stats, name='knowledge_stats'),
]
