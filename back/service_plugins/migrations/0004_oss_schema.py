"""aliyun_oss Schema 重构（PLG-4）：双模式口径清晰化（仅控制库生效）。

- 租户自有模式（tenant_own）：AK/SK 与 bucket/endpoint 均为租户必填（modes 过滤）；
- 平台共享模式（platform_provider）：租户仅可选配置 path_prefix（对象键前缀，用于租户隔离）；
- 平台侧 Schema 不变（AK/SK + bucket + endpoint）。
- 后续插件任务如再调整字段，以新增迁移覆盖，不改本迁移。
"""
from django.conf import settings
from django.db import migrations

NEW_TENANT_FIELDS = [
    {'key': 'path_prefix', 'label': '路径前缀', 'required': False},
    {'key': 'access_key_id', 'label': 'AccessKey ID', 'modes': ['tenant_own'], 'required': True},
    {'key': 'access_key_secret', 'label': 'AccessKey Secret', 'secret': True, 'modes': ['tenant_own'], 'required': True},
    {'key': 'bucket', 'label': 'Bucket', 'modes': ['tenant_own'], 'required': True},
    {'key': 'endpoint', 'label': 'Endpoint', 'modes': ['tenant_own'], 'required': True},
]

NEW_DESCRIPTION = '阿里云对象存储（商品图/文件托管）：平台共享 Bucket（按路径前缀隔离）或租户自有 Bucket。'


def reshape_aliyun_oss_schema(apps, schema_editor):
    alias = schema_editor.connection.alias
    if alias != settings.CONTROL_DB_ALIAS:
        return
    ServicePlugin = apps.get_model('service_plugins', 'ServicePlugin')
    plugin = ServicePlugin.objects.using(alias).filter(code='aliyun_oss').first()
    if plugin is None:
        return
    plugin.config_schema = {'fields': NEW_TENANT_FIELDS}
    plugin.description = NEW_DESCRIPTION
    plugin.save(update_fields=['config_schema', 'description'])


class Migration(migrations.Migration):

    dependencies = [
        ('service_plugins', '0003_sms_schema'),
    ]

    operations = [
        migrations.RunPython(reshape_aliyun_oss_schema, migrations.RunPython.noop),
    ]
