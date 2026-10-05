"""租户平面入口：外部服务回调（/api/service-plugins/callback/<plugin_code>/）。

回调来自微信/银盛等外部系统，无平台认证：
- 按请求域名（TenantRoutingMiddleware 已解析）定位租户；
- 仅校验「插件已注册 + 租户已启用」，其余交给适配器自行验签；
- 全程留痕 PluginCallbackLog；统一响应由 services.dispatch_callback 组装。
"""
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from . import services


@api_view(['POST'])
@authentication_classes([])
@permission_classes([AllowAny])
def plugin_callback(request, plugin_code):
    payload, status_code = services.dispatch_callback(plugin_code, request)
    return Response(payload, status=status_code)
