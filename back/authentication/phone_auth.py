"""
手机号验证码登录 & 发送验证码
"""
import random
import logging
import base64
from django.core.cache import cache
from django.contrib.auth import login
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import csrf_exempt
import json

from django.contrib.auth.models import User
logger = logging.getLogger(__name__)

# 验证码有效期（秒）
SMS_CODE_TTL = 300  # 5 分钟
# 验证码发送间隔（秒）
SMS_CODE_INTERVAL = 60


def _send_sms_code(phone: str, code: str, tenant=None) -> bool:
    """
    发送短信验证码
    优先走租户插件通道（service_plugins 阿里云短信，PLG-3），其次旧阿里云通道（Config 表配置），
    均不可用时降级为开发模式（打印到控制台）。
    插件已启用但发送失败时抛 ServicePluginError（不静默回退，避免双发）。
    """
    from django.conf import settings

    # 插件通道：租户已启用 aliyun_sms 时优先
    from notifications.sms_gateway import send_verify_code
    if send_verify_code(tenant, phone, code) is not None:
        logger.info(f'短信验证码经插件通道发送: {phone}')
        return True

    # 尝试使用阿里云短信服务（旧通道）
    use_aliyun = getattr(settings, 'SMS_USE_ALIYUN', True)
    if use_aliyun:
        try:
            from notifications.sms_service import send_sms_code as ali_send
            return ali_send(phone, code)
        except RuntimeError:
            # 配置缺失或发送失败，降级为开发模式
            logger.warning('阿里云短信配置缺失，降级为开发模式')
        except ImportError:
            logger.warning('阿里云短信 SDK 未安装，降级为开发模式')

    # 开发模式：打印验证码
    print(f'\n========== SMS验证码 ==========\n手机号: {phone}\n验证码: {code}\n================================\n')

    # 记录发送日志
    try:
        from notifications.models import SMSLog
        SMSLog.objects.create(
            phone=phone,
            template='verify_code',
            content=f'您的验证码是：{code}，有效期5分钟',
            status='success',
        )
    except Exception:
        pass

    return True


@require_POST
@csrf_exempt
def send_sms_code(request):
    """
    POST /api/auth/sms/send/
    发送手机验证码
    请求体：{ "phone": "13800138000" }
    """
    try:
        data = json.loads(request.body)
        phone = data.get('phone', '').strip()
    except (json.JSONDecodeError, AttributeError):
        return JsonResponse({'message': '请求数据格式错误'}, status=400)

    if not phone:
        return JsonResponse({'message': '请输入手机号'}, status=400)

    # 简单手机号校验
    if not phone.startswith(('13', '14', '15', '16', '17', '18', '19')) or len(phone) != 11:
        return JsonResponse({'message': '手机号格式不正确'}, status=400)

    # 检查发送频率
    cache_key = f'sms_interval_{phone}'
    if cache.get(cache_key):
        return JsonResponse({'message': f'请{SMS_CODE_INTERVAL}秒后再获取验证码'}, status=400)

    # 生成6位验证码
    code = str(random.randint(100000, 999999))

    # 存入缓存（5分钟有效）
    cache.set(f'sms_code_{phone}', code, SMS_CODE_TTL)
    cache.set(f'sms_interval_{phone}', '1', SMS_CODE_INTERVAL)

    # 发送验证码
    from service_plugins.protocol import ServicePluginError

    try:
        _send_sms_code(phone, code, tenant=getattr(request, 'tenant', None))
    except ServicePluginError as exc:
        # 发送失败：释放验证码与间隔锁允许立即重试（失败原因已由网关留痕 SMSLog）
        cache.delete(f'sms_code_{phone}')
        cache.delete(f'sms_interval_{phone}')
        return JsonResponse({'message': str(exc)}, status=400)

    # 开发模式返回验证码
    from django.conf import settings
    if getattr(settings, 'DEBUG', False):
        return JsonResponse({'message': '验证码已发送', 'debug_code': code})
    return JsonResponse({'message': '验证码已发送'})


@require_POST
@csrf_exempt
def sms_login(request):
    """
    POST /api/auth/sms/login/
    手机号+验证码登录
    请求体：{ "phone": "13800138000", "code": "123456" }
    """
    try:
        data = json.loads(request.body)
        phone = data.get('phone', '').strip()
        code = data.get('code', '').strip()
    except (json.JSONDecodeError, AttributeError):
        return JsonResponse({'message': '请求数据格式错误'}, status=400)

    if not phone or not code:
        return JsonResponse({'message': '请输入手机号和验证码'}, status=400)

    # 校验验证码
    cached_code = cache.get(f'sms_code_{phone}')
    if not cached_code:
        return JsonResponse({'message': '验证码已过期，请重新获取'}, status=400)

    if cached_code != code:
        return JsonResponse({'message': '验证码错误'}, status=400)

    # 验证码正确，删除缓存
    cache.delete(f'sms_code_{phone}')

    # 查找或创建用户（通过手机号注册/登录）
    # 注意：使用 auth.User 因为 AUTH_USER_MODEL 指向它
    user = User.objects.filter(username=f'phone_{phone}').first()
    if not user:
        # 首次登录自动创建用户
        username = f'phone_{phone}'
        user = User.objects.create(
            username=username,
            first_name=phone,
        )

    if not user.is_active:
        return JsonResponse({'message': '账号已被禁用'}, status=403)

    # 登录
    login(request, user)
    request.session.set_expiry(3600)

    logger.info(f'[sms_login] user={user.username} session_key={request.session.session_key}')

    # Get the session data and encode as simple base64 (not Django signed)
    # This avoids signature validation issues when passed through proxy
    session_data = {'_auth_user_id': str(user.id)}
    encoded_session = base64.b64encode(json.dumps(session_data).encode()).decode()
    logger.info(f'[sms_login] encoded session (base64): {encoded_session[:30]}...')

    return JsonResponse({
        'id': user.id,
        'username': user.username,
        'email': user.email or '',
        'is_new_user': user.date_joined == user.last_login,
        'session_key': encoded_session,
    })
