"""阿里云短信 Core 直连（PLG-3）：仅封装 SDK 调用，凭证由适配器按模式提供。

- 生产路径唯一出口；DEBUG/TESTING 的确定性 mock 由适配器承担（不发网络请求）；
- 非 OK 回执与网络/签名异常统一转 ServicePluginError，由调用链转 400。
"""
import json

from .protocol import ServicePluginError

ENDPOINT = 'dysmsapi.aliyuncs.com'


def send_sms(*, access_key_id, access_key_secret, phone_numbers, sign_name, template_code, template_param):
    """发送短信（支持逗号分隔多号码）。成功返回 {code, biz_id, request_id}。"""
    from alibabacloud_dysmsapi20170525.client import Client
    from alibabacloud_dysmsapi20170525.models import SendSmsRequest
    from alibabacloud_tea_openapi.models import Config as AliConfig

    client = Client(AliConfig(
        access_key_id=access_key_id,
        access_key_secret=access_key_secret,
        endpoint=ENDPOINT,
    ))
    request = SendSmsRequest(
        phone_numbers=phone_numbers,
        sign_name=sign_name,
        template_code=template_code,
        template_param=json.dumps(template_param or {}, ensure_ascii=False),
    )
    try:
        response = client.send_sms(request)
    except Exception as exc:
        # SDK 各层异常（参数/网络/签名）统一转插件错误，调用方只需捕获一种
        raise ServicePluginError(f'阿里云短信调用失败：{exc}') from exc
    body = getattr(response, 'body', None)
    if body is None or body.code != 'OK':
        detail = getattr(body, 'message', '') if body else ''
        raise ServicePluginError(f'阿里云短信发送失败：{detail or "上游无响应"}')
    return {
        'code': body.code,
        'biz_id': getattr(body, 'biz_id', '') or '',
        'request_id': getattr(body, 'request_id', '') or '',
    }
