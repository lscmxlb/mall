from django.conf import settings

CONTROL_APP_LABELS = frozenset({'tenants'})


class ControlPlaneRouter:
    """控制平面 app 固定走 control 库；其余业务 app 走租户平面（default，后续按域名切换租户库）。"""

    def db_for_read(self, model, **hints):
        if model._meta.app_label in CONTROL_APP_LABELS:
            return settings.CONTROL_DB_ALIAS
        return None

    def db_for_write(self, model, **hints):
        if model._meta.app_label in CONTROL_APP_LABELS:
            return settings.CONTROL_DB_ALIAS
        return None

    def allow_migrate(self, db, app_label, model_name=None, **hints):
        if db == settings.CONTROL_DB_ALIAS:
            return app_label in CONTROL_APP_LABELS
        if db == settings.TENANT_DB_ALIAS:
            return app_label not in CONTROL_APP_LABELS
        return None
