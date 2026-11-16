from django.apps import AppConfig


class AssetConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'asset'
    verbose_name = '资产管理'

    def ready(self):
        from common_doc.registry import register_posting_adapter

        from .posting import AssetDepreciationAdapter, AssetRetirementAdapter

        register_posting_adapter('asset_depreciation', AssetDepreciationAdapter())
        register_posting_adapter('asset_retirement', AssetRetirementAdapter())
