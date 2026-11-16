from django.urls import path

from . import views

urlpatterns = [
    # 价目表
    path('lists/', views.list_price_lists, name='pricing_list_price_lists'),
    path('lists/create/', views.create_price_list, name='pricing_create_price_list'),
    path('lists/<int:pk>/', views.price_list_detail, name='pricing_price_list_detail'),
    # 版本
    path('lists/<int:price_list_id>/versions/', views.list_versions, name='pricing_list_versions'),
    path(
        'lists/<int:price_list_id>/versions/create/', views.create_version,
        name='pricing_create_version',
    ),
    path('versions/<int:pk>/', views.version_detail, name='pricing_version_detail'),
    # 商品价格
    path('prices/', views.list_prices, name='pricing_list_prices'),
    path('versions/<int:version_id>/prices/', views.create_price, name='pricing_create_price'),
    path('prices/<int:pk>/', views.price_detail, name='pricing_price_detail'),
    # 折扣方案
    path('discount-schemas/', views.list_discount_schemas, name='pricing_list_discount_schemas'),
    path(
        'discount-schemas/create/', views.create_discount_schema,
        name='pricing_create_discount_schema',
    ),
    path(
        'discount-schemas/<int:pk>/', views.discount_schema_detail,
        name='pricing_discount_schema_detail',
    ),
    path(
        'discount-schemas/<int:schema_id>/breaks/', views.list_discount_breaks,
        name='pricing_list_discount_breaks',
    ),
    path(
        'discount-schemas/<int:schema_id>/breaks/create/', views.create_discount_break,
        name='pricing_create_discount_break',
    ),
    path('breaks/<int:pk>/', views.discount_break_detail, name='pricing_discount_break_detail'),
    # 取价
    path('quote/', views.quote_price, name='pricing_quote'),
]
