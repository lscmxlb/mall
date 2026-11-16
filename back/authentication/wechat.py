"""微信小程序服务：租户凭证读取与 code2session 换取 openid。

- 凭证来源：控制平面 Tenant.wx_appid / wx_secret（加密入库，D23 细化）；
- 本地/测试（DEBUG 或 TESTING）且租户未配置凭证时：按 code 确定性模拟 openid，便于全链路联调；
- 生产未配置凭证：直接拒绝（避免可被伪造登录的通道）。
"""
import json
import logging
import urllib.parse
import urllib.request

from django.conf import settings

logger = logging.getLogger(__name__)

CODE2SESSION_URL = 'https://api.weixin.qq.com/sns/jscode2session'
TIMEOUT_SECONDS = 5


class WechatError(Exception):
    """微信服务交互失败（含未配置凭证）。"""


def tenant_wechat_config(tenant):
    """返回 {'appid', 'secret'}；未配置返回 None。"""
    if tenant is None:
        return None
    appid = (tenant.wx_appid or '').strip()
    secret = (tenant.wx_secret or '').strip()
    if not appid or not secret:
        return None
    return {'appid': appid, 'secret': secret}


def code2session(tenant, code):
    """js_code 换取 openid；返回 dict（openid/unionid/session_key/mock）。"""
    config = tenant_wechat_config(tenant)
    if config is None:
        if getattr(settings, 'MOCK_EXTERNAL_SERVICES', settings.DEBUG):
            return {'openid': f'dev_{code}', 'session_key': '', 'unionid': '', 'mock': True}
        raise WechatError('该租户未配置微信小程序凭证')

    params = urllib.parse.urlencode({
        'appid': config['appid'],
        'secret': config['secret'],
        'js_code': code,
        'grant_type': 'authorization_code',
    })
    request = urllib.request.Request(f'{CODE2SESSION_URL}?{params}')
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as resp:
            data = json.loads(resp.read().decode('utf-8'))
    except Exception as exc:  # 网络异常/SDK 层错误统一转为业务错误
        logger.warning('code2session 请求失败: %s', exc)
        raise WechatError('微信服务暂时不可用，请稍后再试')

    if data.get('errcode'):
        logger.warning('code2session 返回错误: %s', data)
        raise WechatError(f"微信登录失败（{data.get('errcode')}）：{data.get('errmsg', '')}")
    if not data.get('openid'):
        raise WechatError('微信登录失败：未返回 openid')
    data['mock'] = False
    return data
