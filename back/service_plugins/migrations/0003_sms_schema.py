"""aliyun_sms Schema 扩展（PLG-3）：模板必填化 + 租户自有模式 AK/SK（仅控制库生效）。

- template_code 提升为必填：启用即要求配置完整，保证「已启用即可发送」；
- access_key_id / access_key_secret 仅 tenant_own 模式必填（modes 过滤，平台服务商模式不要求租户自备凭证）；
- 后续插件任务如再调整字段，以新增迁移覆盖，不改本迁移。
"""
from django.conf import settings
from django.db import migrations

NEW_TENANT_FIELDS = [
    {'key': 'access_key_id', 'label': 'AccessKey ID', 'modes': ['tenant_own'], 'required': True},
    {'key': 'access_key_secret', 'label': 'AccessKey Secret', 'secret': True, 'modes': ['tenant_own'], 'required': True},
]


def extend_aliyun_sms_schema(apps, schema_editor):
    alias = schema_editor.connection.alias
    if alias != settings.CONTROL_DB_ALIAS:
        return
    ServicePlugin = apps.get_model('service_plugins', 'ServicePlugin')
    plugin = ServicePlugin.objects.using(alias).filter(code='aliyun_sms').first()
    if plugin is None:
        return
    schema = dict(plugin.config_schema or {})
    fields = [dict(field) for field in (schema.get('fields') or [])]
    existing = {field.get('key') for field in fields}
    for field in NEW_TENANT_FIELDS:
        if field['key'] not in existing:
            fields.append(field)
    for field in fields:
        if field.get('key') == 'template_code':
            field['required'] = True
    schema['fields'] = fields
    plugin.config_schema = schema
    plugin.save(update_fields=['config_schema'])


class Migration(migrations.Migration):

    dependencies = [
        ('service_plugins', '0002_seed_plugins'),
    ]

    operations = [
        migrations.RunPython(extend_aliyun_sms_schema, migrations.RunPython.noop),
    ]
