from django.conf import settings

# 仅控制平面（control 库）
CONTROL_APP_LABELS = frozenset({'tenants', 'console', 'service_plugins', 'scheduling'})

# 双平面同构 app：两库都建表（D14 平台平面复用 roles 六表；auth/contenttypes/authtoken 为平台账号与 Token 支撑）
SHARED_APP_LABELS = frozenset({'roles', 'auth', 'contenttypes', 'authtoken'})


class ControlPlaneRouter:
    """控制平面 app 固定走 control 库；业务 app 走租户平面（default，按域名切换租户库）。

    SHARED_APP_LABELS 不路由连接（运行时跟随 default，由 /console/ 中间件切到 control 库），
    仅在 migrate 时允许在两库同时建表。
    """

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
            return app_label in CONTROL_APP_LABELS or app_label in SHARED_APP_LABELS
        if db == settings.TENANT_DB_ALIAS:
            return app_label not in CONTROL_APP_LABELS
        return None
