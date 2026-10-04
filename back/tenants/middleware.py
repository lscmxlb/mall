from django.http import JsonResponse

from .models import Tenant
from .services import activate_tenant, reset_tenant_connection, resolve_tenant

_BLOCKED_RESPONSES = {
    Tenant.Status.PROVISIONING: (503, '该站点正在开通中，请稍后再试'),
    Tenant.Status.SUSPENDED: (503, '该站点服务已暂停，请联系服务商'),
    Tenant.Status.ARCHIVED: (410, '该站点已归档'),
}


class TenantRoutingMiddleware:
    """按请求域名解析租户并切换租户平面（default）数据库连接。

    - 已绑定且 active：切换连接，正常服务；
    - 已绑定但开通中/停服/归档：直接返回 503/410，不触达任何租户库；
    - 未绑定：回退基础连接（本地开发/测试即租户 #1；生产未绑定域名策略随部署方案定）。
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        domain = request.get_host().lower().rstrip('.').split(':')[0]
        tenant = resolve_tenant(domain)
        request.tenant = tenant
        if tenant is None:
            reset_tenant_connection()
            return self.get_response(request)
        if tenant.status == Tenant.Status.ACTIVE:
            activate_tenant(tenant)
            return self.get_response(request)
        status_code, message = _BLOCKED_RESPONSES[tenant.status]
        return JsonResponse(
            {'detail': message, 'tenant': tenant.code, 'status': tenant.status},
            status=status_code,
        )
