"""全局审计信号：字段级 diff + 平面感知落库。

- `pre_save` 取出旧值快照（按保存用库查询），`post_save` 只记录真正变化的字段：
  `changes = {field: {old, new}}`（值经 JSON 安全化；跳过 auto_now 字段）。
- 请求平面：默认写租户库 `audit.OperationLog`；`/console/` 请求由
  `audit_on_control_plane()` 标记后改写控制库 `console.ControlOperationLog`。
- `suspend_audit()` 仍用于租户迁移/开通等系统写入（目标库可能尚无审计表）。
"""
from contextlib import contextmanager
from datetime import date, datetime, time
from decimal import Decimal
import logging
import threading

from django.contrib.contenttypes.models import ContentType
from django.db.models.signals import post_delete, post_save, pre_save
from django.dispatch import receiver

from .models import OperationLog
from .utils import get_client_ip, get_user_agent

logger = logging.getLogger(__name__)

PLANE_TENANT = 'tenant'
PLANE_CONTROL = 'control'

_audit_state = threading.local()


def audit_suspended():
    return getattr(_audit_state, 'suspended', False)


@contextmanager
def suspend_audit():
    """暂停本线程审计写入：批量/系统写入（租户迁移、控制平面请求）期间
    目标库可能尚无审计表，写入失败会经 save_base 的
    mark_for_rollback_on_error 污染外层事务（如 get_or_create 的 atomic），
    导致业务写入被静默回滚。"""
    previous = getattr(_audit_state, 'suspended', False)
    _audit_state.suspended = True
    try:
        yield
    finally:
        _audit_state.suspended = previous


def audit_plane():
    return getattr(_audit_state, 'plane', PLANE_TENANT)


@contextmanager
def audit_on_control_plane():
    """标记本线程写控制平面审计表（/console/ 请求）。"""
    previous = audit_plane()
    _audit_state.plane = PLANE_CONTROL
    try:
        yield
    finally:
        _audit_state.plane = previous


def _json_safe(value):
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, bytes):
        return f'<binary {len(value)} bytes>'
    if value is None or isinstance(value, (str, int, float, bool, list, dict)):
        return value
    return str(value)


def serialize_instance(instance):
    """序列化模型实例为 JSON 安全字典（删除留痕等场景使用）"""
    if hasattr(instance, 'to_dict'):
        data = instance.to_dict()
        if isinstance(data, dict):
            return {k: _json_safe(v) for k, v in data.items()}
        return str(data)
    elif hasattr(instance, '__dict__'):
        return {k: _json_safe(v) for k, v in instance.__dict__.items()
                if not k.startswith('_')}
    return str(instance)


def snapshot_instance(instance):
    """字段级快照：{字段名: JSON 安全值}；跳过 auto_now 字段（updated_at 每次保存都变）。"""
    data = {}
    for field in instance._meta.concrete_fields:
        if getattr(field, 'auto_now', False):
            continue
        try:
            value = getattr(instance, field.attname)
        except Exception:
            continue
        data[field.name] = _json_safe(value)
    return data


def diff_snapshots(old, new):
    """比较两份快照，只返回变化字段：{field: {'old': ..., 'new': ...}}。"""
    return {
        field: {'old': old.get(field), 'new': value}
        for field, value in new.items()
        if old.get(field) != value
    }


def _should_audit(sender, instance):
    # 排除日志模型自身；User 模型避免登录链路类型错乱；非整型主键跳过（authtoken.Token）
    if sender.__name__ in ('OperationLog', 'ControlOperationLog', 'User'):
        return False
    if sender.__module__.startswith('django.'):
        return False
    return isinstance(instance.pk, int)


def _audit_target():
    """当前平面应写入的审计模型与目标库别名（None 走路由默认库）。"""
    if audit_plane() == PLANE_CONTROL:
        from django.conf import settings

        from console.models import ControlOperationLog

        return ControlOperationLog, settings.CONTROL_DB_ALIAS
    return OperationLog, None


def _write_log(sender, instance, *, action, description, changes, category='data_op'):
    from .middleware import get_current_request

    request = get_current_request()
    if not request or not hasattr(request, 'user'):
        return
    try:
        target, db = _audit_target()
        # 审计表与 contenttypes 必须同库：控制平面表在 control 库，
        # ContentType 需在 control 库取/建，否则外键指向他库行（SQLite 外键开启时直接失败）。
        manager = ContentType.objects
        if db:
            manager = manager.db_manager(db)
        # 用户按主键写入：/console/ 请求的 request.user 来自 default 连接（已切控制库），
        # 与 control 别名的日志行跨别名，直接赋实例会被 allow_relation 拒绝。
        user = request.user
        target.objects.create(
            user_id=user.pk if user.is_authenticated else None,
            ip_address=get_client_ip(request),
            user_agent=get_user_agent(request),
            content_type=manager.get_for_model(sender),
            object_id=instance.pk,
            action=action,
            description=description,
            changes=changes,
            category=category,
        )
    except Exception as e:
        logger.error(f"Failed to create operation log: {e}")


@receiver(pre_save)
def capture_previous_values(sender, instance, raw=False, using=None, **kwargs):
    """更新前取旧值快照，供 post_save 计算字段级 diff。"""
    if raw or audit_suspended() or not _should_audit(sender, instance):
        return
    if instance._state.adding:
        return
    try:
        old = sender._base_manager.using(using).filter(pk=instance.pk).first()
    except Exception as e:
        logger.error(f"Failed to read previous state: {e}")
        return
    if old is not None:
        instance._audit_old_values = snapshot_instance(old)


@receiver(post_save)
def log_model_save(sender, instance, created, **kwargs):
    """记录模型保存操作（更新记字段级 diff）。"""
    if audit_suspended():
        return
    if not _should_audit(sender, instance):
        return

    description = f"{'创建' if created else '更新'} {sender._meta.verbose_name}"
    try:
        description += f": {str(instance)}"
    except Exception:
        pass

    changes = None
    if not created:
        old_values = getattr(instance, '_audit_old_values', None)
        if old_values is not None:
            changes = diff_snapshots(old_values, snapshot_instance(instance)) or None
        else:
            # 未能取到旧值（如 raw 写入）时退回全量快照，避免审计断档
            changes = {'new': serialize_instance(instance)}

    _write_log(
        sender, instance,
        action='CREATE' if created else 'UPDATE',
        description=description,
        changes=changes,
    )


@receiver(post_delete)
def log_model_delete(sender, instance, **kwargs):
    """记录模型删除操作"""
    if audit_suspended():
        return
    if not _should_audit(sender, instance):
        return

    description = f"删除 {sender._meta.verbose_name}"
    try:
        description += f": {str(instance)}"
    except Exception:
        pass

    _write_log(
        sender, instance,
        action='DELETE',
        description=description,
        changes={'deleted': serialize_instance(instance)},
    )