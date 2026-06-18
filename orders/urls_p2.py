from django.urls import path
from . import views_p2

urlpatterns = [
    # Order express
    path('orders/<int:order_id>/express/', views_p2.order_express_create, name='order_express_create'),
    path('order/<int:order_id>/express/', views_p2.order_express_detail, name='order_express_detail'),
    # Trace source
    path('trace-sources/', views_p2.trace_source_list, name='trace_source_list'),
]
