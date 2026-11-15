from django.apps import AppConfig


class FinanceConfig(AppConfig):
    name = 'finance'
    verbose_name = '财务'

    def ready(self):
        from common_doc.registry import register_posting_adapter

        from .posting import AllocationPostingAdapter, CashPostingAdapter, PaymentPostingAdapter

        register_posting_adapter('payment', PaymentPostingAdapter())
        register_posting_adapter('allocation', AllocationPostingAdapter())
        register_posting_adapter('cash', CashPostingAdapter())
