from django.contrib.auth import authenticate, login, logout
from django.http import JsonResponse
from django.views.decorators.csrf import ensure_csrf_cookie, csrf_exempt
from django.views.decorators.http import require_POST, require_http_methods
import json
import base64
import logging


@require_POST
@csrf_exempt
def api_login(request):
    """POST /api/auth/login/ - 用户登录"""
    try:
        data = json.loads(request.body)
        username = data.get('username', '').strip()
        password = data.get('password', '')
    except (json.JSONDecodeError, AttributeError):
        return JsonResponse({'message': '请求数据格式错误'}, status=400)

    if not username or not password:
        return JsonResponse({'message': '用户名和密码不能为空'}, status=400)

    user = authenticate(request, username=username, password=password)
    if user is None:
        return JsonResponse({'message': '用户名或密码错误'}, status=401)

    login(request, user)
    request.session.set_expiry(3600)  # session 1 hour expiry

    # Encode session data as simple base64 (not Django signed)
    # This avoids signature validation issues when passed through proxy
    session_data = {'_auth_user_id': str(user.id)}
    encoded_session = base64.b64encode(json.dumps(session_data).encode()).decode()

    return JsonResponse({
        'id': user.id,
        'username': user.username,
        'email': user.email,
        'is_superuser': user.is_superuser,
        'is_staff': user.is_staff,
        'session_key': encoded_session,
    })


@require_POST
def api_logout(request):
    """POST /api/auth/logout/ - 用户登出"""
    logout(request)
    return JsonResponse({'message': '登出成功'})


@require_http_methods(["GET"])
def api_user(request):
    """GET /api/auth/user/ - 获取当前用户信息"""
    logger = logging.getLogger(__name__)
    session_cookie = request.COOKIES.get('sessionid', 'NONE')
    logger.info(f'[api_user] path=/api/auth/user/ session_cookie={session_cookie[:20] if session_cookie != "NONE" else "NONE"}... user={request.user} authenticated={request.user.is_authenticated}')
    if not request.user.is_authenticated:
        return JsonResponse({'message': '未登录'}, status=401)

    return JsonResponse({
        'id': request.user.id,
        'username': request.user.username,
        'email': request.user.email,
        'is_superuser': request.user.is_superuser,
        'is_staff': request.user.is_staff,
        'first_name': request.user.first_name,
        'last_name': request.user.last_name,
    })


@require_http_methods(["GET"])
def api_status(request):
    """GET /api/auth/status/ - 检查登录状态"""
    if request.user.is_authenticated:
        return JsonResponse({
            'authenticated': True,
            'username': request.user.username,
        })
    return JsonResponse({'authenticated': False}, status=401)


@require_http_methods(["GET"])
def api_check_session(request):
    """GET /api/auth/check-session/ - 检查会话有效性"""
    return JsonResponse({'valid': request.user.is_authenticated})


@ensure_csrf_cookie
@require_http_methods(["GET"])
def api_csrf(request):
    """GET /api/auth/csrf/ - 获取 CSRF token"""
    return JsonResponse({'message': 'CSRF cookie set'})
