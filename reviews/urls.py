from django.urls import path
from . import views

urlpatterns = [
    # 评价列表/详情
    path('', views.review_list, name='review_list'),
    path('<int:pk>/', views.review_detail, name='review_detail'),

    # 评价发布/修改/删除
    path('create/', views.review_create, name='review_create'),
    path('<int:pk>/update/', views.review_update, name='review_update'),
    path('<int:pk>/delete/', views.review_delete, name='review_delete'),

    # 商户回复
    path('<int:pk>/reply/', views.review_reply, name='review_reply'),

    # 点赞
    path('<int:pk>/like/', views.review_like_toggle, name='review_like_toggle'),

    # 统计
    path('merchant/<int:merchant_id>/stats/', views.merchant_review_stats, name='merchant_review_stats'),

    # 用户评价
    path('user/<int:user_id>/', views.user_reviews, name='user_reviews'),
]
