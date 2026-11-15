from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models

class User(AbstractUser):
    """
    自定义用户模型
    """
    STATUS_CHOICES = [
        ('normal', '正常'),
        ('banned_comment', '禁止发言'),
        ('banned_login', '禁止登录'),
    ]

    name = models.CharField(max_length=100, verbose_name='姓名')
    phone = models.CharField(max_length=20, blank=True, verbose_name='电话号码')
    nickname = models.CharField(max_length=100, blank=True, verbose_name='昵称')
    gender = models.CharField(max_length=10, blank=True, choices=[('male', '男'), ('female', '女'), ('other', '其他')], verbose_name='性别')
    city = models.CharField(max_length=100, blank=True, verbose_name='城市')
    address = models.CharField(max_length=255, blank=True, verbose_name='地址')
    is_active = models.BooleanField(default=True, verbose_name='是否激活')
    user_status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='normal', verbose_name='用户状态')
    is_deleted = models.BooleanField(default=False, verbose_name='是否注销')
    deleted_at = models.DateTimeField(null=True, blank=True, verbose_name='注销时间')
    
    # 解决反向关系冲突
    groups = models.ManyToManyField(
        'auth.Group',
        related_name='custom_user_groups',
        blank=True,
        help_text='The groups this user belongs to.',
        verbose_name='groups'
    )
    user_permissions = models.ManyToManyField(
        'auth.Permission',
        related_name='custom_user_permissions',
        blank=True,
        help_text='Specific permissions for this user.',
        verbose_name='user permissions'
    )
    
    class Meta:
        verbose_name = '用户'
        verbose_name_plural = '用户'
        ordering = ['-date_joined']
    
    def __str__(self):
        return f'{self.username} - {self.name}'


class AdminProfile(models.Model):
    """管理员扩展信息（用户→部门的数据权限归属扩展位）"""
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='admin_profile', verbose_name='用户')
    department = models.ForeignKey(
        'roles.Department', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='admin_profiles', verbose_name='部门',
    )
    org = models.ForeignKey(
        'roles.Org', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='admin_profiles', verbose_name='所属组织',
    )
    phone = models.CharField(max_length=50, blank=True, verbose_name='工作电话')
    last_login_ip = models.CharField(max_length=50, blank=True, verbose_name='最后登录IP')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = '管理员信息'
        verbose_name_plural = '管理员信息'

    def __str__(self):
        return f'AdminProfile: {self.user.username}'


# P1 models
from users.models_p1 import *  # noqa: F401,F403
# P3 models (i18n)
from users.models_p3 import *  # noqa: F401,F403