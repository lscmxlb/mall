from django.apps import AppConfig

class BatchConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'batch'
    
    def ready(self):
        # 导入信号处理器（如果需要）
        pass