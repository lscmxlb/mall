from django.apps import AppConfig


class CrmConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'crm'
    verbose_name = 'CRM 客户关系'

    def ready(self):
        # 合同生效审批回调（§8.12）
        from workflow.services import register_handler

        from .services import contract_approval_handler

        register_handler('crm_contract', contract_approval_handler)
