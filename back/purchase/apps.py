from django.apps import AppConfig


class PurchaseConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'purchase'
    verbose_name = '采购'

    def ready(self):
        from . import services
        services.register_approval_handler()
