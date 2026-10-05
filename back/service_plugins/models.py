"""插件层（D25）：服务插件注册表 + 租户开通状态 + 回调留痕，全部存控制平面。

- ServicePlugin：平台注册的可用插件（凭证模式/配置 Schema/平台侧配置）；
- TenantPlugin：某租户对某插件的申请-审核-启用状态机与加密配置；
- PluginCallbackLog：外部回调原始留痕（排障/对账用），不参与业务。
"""
from django.db import models
from django.utils import timezone


class CredentialMode(models.TextChoices):
    PLATFORM_PROVIDER = 'platform_provider', '平台服务商'
    TENANT_OWN = 'tenant_own', '租户自有'


def schema_fields(schema):
    """从 Schema JSON 中取字段列表（容错：非 dict/缺 fields 时返回空）。"""
    if not isinstance(schema, dict):
        return []
    fields = schema.get('fields')
    return fields if isinstance(fields, list) else []


class ServicePlugin(models.Model):
    """服务插件注册表（平台平面）"""

    class Category(models.TextChoices):
        PAYMENT = 'payment', '支付'
        SMS = 'sms', '短信'
        STORAGE = 'storage', '存储'
        SIGN = 'sign', '电子签'
        CHANNEL = 'channel', '渠道'
        OTHER = 'other', '其他'

    code = models.SlugField(max_length=64, unique=True, verbose_name='插件编码')
    name = models.CharField(max_length=64, verbose_name='插件名称')
    category = models.CharField(max_length=16, choices=Category.choices, default=Category.OTHER, verbose_name='分类')
    description = models.TextField(blank=True, default='', verbose_name='说明')
    credential_modes = models.JSONField(default=list, verbose_name='允许的凭证模式')
    config_schema = models.JSONField(default=dict, blank=True, verbose_name='租户配置 Schema')
    platform_config_schema = models.JSONField(default=dict, blank=True, verbose_name='平台配置 Schema')
    platform_config = models.JSONField(default=dict, blank=True, verbose_name='平台侧配置（密文字段已加密）')
    sort = models.PositiveIntegerField(default=0, verbose_name='排序')
    is_active = models.BooleanField(default=True, verbose_name='启用')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        verbose_name = '服务插件'
        verbose_name_plural = '服务插件'
        ordering = ['sort', 'id']

    def __str__(self):
        return f'{self.name} ({self.code})'

    @property
    def tenant_schema_fields(self):
        return schema_fields(self.config_schema)

    @property
    def platform_schema_fields(self):
        return schema_fields(self.platform_config_schema)

    @property
    def secret_keys(self):
        return [f['key'] for f in self.tenant_schema_fields if f.get('secret')]

    @property
    def required_keys(self):
        return [f['key'] for f in self.tenant_schema_fields if f.get('required', True)]

    @property
    def platform_secret_keys(self):
        return [f['key'] for f in self.platform_schema_fields if f.get('secret')]

    @property
    def platform_required_keys(self):
        return [f['key'] for f in self.platform_schema_fields if f.get('required', True)]


class TenantPlugin(models.Model):
    """租户插件开通状态（控制平面，配置密文字段落库加密）"""

    class Status(models.TextChoices):
        APPLIED = 'applied', '待审核'
        APPROVED = 'approved', '已通过'
        ENABLED = 'enabled', '已启用'
        DISABLED = 'disabled', '已停用'
        REJECTED = 'rejected', '已驳回'

    tenant = models.ForeignKey(
        'tenants.Tenant', on_delete=models.CASCADE, related_name='service_plugins', verbose_name='租户',
    )
    plugin = models.ForeignKey(
        ServicePlugin, on_delete=models.CASCADE, related_name='tenant_plugins', verbose_name='插件',
    )
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.APPLIED, verbose_name='状态')
    credential_mode = models.CharField(
        max_length=32, choices=CredentialMode.choices, default=CredentialMode.TENANT_OWN, verbose_name='凭证模式',
    )
    config = models.JSONField(default=dict, blank=True, verbose_name='租户配置（密文字段已加密）')
    apply_note = models.CharField(max_length=255, blank=True, default='', verbose_name='申请备注')
    review_note = models.CharField(max_length=255, blank=True, default='', verbose_name='审核备注')
    applied_at = models.DateTimeField(default=timezone.now, verbose_name='申请时间')
    approved_at = models.DateTimeField(null=True, blank=True, verbose_name='审核时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        verbose_name = '租户插件'
        verbose_name_plural = '租户插件'
        ordering = ['id']
        constraints = [models.UniqueConstraint(fields=['tenant', 'plugin'], name='uniq_tenant_plugin')]

    def __str__(self):
        return f'{self.tenant.code} - {self.plugin.code}: {self.status}'


class PluginCallbackLog(models.Model):
    """外部回调留痕（只追加，不改写）"""

    tenant = models.ForeignKey(
        'tenants.Tenant', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='plugin_callbacks', verbose_name='租户',
    )
    tenant_code = models.CharField(max_length=64, blank=True, default='', verbose_name='租户编码快照')
    plugin_code = models.CharField(max_length=64, verbose_name='插件编码')
    domain = models.CharField(max_length=253, blank=True, default='', verbose_name='请求域名')
    raw_body = models.TextField(blank=True, default='', verbose_name='原始报文（截断）')
    remote_ip = models.CharField(max_length=64, blank=True, default='', verbose_name='来源 IP')
    success = models.BooleanField(default=False, verbose_name='处理成功')
    result = models.TextField(blank=True, default='', verbose_name='处理结果（截断）')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='时间')

    class Meta:
        verbose_name = '插件回调留痕'
        verbose_name_plural = '插件回调留痕'
        ordering = ['-id']

    def __str__(self):
        return f'{self.plugin_code} @ {self.created_at:%Y-%m-%d %H:%M:%S}'
