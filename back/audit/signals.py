from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from django.contrib.contenttypes.models import ContentType
from datetime import date, datetime, time
from decimal import Decimal
import json

from .models import OperationLog
from .utils import get_client_ip, get_user_agent


def _json_safe(value):
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    return value


def serialize_instance(instance):
    """序列化模型实例为 JSON 安全字典"""
    if hasattr(instance, 'to_dict'):
        data = instance.to_dict()
        if isinstance(data, dict):
            return {k: _json_safe(v) for k, v in data.items()}
        return str(data)
    elif hasattr(instance, '__dict__'):
        return {k: _json_safe(v) for k, v in instance.__dict__.items() 
                if not k.startswith('_')}
    return str(instance)

@receiver(post_save)
def log_model_save(sender, instance, created, **kwargs):
    """记录模型保存操作"""
    # 排除日志模型自身和其他不需要记录的模型
    if sender.__name__ == 'OperationLog':
        return

    # Exclude User models to avoid type mismatch during login
    if sender.__name__ == 'User':
        return

    # 获取当前请求上下文（需要中间件支持）
    from .middleware import get_current_request
    request = get_current_request()

    if request and hasattr(request, 'user'):
        user = request.user if request.user.is_authenticated else None
        ip_address = get_client_ip(request)
        user_agent = get_user_agent(request)

        action = 'CREATE' if created else 'UPDATE'
        description = f"{'创建' if created else '更新'} {sender._meta.verbose_name}"
        try:
            description += f": {str(instance)}"
        except Exception:
            pass

        # 记录变更数据（仅更新操作）
        changes = None
        if not created:
            # 这里可以实现更复杂的变更检测逻辑
            changes = {'new': serialize_instance(instance)}

        try:
            OperationLog.objects.create(
                user=user,
                ip_address=ip_address,
                user_agent=user_agent,
                content_type=ContentType.objects.get_for_model(sender),
                object_id=instance.pk,
                action=action,
                description=description,
                changes=changes,
                category='data_op'
            )
        except Exception as e:
            logging.getLogger(__name__).error(f"Failed to create operation log: {e}")

@receiver(post_delete)
def log_model_delete(sender, instance, **kwargs):
    """记录模型删除操作"""
    if sender.__name__ == 'OperationLog':
        return

    if sender.__name__ == 'User':
        return

    from .middleware import get_current_request
    request = get_current_request()

    if request and hasattr(request, 'user'):
        user = request.user if request.user.is_authenticated else None
        ip_address = get_client_ip(request)
        user_agent = get_user_agent(request)

        description = f"删除 {sender._meta.verbose_name}"
        try:
            description += f": {str(instance)}"
        except Exception:
            pass
        changes = {'deleted': serialize_instance(instance)}

        try:
            OperationLog.objects.create(
                user=user,
                ip_address=ip_address,
                user_agent=user_agent,
                content_type=ContentType.objects.get_for_model(sender),
                object_id=instance.pk,
                action='DELETE',
                description=description,
                changes=changes,
                category='data_op'
            )
        except Exception as e:
            logging.getLogger(__name__).error(f"Failed to create operation log: {e}")