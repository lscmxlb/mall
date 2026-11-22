"""
全局API权限中间件
为所有API端点添加统一认证授权
"""

import logging
from django.http import JsonResponse
from django.conf import settings
from rest_framework.authentication import TokenAuthentication, SessionAuthentication
from rest_framework.exceptions import AuthenticationFailed, NotAuthenticated
from urllib.parse import urlparse

logger = logging.getLogger(__name__)

class GlobalAPIPermissionMiddleware:
    """
    全局API权限中间件
    
    功能：
    1. 自动为所有API端点添加认证检查
    2. 支持Token和Session认证
    3. 提供详细的错误信息（不泄露敏感信息）
    4. 记录安全相关事件
    """
    
    def __init__(self, get_response):
        self.get_response = get_response
        self.token_auth = TokenAuthentication()
        self.session_auth = SessionAuthentication()
        
        # API路径前缀列表
        self.api_prefixes = getattr(settings, 'API_PREFIXES', ['/api/', '/api/v1/', '/api/v2/'])
        
    def __call__(self, request):
        # 检查是否是API请求
        if self._is_api_request(request):
            # 跳过公开端点（登录、状态检查等）
            if self._is_public_endpoint(request):
                return self.get_response(request)

            try:
                # 尝试认证
                user_auth_tuple = self._authenticate_request(request)
                if user_auth_tuple is None:
                    return JsonResponse(
                        {'error': 'Authentication required', 'code': 'auth_required'},
                        status=401
                    )
                
                # 设置认证用户
                request.user, request.auth = user_auth_tuple
                
                # 验证用户权限（如果需要）
                if not self._has_permission(request):
                    return JsonResponse(
                        {'error': 'Permission denied', 'code': 'permission_denied'},
                        status=403
                    )
                    
            except (AuthenticationFailed, NotAuthenticated) as e:
                logger.warning(f"Authentication failed for {request.path}: {str(e)}")
                return JsonResponse(
                    {'error': 'Invalid authentication credentials', 'code': 'invalid_auth'},
                    status=401
                )
            except Exception as e:
                logger.error(f"Authentication error for {request.path}: {str(e)}")
                return JsonResponse(
                    {'error': 'Authentication service unavailable', 'code': 'auth_error'},
                    status=500
                )
        
        response = self.get_response(request)
        return response
    
    def _is_api_request(self, request):
        """检查请求是否为API请求"""
        path = request.path
        
        # 检查是否匹配API前缀
        for prefix in self.api_prefixes:
            if path.startswith(prefix):
                return True
        
        # 检查是否包含api关键词
        if '/api' in path.lower():
            return True
            
        # 检查Accept头是否为JSON
        accept_header = request.META.get('HTTP_ACCEPT', '')
        if 'application/json' in accept_header:
            return True
            
        return False
    
    def _authenticate_request(self, request):
        """尝试认证请求"""
        # DEBUG - use print to ensure visibility
        session_cookie = request.COOKIES.get('sessionid', 'NONE')
        x_session_key = request.META.get('HTTP_X_SESSION_KEY', 'NONE')
        user_authenticated = request.user.is_authenticated
        print(f'[API Auth] path={request.path} session_cookie={session_cookie[:20] if session_cookie != "NONE" else "NONE"}... x_session_key={x_session_key[:30] if x_session_key != "NONE" else "NONE"}... user={request.user} authenticated={user_authenticated}')

        # Check Authorization header for Token auth manually
        auth_header = request.META.get('HTTP_AUTHORIZATION', '')
        if auth_header.startswith('Token '):
            token_key = auth_header[6:].strip()
            try:
                from rest_framework.authtoken.models import Token
                token = Token.objects.select_related('user').get(key=token_key)
                return (token.user, token)
            except (Token.DoesNotExist, Exception):
                return None

        # 控制平面（/console/）仅认 Token：租户会话/X-Session-Key 一律不得跨平面认证
        if request.path.startswith('/console/'):
            return None

        # Check session auth (DRF SessionAuthentication works with WSGIRequest)
        if request.user.is_authenticated:
            return (request.user, None)

        # Fallback: check X-Session-Key header (for when cookie is not sent through proxy)
        session_key = request.META.get('HTTP_X_SESSION_KEY', '')
        if session_key:
            try:
                import json
                import base64

                # Try simple base64 decode first (our custom format)
                try:
                    session_data = json.loads(base64.b64decode(session_key).decode())
                    if session_data and '_auth_user_id' in session_data:
                        user_id = session_data['_auth_user_id']
                        from django.contrib.auth import get_user_model
                        User = get_user_model()
                        try:
                            user = User.objects.get(pk=user_id)
                            if user.is_active:
                                logger.info(f'[API Auth] X-Session-Key auth (base64) successful for user={user.username}')
                                return (user, None)
                        except (User.DoesNotExist, Exception) as e:
                            logger.info(f'[API Auth] X-Session-Key user lookup failed: {e}')
                except Exception:
                    pass  # Not base64 format, try Django signed_cookies

                # Fallback: try Django signed_cookies session
                from importlib import import_module
                SessionStore = import_module(settings.SESSION_ENGINE).SessionStore

                session = SessionStore()
                if hasattr(session, 'decode'):
                    try:
                        session_data = session.decode(session_key)
                    except Exception:
                        session_data = {}
                else:
                    session_data = {}

                if session_data:
                    user_id = session_data.get('_auth_user_id')
                    if user_id:
                        from django.contrib.auth import get_user_model
                        User = get_user_model()
                        try:
                            user = User.objects.get(pk=user_id)
                            if user.is_active:
                                logger.info(f'[API Auth] X-Session-Key auth (signed) successful for user={user.username}')
                                return (user, None)
                        except (User.DoesNotExist, Exception) as e:
                            logger.info(f'[API Auth] X-Session-Key user lookup failed: {e}')
            except Exception as e:
                logger.info(f'[API Auth] X-Session-Key decode failed: {e}')

        return None
    
    def _has_permission(self, request):
        """检查用户是否有权限访问此资源"""
        # 基本检查：用户必须已认证
        if not request.user or not request.user.is_authenticated:
            return False

        # 超级用户拥有所有权限
        if request.user.is_superuser:
            return True

        # 这里可以添加更细粒度的权限检查逻辑
        # 例如基于角色、权限组等

        return True

    def _is_public_endpoint(self, request):
        """检查是否为无需认证的公开端点"""
        path = request.path.lower()
        public_paths = (
            '/api/auth/login/',
            '/api/auth/csrf/',
            '/api/auth/check-session/',
            '/api/auth/status/',
            '/api/auth/sms/send/',
            '/api/auth/sms/login/',
            '/api/auth/wechat/login/',  # 微信小程序一键登录（code2session）
            '/api/auth/logout/',
            '/api/users/create/',
            '/api/search/',  # Product filter (public search)
            '/api/content/categories/',  # Category tree (public read)
            '/api/content/tags/',  # Tags (public read)
            '/api/products/',  # Product list/detail/specs (DRF permissions handle write access)
            '/api/display/slides/',  # Public slides
            '/api/display/navigation/',  # Public navigation
            '/api/display/quick-nav/',  # Public quick-nav
            '/api/appnav/tabbar/',  # 小程序底部导航（公开读取）
            '/api/appnav/home/',  # 小程序首页导航（公开读取）
            '/api/appnav/center/',  # 小程序个人中心导航（公开读取）
            '/api/diy/pages/',  # DIY 页面公开渲染（仅已发布）
            '/api/forms/',  # 表单填写页公开访问（仅已发布表单）
            '/api/i18n/languages/',  # 多语言：启用语言列表
            '/api/i18n/messages/',  # 多语言：公开词典（管理端 /api/i18n/admin/ 仍走认证）
            '/api/products/categories/',  # Product categories (public)
            '/api/reviews/',  # Product reviews (public read)
            '/api/interaction/search/hot/',  # Hot search terms (public)
            '/api/service-plugins/callback/',  # 插件层外部回调（租户域名校验 + 适配器验签）
            '/api/trade/weighbridge/callback/',  # M6-2 地磅回调（视图内校验 X-Weigh-Token）
            '/console/api/auth/login/',  # 平台控制台登录（其余 /console/ 一律 Token）
        )
        if any(path.startswith(p) for p in public_paths):
            return True
        # 门店 C 端（门店列表/详情/门店商品）公开读取；/api/store/admin/ 仍需认证
        if path.startswith('/api/store/') and not path.startswith('/api/store/admin/'):
            return True
        return False