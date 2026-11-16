from django.apps import AppConfig


class ProductionConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'production'
    verbose_name = '生产'

    def ready(self):
        from common_doc.registry import register_posting_adapter

        from . import services
        from .posting import ProductionPostingAdapter

        services.register_approval_handler()
        register_posting_adapter('production', ProductionPostingAdapter())
