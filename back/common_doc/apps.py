from django.apps import AppConfig


class CommonDocConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'common_doc'
    verbose_name = '统一单据框架'
