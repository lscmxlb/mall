from django.conf import settings
from django.http import JsonResponse

from audit.signals import suspend_audit

from .models import Tenant
from .modules import module_for_path
from .services import (
    activate_control_plane,
    activate_tenant,
    module_enabled,
    reset_tenant_connection,
    resolve_tenant,
)

_BLOCKED_RESPONSES = {
    Tenant.Status.PROVISIONING: (503, '该站点正在开通中，请稍后再试'),
    Tenant.Status.SUSPENDED: (503, '该站点服务已暂停，请联系服务商'),
    Tenant.Status.ARCHIVED: (410, '该站点已归档'),
}

CONSOLE_PATH_PREFIX = '/console/'


class TenantRoutingMiddleware:
    """按请求域名解析租户并切换租户平面（default）数据库连接。

    - /console/：平台控制台独立路由组，不解析域名，默认连接切到控制库（平台平面）；
    - 已绑定且 active：切换连接，正常服务；
    - 已绑定但开通中/停服/归档：直接返回 503/410，不触达任何租户库；
    - 未绑定：回退基础连接（本地开发/测试即租户 #1；生产未绑定域名策略随部署方案定）。
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not getattr(settings, 'TENANT_ROUTING_ENABLED', True):
            # 测试环境：不做域名解析（避免查询控制库），请求直接走 default（测试库=租户 #1）
            request.tenant = None
            return self.get_response(request)
        if request.path.startswith(CONSOLE_PATH_PREFIX):
            activate_control_plane()
            request.tenant = None
            # 控制库无审计表：暂停审计信号，避免写失败污染控制平面业务事务；
            # 平台操作审计待 audit 表双平面化后另行落地。
            with suspend_audit():
                return self.get_response(request)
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


class ModuleSwitchMiddleware:
    """按租户模块开关拦截请求：命中模块路径且未开通的返回 403。

    必须挂在 TenantRoutingMiddleware 之后（用 request.tenant）；
    未绑定租户不校验（平台侧接口独立前缀）；未映射路径属于平台基础能力。
    开关无缓存，切换即时生效。
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        tenant = getattr(request, 'tenant', None)
        if tenant is not None:
            module_code = module_for_path(request.path)
            if module_code is not None and not module_enabled(tenant, module_code):
                return JsonResponse(
                    {'detail': f'该租户未开通模块“{module_code}”', 'module': module_code},
                    status=403,
                )
        return self.get_response(request)
