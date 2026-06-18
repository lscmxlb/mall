from django.apps import AppConfig


class DataVisualizationConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'data_visualization'
    
    def ready(self):
        # Import and connect signals
        import data_visualization.signals