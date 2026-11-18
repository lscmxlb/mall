from django.apps import AppConfig


class AuctionConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'auction'
    verbose_name = '竞价拍卖'

    def ready(self):
        # 场次开始审批回调（§8.12）
        from workflow.services import register_handler

        from .services import topic_approval_handler

        register_handler('auction_topic', topic_approval_handler)
