

# 全局API权限检查中间件 - 紧急修复
class APIPermissionMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response
    
    def __call__(self, request):
        # 检查API请求是否需要认证
        if request.path.startswith("/api/") and not request.user.is_authenticated:
            from django.http import HttpResponseForbidden
            return HttpResponseForbidden("Authentication required")
        return self.get_response(request)
