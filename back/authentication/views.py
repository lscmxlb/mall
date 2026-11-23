from django.contrib.auth import authenticate, login, logout
from django.contrib.auth import get_user_model
from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import ensure_csrf_cookie, csrf_exempt
from django.views.decorators.http import require_POST, require_http_methods
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.authtoken.models import Token
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
import base64

from authentication.models import LoginAlias
import json
import logging
import secrets


@require_POST
@csrf_exempt
def api_login(request):
    """POST /api/auth/login/ - 用户登录（会话 + 签发 Token 供小程序等非浏览器端使用）"""
    try:
        data = json.loads(request.body)
        username = data.get('username', '').strip()
        password = data.get('password', '')
    except (json.JSONDecodeError, AttributeError):
        return JsonResponse({'message': '请求数据格式错误'}, status=400)

    if not username or not password:
        return JsonResponse({'message': '用户名和密码不能为空'}, status=400)

    User = get_user_model()
    login_name = username
    if not User.objects.filter(username=login_name).exists():
        alias_user = LoginAlias.objects.filter(alias=username).values_list(
            'user__username', flat=True,
        ).first()
        if alias_user:
            login_name = alias_user

    user = authenticate(request, username=login_name, password=password)
    if user is None:
        return JsonResponse({'message': '用户名或密码错误'}, status=401)

    login(request, user)
    request.session.set_expiry(3600)  # session 1 hour expiry

    # Encode session data as simple base64 (not Django signed)
    # This avoids signature validation issues when passed through proxy
    session_data = {'_auth_user_id': str(user.id)}
    encoded_session = base64.b64encode(json.dumps(session_data).encode()).decode()
    token, _ = Token.objects.get_or_create(user=user)

    return JsonResponse({
        'id': user.id,
        'username': user.username,
        'email': user.email,
        'is_superuser': user.is_superuser,
        'is_staff': user.is_staff,
        'session_key': encoded_session,
        'token': token.key,
    })


@require_POST
def api_logout(request):
    """POST /api/auth/logout/ - 用户登出"""
    logout(request)
    return JsonResponse({'message': '登出成功'})


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def api_user(request):
    """GET /api/auth/user/ - 获取当前用户信息（会话或 Token 认证）"""
    return Response({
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


def _create_wechat_user(openid):
    """为首次登录的 openid 自动建号（用户名确定性派生 + 冲突加随机后缀，不可密码登录）。"""
    User = get_user_model()
    base = f'wx_{openid[:20]}'
    username = base
    while User.objects.filter(username=username).exists():
        username = f'{base}_{secrets.token_hex(3)}'
    user = User.objects.create(username=username)
    user.set_unusable_password()
    user.save(update_fields=['password'])
    return user


@require_POST
@csrf_exempt
def wechat_login(request):
    """POST /api/auth/wechat/login/ - 微信小程序一键登录（code2session + openid 绑定）。

    body: {code}；首次登录自动建号并绑定，再次登录复用用户；签发 Token。
    租户凭证取自控制平面 Tenant.wx_appid/wx_secret；未配置时仅本地/测试模拟。
    """
    from .models import WechatBinding
    from .wechat import WechatError, code2session

    tenant = getattr(request, 'tenant', None)
    if tenant is None:
        return JsonResponse({'message': '未识别租户域名'}, status=400)

    try:
        data = json.loads(request.body or b'{}')
    except json.JSONDecodeError:
        return JsonResponse({'message': '请求数据格式错误'}, status=400)
    code = str(data.get('code', '')).strip()
    if not code:
        return JsonResponse({'message': '缺少 code'}, status=400)

    try:
        session_info = code2session(tenant, code)
    except WechatError as exc:
        return JsonResponse({'message': str(exc)}, status=502)

    openid = session_info['openid']
    with transaction.atomic():
        binding = WechatBinding.objects.select_related('user').filter(openid=openid).first()
        is_new_user = False
        if binding is None:
            user = _create_wechat_user(openid)
            binding = WechatBinding.objects.create(
                user=user, openid=openid,
                unionid=session_info.get('unionid', '') or '',
                session_key=session_info.get('session_key', '') or '',
                last_login_at=timezone.now(),
            )
            is_new_user = True
        else:
            user = binding.user
            binding.session_key = session_info.get('session_key', '') or ''
            binding.last_login_at = timezone.now()
            binding.save(update_fields=['session_key', 'last_login_at'])

    token, _ = Token.objects.get_or_create(user=user)
    logger = logging.getLogger(__name__)
    logger.info('[wechat_login] tenant=%s openid=%s user=%s new=%s mock=%s',
                tenant.code, openid, user.username, is_new_user, session_info.get('mock'))
    return JsonResponse({
        'token': token.key,
        'is_new_user': is_new_user,
        'user': {
            'id': user.id,
            'username': user.username,
            'email': user.email,
            'first_name': user.first_name,
            'last_name': user.last_name,
        },
    })
