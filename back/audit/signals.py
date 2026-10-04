from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from django.contrib.contenttypes.models import ContentType
from contextlib import contextmanager
from datetime import date, datetime, time
from decimal import Decimal
import json
import logging
import threading

from .models import OperationLog
from .utils import get_client_ip, get_user_agent

_audit_state = threading.local()


def audit_suspended():
    return getattr(_audit_state, 'suspended', False)


@contextmanager
def suspend_audit():
    """暂停本线程审计写入：批量/系统写入（租户迁移、控制平面请求）期间
    目标库可能尚无 audit_operationlog 表，写入失败会经 save_base 的
    mark_for_rollback_on_error 污染外层事务（如 get_or_create 的 atomic），
    导致业务写入被静默回滚。"""
    previous = getattr(_audit_state, 'suspended', False)
    _audit_state.suspended = True
    try:
        yield
    finally:
        _audit_state.suspended = previous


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
    if audit_suspended():
        return

    # 排除日志模型自身和其他不需要记录的模型
    if sender.__name__ == 'OperationLog':
        return

    # Exclude User models to avoid type mismatch during login
    if sender.__name__ == 'User':
        return

    # object_id 为整型字段：非整型主键模型（如 authtoken.Token 的 40 位字符串键）跳过。
    # 否则 OperationLog 写入失败被 save() 吞掉后，save_base 的
    # mark_for_rollback_on_error 会把外层事务（如 get_or_create 的 atomic）标脏回滚。
    if not isinstance(instance.pk, int):
        return

    # 框架内部模型不审计：请求内执行租户 migrate 时（provision_tenant），
    # Migration/ContentType/Permission 等表的建表尚未完成，写日志必然失败并污染迁移事务。
    if sender.__module__.startswith('django.'):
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
    if audit_suspended():
        return

    if sender.__name__ == 'OperationLog':
        return

    if sender.__name__ == 'User':
        return

    if not isinstance(instance.pk, int):
        return

    if sender.__module__.startswith('django.'):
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