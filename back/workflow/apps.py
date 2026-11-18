from django.apps import AppConfig

class WorkflowConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'workflow'
    
    def ready(self):
        # 导入信号
        try:
            import workflow.signals
        except ImportError:
            pass

        # common_doc.DocumentModel 单据的审批终态回调（§8.12）
        from workflow.services import (
            GENERIC_DOCUMENT_APPROVAL_TYPES,
            document_approval_handler,
            register_handler,
        )
        for doc_type in GENERIC_DOCUMENT_APPROVAL_TYPES:
            register_handler(doc_type, document_approval_handler)