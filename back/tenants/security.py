"""控制平面密钥加密工具（Fernet 对称加密，密钥派生自 DJANGO_SECRET_KEY）。

用途：租户级外部服务密钥（微信小程序 Secret 等）入库加密（基线约定）。
注意：DJANGO_SECRET_KEY 轮换会导致既有密文不可解，需重新录入密钥。
"""
import base64
import hashlib
import logging

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings

logger = logging.getLogger(__name__)

_SALT = 'mall-control-plane-secrets'


def _fernet():
    digest = hashlib.sha256(f'{settings.SECRET_KEY}:{_SALT}'.encode()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_secret(raw):
    """加密明文密钥；空值返回空串。"""
    if not raw:
        return ''
    return _fernet().encrypt(raw.encode()).decode()


def decrypt_secret(token):
    """解密密钥；空值返回空串；密钥轮换导致解密失败时返回空串并告警。"""
    if not token:
        return ''
    try:
        return _fernet().decrypt(token.encode()).decode()
    except (InvalidToken, ValueError):
        logger.warning('控制平面密钥解密失败（DJANGO_SECRET_KEY 可能已轮换）')
        return ''
