from django.apps import AppConfig


class ListingsConfig(AppConfig):
    name = 'listings'
    verbose_name = '渠道商品'

    def ready(self):
        from . import signals  # noqa: F401
