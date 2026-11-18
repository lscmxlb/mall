from django.urls import path

from . import views

urlpatterns = [
    path('buyers/', views.buyer_list, name='auction_buyer_list'),
    path('buyers/create/', views.buyer_create, name='auction_buyer_create'),
    path('buyers/<int:pk>/deposit/', views.buyer_deposit, name='auction_buyer_deposit'),
    path('buyers/<int:pk>/holds/', views.buyer_holds, name='auction_buyer_holds'),
    path('sellers/', views.seller_list, name='auction_seller_list'),
    path('sellers/create/', views.seller_create, name='auction_seller_create'),

    path('topics/', views.topic_list, name='auction_topic_list'),
    path('topics/create/', views.topic_create, name='auction_topic_create'),
    path('topics/stats/', views.auction_stats, name='auction_stats'),
    path('topics/<int:pk>/', views.topic_detail, name='auction_topic_detail'),
    path('topics/<int:pk>/start/', views.topic_start, name='auction_topic_start'),
    path('topics/<int:pk>/close/', views.topic_close, name='auction_topic_close'),
    path('topics/<int:pk>/cancel/', views.topic_cancel, name='auction_topic_cancel'),
    path('topics/<int:pk>/offers/create/', views.offer_create, name='auction_offer_create'),

    path('offers/<int:pk>/bids/', views.offer_bids, name='auction_offer_bids'),
    path('bids/', views.bid_list, name='auction_bid_list'),
]
