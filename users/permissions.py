"""
自定义权限检查工具
"""
from functools import wraps
from django.http import JsonResponse
from rest_framework.response import Response
from rest_framework import status
from django.core.exceptions import PermissionDenied
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType


def check_permission(required_permission):
    """
    权限检查装饰器
    
    Args:
        required_permission (str): 需要的权限codename
        
    Returns:
        decorator function
    """
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            # 检查用户是否认证
            if not request.user.is_authenticated:
                return Response(
                    {'error': '未授权访问'}, 
                    status=status.HTTP_403_FORBIDDEN
                )
            
            # 超级管理员拥有所有权限
            if request.user.is_superuser:
                return view_func(request, *args, **kwargs)
            
            # 检查具体权限
            try:
                has_perm = request.user.has_perm(required_permission)
                if has_perm:
                    return view_func(request, *args, **kwargs)
                else:
                    return Response(
                        {'error': '权限不足'}, 
                        status=status.HTTP_403_FORBIDDEN
                    )
            except Exception as e:
                return Response(
                    {'error': '权限检查失败'}, 
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR
                )
        
        return _wrapped_view
    return decorator


def log_permission_check(user, permission, result, request=None):
    """
    记录权限检查日志
    
    Args:
        user: 用户对象
        permission: 权限名称
        result: 检查结果 (True/False)
        request: 请求对象 (可选)
    """
    from audit.models import OperationLog
    
    try:
        ip_address = None
        user_agent = None
        if request:
            # 获取IP地址
            x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
            if x_forwarded_for:
                ip_address = x_forwarded_for.split(',')[0]
            else:
                ip_address = request.META.get('REMOTE_ADDR')
            user_agent = request.META.get('HTTP_USER_AGENT', '')
        
        OperationLog.objects.create(
            user=user,
            ip_address=ip_address,
            user_agent=user_agent,
            action='PERMISSION_CHECK',
            description=f'权限检查 - {permission}: {"通过" if result else "拒绝"}',
            category='security'
        )
    except Exception:
        # 日志记录失败不应影响主流程
        pass


def require_authentication(view_func):
    """
    强制认证装饰器
    """
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return Response(
                {'error': '需要身份认证'}, 
                status=status.HTTP_401_UNAUTHORIZED
            )
        return view_func(request, *args, **kwargs)
    return _wrapped_view


def require_staff(view_func):
    """
    要求管理员权限装饰器
    """
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return Response(
                {'error': '需要身份认证'}, 
                status=status.HTTP_401_UNAUTHORIZED
            )
        
        if not (request.user.is_staff or request.user.is_superuser):
            return Response(
                {'error': '需要管理员权限'}, 
                status=status.HTTP_403_FORBIDDEN
            )
        
        return view_func(request, *args, **kwargs)
    return _wrapped_view