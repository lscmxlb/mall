from django.urls import path
from . import views

# 挂载点已是 path('api/storage/', include('storage.urls'))，此处不得再带 storage/ 前缀，
# 否则真实路径变成 /api/storage/storage/admin/files/（历史缺陷：前端与文档契约均为 /api/storage/admin/files/）
urlpatterns = [
    path('admin/files/', views.file_list, name='file_list'),
    path('admin/files/create/', views.file_create, name='file_create'),
    path('admin/files/<int:pk>/delete/', views.file_delete, name='file_delete'),
]
