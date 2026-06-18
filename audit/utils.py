def get_client_ip(request):
    """获取客户端IP地址"""
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        ip = x_forwarded_for.split(',')[0]
    else:
        ip = request.META.get('REMOTE_ADDR')
    return ip

def get_user_agent(request):
    """获取用户代理"""
    return request.META.get('HTTP_USER_AGENT', '')

def log_action(user, action, obj=None, message='', changes=None, 
               category='data_op', level='AUDIT'):
    """
    通用日志记录函数
    
    Args:
        user: 操作用户 (User对象)
        action: 操作类型 ('CREATE', 'UPDATE', 'DELETE', 'LOGIN', 'LOGOUT')
        obj: 操作对象 (可选)
        message: 操作描述
        changes: 变更数据 (JSON格式)
        category: 日志分类
        level: 日志级别
    """
    from .models import OperationLog
    from django.contrib.contenttypes.models import ContentType
    
    # 获取当前请求上下文
    from .middleware import get_current_request
    request = get_current_request()
    
    ip_address = ''
    user_agent = ''
    if request:
        ip_address = get_client_ip(request)
        user_agent = get_user_agent(request)
    
    log_data = {
        'user': user,
        'ip_address': ip_address,
        'user_agent': user_agent,
        'action': action,
        'description': message,
        'changes': changes,
        'category': category,
        'level': level,
    }
    
    # 如果有操作对象，添加关联信息
    if obj:
        log_data['content_type'] = ContentType.objects.get_for_model(obj.__class__)
        log_data['object_id'] = obj.pk
    
    return OperationLog.objects.create(**log_data)