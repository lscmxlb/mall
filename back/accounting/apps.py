from django.apps import AppConfig


class AccountingConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'accounting'
    verbose_name = '财务会计'

    def ready(self):
        from common_doc.registry import register_posting_adapter

        from .posting import InvoicePostingAdapter, JournalPostingAdapter

        register_posting_adapter('journal', JournalPostingAdapter())
        register_posting_adapter('invoice', InvoicePostingAdapter())
