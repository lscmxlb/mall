from django.conf import settings
from django.db import models


class WechatBinding(models.Model):
    """微信小程序 openid 与租户用户的绑定（存租户库，每租户独立小程序）。"""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='wechat_bindings', verbose_name='用户',
    )
    openid = models.CharField(max_length=64, unique=True, verbose_name='微信 openid')
    unionid = models.CharField(max_length=64, blank=True, default='', verbose_name='微信 unionid')
    session_key = models.CharField(max_length=128, blank=True, default='', verbose_name='会话密钥')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='绑定时间')
    last_login_at = models.DateTimeField(null=True, blank=True, verbose_name='最近登录')

    class Meta:
        verbose_name = '微信绑定'
        verbose_name_plural = '微信绑定'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.user_id} ← {self.openid}'


class LoginAlias(models.Model):
    """旧系统登录名/手机号别名，用于用户名改写后的登录兼容。"""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='login_aliases', verbose_name='用户',
    )
    alias = models.CharField(max_length=150, unique=True, verbose_name='登录别名')
    source = models.CharField(max_length=32, blank=True, default='', verbose_name='来源')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')

    class Meta:
        verbose_name = '登录别名'
        verbose_name_plural = '登录别名'

    def __str__(self):
        return self.alias
