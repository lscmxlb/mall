from django.urls import path

from . import views

urlpatterns = [
    # 采购申请
    path('requisitions/', views.requisition_list, name='requisition_list'),
    path('requisitions/create/', views.requisition_create, name='requisition_create'),
    path('requisitions/<int:pk>/', views.requisition_detail, name='requisition_detail'),
    path('requisitions/<int:pk>/update/', views.requisition_update, name='requisition_update'),
    path('requisitions/<int:pk>/submit/', views.requisition_submit, name='requisition_submit'),
    path('requisitions/<int:pk>/cancel/', views.requisition_cancel, name='requisition_cancel'),
    path('requisitions/<int:pk>/convert/', views.requisition_convert, name='requisition_convert'),
    # 询价
    path('rfqs/', views.rfq_list, name='rfq_list'),
    path('rfqs/create/', views.rfq_create, name='rfq_create'),
    path('rfqs/<int:pk>/', views.rfq_detail, name='rfq_detail'),
    path('rfqs/<int:pk>/update/', views.rfq_update, name='rfq_update'),
    path('rfqs/<int:pk>/send/', views.rfq_send, name='rfq_send'),
    path('rfqs/<int:pk>/responses/', views.rfq_record_response, name='rfq_record_response'),
    path(
        'rfqs/<int:pk>/responses/<int:response_id>/submit/', views.rfq_submit_response,
        name='rfq_submit_response',
    ),
    path('rfqs/<int:pk>/compare/', views.rfq_compare, name='rfq_compare'),
    path('rfqs/<int:pk>/award/', views.rfq_award, name='rfq_award'),
    path('rfqs/<int:pk>/convert/', views.rfq_convert, name='rfq_convert'),
    path('rfqs/<int:pk>/cancel/', views.rfq_cancel, name='rfq_cancel'),
    # 三单匹配 / 采购退货
    path('invoices/<int:pk>/match/', views.invoice_match, name='procurement_invoice_match'),
    path('invoices/<int:pk>/return/', views.purchase_return_create, name='purchase_return_create'),
    # 批量发票
    path('invoice-batches/', views.invoice_batch_list, name='invoice_batch_list'),
    path('invoice-batches/create/', views.invoice_batch_create, name='invoice_batch_create'),
    path('invoice-batches/<int:pk>/', views.invoice_batch_detail, name='invoice_batch_detail'),
    path(
        'invoice-batches/<int:pk>/complete/', views.invoice_batch_complete,
        name='invoice_batch_complete',
    ),
]
