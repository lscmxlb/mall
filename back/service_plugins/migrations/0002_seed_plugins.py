"""插件注册表种子：微信支付/阿里云短信/阿里云 OSS/银盛支付/大鸿签电子签（仅控制库生效）。

config_schema 为租户侧字段；platform_config_schema 为平台侧字段（platform_provider 模式使用）。
后续插件任务（PLG-2~PLG-5）如调整字段，以新增迁移覆盖，不改本迁移。
"""
from django.conf import settings
from django.db import migrations

PLUGINS = [
    {
        'code': 'wechat_pay',
        'name': '微信支付',
        'category': 'payment',
        'description': '微信支付（服务商模式）：平台持有服务商资质，租户配置子商户号后启用小程序/JSAPI 支付与退款。',
        'credential_modes': ['platform_provider', 'tenant_own'],
        'config_schema': {'fields': [
            {'key': 'sub_mch_id', 'label': '子商户号', 'required': True},
            {'key': 'sub_appid', 'label': '子商户 AppID', 'required': False},
        ]},
        'platform_config_schema': {'fields': [
            {'key': 'mch_id', 'label': '服务商商户号', 'secret': True, 'required': True},
            {'key': 'api_v3_key', 'label': 'APIv3 密钥', 'secret': True, 'required': True},
            {'key': 'cert_serial_no', 'label': '证书序列号', 'secret': True, 'required': True},
            {'key': 'private_key', 'label': '商户私钥', 'secret': True, 'required': True},
        ]},
        'sort': 10,
    },
    {
        'code': 'aliyun_sms',
        'name': '阿里云短信',
        'category': 'sms',
        'description': '阿里云短信服务（验证码/订单通知），支持签名与模板配置。',
        'credential_modes': ['platform_provider', 'tenant_own'],
        'config_schema': {'fields': [
            {'key': 'sign_name', 'label': '短信签名', 'required': True},
            {'key': 'template_code', 'label': '默认模板 Code', 'required': False},
        ]},
        'platform_config_schema': {'fields': [
            {'key': 'access_key_id', 'label': 'AccessKey ID', 'secret': True, 'required': True},
            {'key': 'access_key_secret', 'label': 'AccessKey Secret', 'secret': True, 'required': True},
        ]},
        'sort': 20,
    },
    {
        'code': 'aliyun_oss',
        'name': '阿里云 OSS',
        'category': 'storage',
        'description': '阿里云对象存储（商品图/文件托管），租户可覆盖 bucket/endpoint 与路径前缀。',
        'credential_modes': ['platform_provider', 'tenant_own'],
        'config_schema': {'fields': [
            {'key': 'bucket', 'label': 'Bucket 覆盖', 'required': False},
            {'key': 'endpoint', 'label': 'Endpoint 覆盖', 'required': False},
            {'key': 'path_prefix', 'label': '路径前缀', 'required': False},
        ]},
        'platform_config_schema': {'fields': [
            {'key': 'access_key_id', 'label': 'AccessKey ID', 'secret': True, 'required': True},
            {'key': 'access_key_secret', 'label': 'AccessKey Secret', 'secret': True, 'required': True},
            {'key': 'bucket', 'label': 'Bucket', 'required': True},
            {'key': 'endpoint', 'label': 'Endpoint', 'required': True},
        ]},
        'sort': 30,
    },
    {
        'code': 'yspay',
        'name': '银盛支付',
        'category': 'payment',
        'description': '银盛支付（租户自有商户号）。',
        'credential_modes': ['tenant_own'],
        'config_schema': {'fields': [
            {'key': 'merchant_no', 'label': '商户号', 'required': True},
            {'key': 'secret', 'label': '商户密钥', 'secret': True, 'required': True},
        ]},
        'platform_config_schema': {'fields': []},
        'sort': 40,
    },
    {
        'code': 'ehq_sign',
        'name': '大鸿签电子签',
        'category': 'sign',
        'description': '大鸿签电子合同签署（租户自有账号）。',
        'credential_modes': ['tenant_own'],
        'config_schema': {'fields': [
            {'key': 'app_id', 'label': 'AppID', 'required': True},
            {'key': 'app_secret', 'label': 'AppSecret', 'secret': True, 'required': True},
        ]},
        'platform_config_schema': {'fields': []},
        'sort': 50,
    },
]


def seed_plugins(apps, schema_editor):
    alias = schema_editor.connection.alias
    if alias != settings.CONTROL_DB_ALIAS:
        return
    ServicePlugin = apps.get_model('service_plugins', 'ServicePlugin')
    for item in PLUGINS:
        ServicePlugin.objects.using(alias).update_or_create(
            code=item['code'],
            defaults={
                'name': item['name'],
                'category': item['category'],
                'description': item['description'],
                'credential_modes': item['credential_modes'],
                'config_schema': item['config_schema'],
                'platform_config_schema': item['platform_config_schema'],
                'sort': item['sort'],
                'is_active': True,
            },
        )


class Migration(migrations.Migration):

    dependencies = [
        ('service_plugins', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(seed_plugins, migrations.RunPython.noop),
    ]
