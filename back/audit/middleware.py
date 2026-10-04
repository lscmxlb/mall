import threading
import logging
from django.utils.deprecation import MiddlewareMixin
from django.contrib.auth.signals import user_logged_in, user_logged_out
from .models import OperationLog

# 配置日志
logger = logging.getLogger(__name__)

# 使用线程局部存储来保存当前请求
_local_storage = threading.local()

def get_current_request():
    """获取当前请求对象"""
    return getattr(_local_storage, 'request', None)

def get_client_ip(request):
    """
    获取客户端IP地址的独立函数，可用于任何地方
    处理各种代理和负载均衡器的情况
    """
    # 优先检查 X-Forwarded-For 头（多层代理）
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        # X-Forwarded-For 可能包含多个IP，第一个是最原始的客户端IP
        ip_list = [ip.strip() for ip in x_forwarded_for.split(',')]
        for ip in ip_list:
            # 跳过私有IP和本地回环地址，找到第一个公网IP
            if not ip.startswith(('10.', '192.168.', '172.16.', '172.17.', '172.18.', '172.19.', 
                                 '172.20.', '172.21.', '172.22.', '172.23.', '172.24.', '172.25.', 
                                 '172.26.', '172.27.', '172.28.', '172.29.', '172.30.', '172.31.', '127.0.0.1')):
                return ip
        # 如果都是私有IP，返回第一个
        return ip_list[0]
    
    # 检查 X-Real-IP 头
    x_real_ip = request.META.get('HTTP_X_REAL_IP')
    if x_real_ip:
        return x_real_ip
    
    # 最后使用 REMOTE_ADDR
    remote_addr = request.META.get('REMOTE_ADDR')
    if remote_addr:
        return remote_addr
    
    # 如果都获取不到，返回默认值
    return '0.0.0.0'

class LoggingMiddleware(MiddlewareMixin):
    """日志记录中间件"""
    
    def __init__(self, get_response):
        self.get_response = get_response
        # 注册登录登出信号
        user_logged_in.connect(self.log_user_login)
        user_logged_out.connect(self.log_user_logout)
    
    def __call__(self, request):
        # 保存当前请求到线程局部存储
        _local_storage.request = request
        
        response = self.get_response(request)
        
        # 清理线程局部存储
        if hasattr(_local_storage, 'request'):
            delattr(_local_storage, 'request')
            
        return response
    
    def log_user_login(self, sender, request, user, **kwargs):
        """记录用户登录"""
        self._create_log_record(
            user=user,
            request=request,
            action='LOGIN',
            description=f'用户 {user.username} 登录系统',
            category='login'
        )
    
    def log_user_logout(self, sender, request, user, **kwargs):
        """记录用户登出"""
        self._create_log_record(
            user=user,
            request=request,
            action='LOGOUT',
            description=f'用户 {user.username} 登出系统',
            category='login'
        )
    
    def _create_log_record(self, user, request, action, description, category):
        """创建日志记录的通用方法"""
        try:
            # 获取IP地址
            ip_address = get_client_ip(request)
            
            # 获取用户代理
            user_agent = request.META.get('HTTP_USER_AGENT', '')[:1000]  # 限制长度
            
            OperationLog.objects.create(
                user=user,
                ip_address=ip_address,
                user_agent=user_agent,
                action=action,
                description=description,
                category=category
            )
        except Exception as e:
            # 日志记录失败不应影响主业务流程
            logger.error(f"Failed to create operation log: {e}", exc_info=True)