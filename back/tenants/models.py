from django.db import models


class Tenant(models.Model):
    """租户（控制平面）"""

    class Status(models.TextChoices):
        PROVISIONING = 'provisioning', '开通中'
        ACTIVE = 'active', '正常'
        SUSPENDED = 'suspended', '已停服'
        ARCHIVED = 'archived', '已归档'

    code = models.SlugField(max_length=64, unique=True, verbose_name='租户编码')
    name = models.CharField(max_length=128, verbose_name='租户名称')
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PROVISIONING, verbose_name='状态')
    db_name = models.CharField(max_length=128, unique=True, verbose_name='租户库名')
    wx_appid = models.CharField(max_length=64, blank=True, default='', verbose_name='微信小程序 AppID')
    wx_secret_encrypted = models.TextField(blank=True, default='', verbose_name='微信小程序 Secret（加密）')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        verbose_name = '租户'
        verbose_name_plural = '租户'
        ordering = ['id']

    def __str__(self):
        return f'{self.name} ({self.code})'

    @property
    def wx_secret(self):
        from .security import decrypt_secret
        return decrypt_secret(self.wx_secret_encrypted)

    @wx_secret.setter
    def wx_secret(self, raw):
        from .security import encrypt_secret
        self.wx_secret_encrypted = encrypt_secret(raw or '')

    @property
    def wechat_configured(self):
        return bool(self.wx_appid and self.wx_secret_encrypted)


class DomainBinding(models.Model):
    """域名绑定（主域名 = 计费单位）"""

    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='domains', verbose_name='租户')
    # 小写完整主机名，不含端口；写入时统一归一化
    domain = models.CharField(max_length=253, unique=True, verbose_name='域名')
    is_primary = models.BooleanField(default=False, verbose_name='主域名')
    verified = models.BooleanField(default=False, verbose_name='已验证')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')

    class Meta:
        verbose_name = '域名绑定'
        verbose_name_plural = '域名绑定'
        ordering = ['-is_primary', 'domain']

    def __str__(self):
        return self.domain

    def save(self, *args, **kwargs):
        self.domain = self.domain.strip().lower()
        super().save(*args, **kwargs)


class Subscription(models.Model):
    """订阅（一条/年，计费域名为主域名快照）"""

    class Status(models.TextChoices):
        ACTIVE = 'active', '有效'
        GRACE = 'grace', '宽限期'
        EXPIRED = 'expired', '已到期'

    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='subscriptions', verbose_name='租户')
    domain = models.CharField(max_length=253, verbose_name='计费域名')
    start_date = models.DateField(verbose_name='开始日期')
    end_date = models.DateField(verbose_name='结束日期')
    amount = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='年费金额')
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE, verbose_name='状态')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')

    class Meta:
        verbose_name = '订阅'
        verbose_name_plural = '订阅'
        ordering = ['-end_date']

    def __str__(self):
        return f'{self.tenant.code} {self.domain} → {self.end_date}'


class ModuleRegistry(models.Model):
    """产品模块定义（D7：默认全开，后续按模块计费不改 schema）"""

    code = models.SlugField(max_length=64, unique=True, verbose_name='模块编码')
    name = models.CharField(max_length=64, verbose_name='模块名称')
    description = models.TextField(blank=True, default='', verbose_name='说明')
    is_default_enabled = models.BooleanField(default=True, verbose_name='默认开通')
    sort = models.PositiveIntegerField(default=0, verbose_name='排序')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')

    class Meta:
        verbose_name = '产品模块'
        verbose_name_plural = '产品模块'
        ordering = ['sort', 'id']

    def __str__(self):
        return f'{self.name} ({self.code})'


class TenantModule(models.Model):
    """租户模块开通状态"""

    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='tenant_modules', verbose_name='租户')
    module = models.ForeignKey(ModuleRegistry, on_delete=models.CASCADE, related_name='tenant_modules', verbose_name='模块')
    enabled = models.BooleanField(default=True, verbose_name='已开通')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        verbose_name = '租户模块'
        verbose_name_plural = '租户模块'
        constraints = [models.UniqueConstraint(fields=['tenant', 'module'], name='uniq_tenant_module')]

    def __str__(self):
        return f'{self.tenant.code} - {self.module.code}: {"on" if self.enabled else "off"}'
