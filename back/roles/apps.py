from django.apps import AppConfig


class RolesConfig(AppConfig):
    name = 'roles'

    def ready(self):
        from . import signals  # noqa: F401
