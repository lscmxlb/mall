from django.urls import path

from . import views_media

urlpatterns = [
    # 抖音（P4-6）
    path('douyin/listings/', views_media.douyin_listing_list, name='media_douyin_listings'),
    path('douyin/listings/<int:product_id>/sync/', views_media.douyin_sync, name='media_douyin_sync'),
    path('douyin/listings/<int:product_id>/on-sale/', views_media.douyin_on_sale, name='media_douyin_on_sale'),
    path('douyin/listings/<int:product_id>/off-sale/', views_media.douyin_off_sale, name='media_douyin_off_sale'),
    # 视频号（P4-7）
    path(
        'wechat-channels/listings/',
        views_media.wechat_channels_listing_list,
        name='media_wechat_channels_listings',
    ),
    path(
        'wechat-channels/listings/<int:product_id>/sync/',
        views_media.wechat_channels_sync,
        name='media_wechat_channels_sync',
    ),
    path(
        'wechat-channels/listings/<int:product_id>/on-sale/',
        views_media.wechat_channels_on_sale,
        name='media_wechat_channels_on_sale',
    ),
    path(
        'wechat-channels/listings/<int:product_id>/off-sale/',
        views_media.wechat_channels_off_sale,
        name='media_wechat_channels_off_sale',
    ),
    # 小红书（P4-7）
    path(
        'xiaohongshu/listings/',
        views_media.xiaohongshu_listing_list,
        name='media_xiaohongshu_listings',
    ),
    path(
        'xiaohongshu/listings/<int:product_id>/sync/',
        views_media.xiaohongshu_sync,
        name='media_xiaohongshu_sync',
    ),
    path(
        'xiaohongshu/listings/<int:product_id>/on-sale/',
        views_media.xiaohongshu_on_sale,
        name='media_xiaohongshu_on_sale',
    ),
    path(
        'xiaohongshu/listings/<int:product_id>/off-sale/',
        views_media.xiaohongshu_off_sale,
        name='media_xiaohongshu_off_sale',
    ),
]