from .services import activate_tenant, reset_tenant_connection, resolve_tenant


class TenantRoutingMiddleware:
    """按请求域名解析租户并切换租户平面（default）数据库连接。

    未绑定域名回退到基础连接（本地开发即租户 #1）；
    停服/归档租户的响应策略在租户生命周期落地时补充（Phase 0 任务 3）。
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        domain = request.get_host().lower().rstrip('.').split(':')[0]
        tenant = resolve_tenant(domain)
        if tenant is not None:
            activate_tenant(tenant)
        else:
            reset_tenant_connection()
        request.tenant = tenant
        return self.get_response(request)
