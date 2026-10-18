"""多语言 API 路由（公开词典 + 管理端语言/词条/翻译）。"""
from django.urls import path

from . import views_i18n as views

urlpatterns = [
    # 公开：语言列表与词典
    path('languages/', views.language_list_public, name='i18n_language_list_public'),
    path('messages/<str:locale>/', views.messages_public, name='i18n_messages_public'),
    # 语言管理
    path('admin/languages/', views.language_list_admin, name='i18n_language_list_admin'),
    path('admin/languages/create/', views.language_create, name='i18n_language_create'),
    path('admin/languages/<int:pk>/', views.language_update, name='i18n_language_update'),
    path('admin/languages/<int:pk>/delete/', views.language_delete, name='i18n_language_delete'),
    # 词条/翻译目录
    path('admin/catalog/', views.catalog_list, name='i18n_catalog_list'),
    path('admin/keys/create/', views.key_create, name='i18n_key_create'),
    path('admin/keys/<int:pk>/', views.key_update, name='i18n_key_update'),
    path('admin/keys/<int:pk>/delete/', views.key_delete, name='i18n_key_delete'),
    path('admin/translations/save/', views.translation_save, name='i18n_translation_save'),
    path('admin/translations/bulk/', views.catalog_bulk_save, name='i18n_translation_bulk'),
]
