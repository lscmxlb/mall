from django.apps import AppConfig


class HrConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'hr'
    verbose_name = 'HR 人力薪资'

    def ready(self):
        from common_doc.registry import register_posting_adapter

        from .posting import PayrollPostingAdapter

        register_posting_adapter('payroll', PayrollPostingAdapter())
