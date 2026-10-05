from django.urls import path

from . import views_media

urlpatterns = [
    path('douyin/listings/', views_media.douyin_listing_list, name='media_douyin_listings'),
    path('douyin/listings/<int:product_id>/sync/', views_media.douyin_sync, name='media_douyin_sync'),
    path('douyin/listings/<int:product_id>/on-sale/', views_media.douyin_on_sale, name='media_douyin_on_sale'),
    path('douyin/listings/<int:product_id>/off-sale/', views_media.douyin_off_sale, name='media_douyin_off_sale'),
]
