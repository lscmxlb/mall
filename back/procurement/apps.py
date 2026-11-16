from django.apps import AppConfig


class ProcurementConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'procurement'
    verbose_name = '采购申请与询价'

    def ready(self):
        from . import services
        services.register_approval_handler()
