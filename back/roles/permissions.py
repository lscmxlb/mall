"""D14 统一按钮/接口级权限校验装饰器（三段式 permission_key）。"""
from functools import wraps

from rest_framework import status
from rest_framework.response import Response

from .models import validate_permission_key
from .services import has_permission


def require_permission(permission_key):
    """要求当前用户持有指定权限键。

    用法（注意装饰顺序：DRF 装饰器在外，本装饰器紧贴视图函数）：

        @api_view(['GET'])
        @authentication_classes([TokenAuthentication, SessionAuthentication])
        @require_permission('settings:role:view')
        def role_list(request): ...
    """
    validate_permission_key(permission_key)

    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            user = getattr(request, 'user', None)
            if user is None or not user.is_authenticated:
                return Response(
                    {'detail': '需要身份认证'},
                    status=status.HTTP_401_UNAUTHORIZED,
                )
            if not has_permission(user, permission_key):
                return Response(
                    {'detail': f'权限不足：{permission_key}', 'permission': permission_key},
                    status=status.HTTP_403_FORBIDDEN,
                )
            return view_func(request, *args, **kwargs)

        return _wrapped

    return decorator


def require_any_permission(*permission_keys):
    """持有任一权限键即可通过（用于同一页面族共用读接口的场景）。"""
    if not permission_keys:
        raise ValueError('require_any_permission 至少需要一个权限键')
    for permission_key in permission_keys:
        validate_permission_key(permission_key)

    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            user = getattr(request, 'user', None)
            if user is None or not user.is_authenticated:
                return Response(
                    {'detail': '需要身份认证'},
                    status=status.HTTP_401_UNAUTHORIZED,
                )
            if not any(has_permission(user, key) for key in permission_keys):
                return Response(
                    {
                        'detail': f'权限不足：{" / ".join(permission_keys)}',
                        'permissions': list(permission_keys),
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )
            return view_func(request, *args, **kwargs)

        return _wrapped

    return decorator
