from django.apps import AppConfig


class SalesConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'sales'
    verbose_name = '通用 B2B 销售'

    def ready(self):
        from . import services
        services.register_approval_handler()