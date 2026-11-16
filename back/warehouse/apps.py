from django.apps import AppConfig


class WarehouseConfig(AppConfig):
    name = 'warehouse'
    verbose_name = '仓储'

    def ready(self):
        from common_doc.registry import register_posting_adapter

        from .posting import (
            InOutPostingAdapter, InventoryPostingAdapter, MovementPostingAdapter,
        )

        register_posting_adapter('inout', InOutPostingAdapter())
        register_posting_adapter('inventory', InventoryPostingAdapter())
        register_posting_adapter('movement', MovementPostingAdapter())
