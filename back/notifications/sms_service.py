"""
阿里云短信服务
从 Config 表中读取配置，封装短信发送逻辑
"""
import json
import logging

from batch.models import Config

logger = logging.getLogger(__name__)


def _get_sms_config(key: str) -> str:
    """从 Config 表获取短信配置"""
    try:
        config = Config.objects.get(key=f'sms_{key}', group='sms')
        return config.value
    except Config.DoesNotExist:
        raise RuntimeError(f'短信配置缺失: sms_{key}')


def _get_sms_client():
    """初始化阿里云短信客户端"""
    from alibabacloud_dysmsapi20170525.client import Client
    from alibabacloud_tea_openapi.models import Config as AliConfig

    access_key_id = _get_sms_config('access_key_id')
    access_key_secret = _get_sms_config('access_key_secret')

    ali_config = AliConfig(
        access_key_id=access_key_id,
        access_key_secret=access_key_secret,
        endpoint='dysmsapi.aliyuncs.com',
    )
    return Client(ali_config)


def send_sms_code(phone: str, code: str) -> bool:
    """
    发送验证码短信
    :param phone: 手机号
    :param code: 验证码
    :return: 是否发送成功
    """
    from alibabacloud_dysmsapi20170525.models import SendSmsRequest

    sign_name = _get_sms_config('sign_name')
    template_code = _get_sms_config('template_code')

    client = _get_sms_client()

    request = SendSmsRequest(
        phone_numbers=phone,
        sign_name=sign_name,
        template_code=template_code,
        template_param=json.dumps({'code': code}),
    )

    response = client.send_sms(request)

    # 记录发送日志
    try:
        from notifications.models import SMSLog
        SMSLog.objects.create(
            phone=phone,
            template='verify_code',
            content=f'您的验证码是：{code}，有效期5分钟',
            status='success' if response.body.code == 'OK' else 'failed',
        )
    except Exception:
        pass

    if response.body.code == 'OK':
        logger.info(f'短信发送成功: {phone}')
        return True
    else:
        logger.error(f'短信发送失败: {phone}, code={response.body.code}, message={response.body.message}')
        raise RuntimeError(f'短信发送失败: {response.body.message}')


def send_sms(phone: str, template_param: dict) -> bool:
    """
    发送自定义模板短信
    :param phone: 手机号
    :param template_param: 模板变量字典，如 {"code": "123456", "name": "张三"}
    :return: 是否发送成功
    """
    from alibabacloud_dysmsapi20170525.models import SendSmsRequest

    sign_name = _get_sms_config('sign_name')
    template_code = _get_sms_config('template_code')

    client = _get_sms_client()

    request = SendSmsRequest(
        phone_numbers=phone,
        sign_name=sign_name,
        template_code=template_code,
        template_param=json.dumps(template_param),
    )

    response = client.send_sms(request)

    if response.body.code == 'OK':
        logger.info(f'短信发送成功: {phone}')
        return True
    else:
        logger.error(f'短信发送失败: {phone}, code={response.body.code}, message={response.body.message}')
        raise RuntimeError(f'短信发送失败: {response.body.message}')
