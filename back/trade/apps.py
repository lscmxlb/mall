from django.apps import AppConfig


class TradeConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'trade'
    verbose_name = '大宗供应链交易'

    def ready(self):
        # 合同审批终态回调：通过 → 生效；驳回 → 退回草稿
        from workflow.services import register_handler

        from .services import on_contract_approval

        register_handler('trade_contract', on_contract_approval)

        # M6-6：注册内置地磅模拟适配器（adapter_code='simulator'）
        from . import simulators  # noqa: F401