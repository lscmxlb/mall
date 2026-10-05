"""P4-6 抖音渠道插件：Category 增加「渠道」+ 注册 douyin 插件（仅控制库生效）。

一期为调试环境确定性 mock（D15 交付顺序：抖音→视频号→小红书）；
生产接入需抖音开放平台资质与店铺授权链路，资质就绪后替换适配器实现，注册表契约不变。
"""
from django.conf import settings
from django.db import migrations, models


def seed_douyin_plugin(apps, schema_editor):
    alias = schema_editor.connection.alias
    if alias != settings.CONTROL_DB_ALIAS:
        return
    ServicePlugin = apps.get_model('service_plugins', 'ServicePlugin')
    ServicePlugin.objects.using(alias).update_or_create(
        code='douyin',
        defaults={
            'name': '抖音小店',
            'category': 'channel',
            'description': '抖音自媒体渠道（租户自有店铺）：同步商品与上架/下架；一期为调试环境模拟，生产接入需抖音开放平台资质。',
            'credential_modes': ['tenant_own'],
            'config_schema': {'fields': [
                {'key': 'shop_id', 'label': '店铺ID', 'required': True},
                {'key': 'app_key', 'label': 'AppKey', 'required': True},
                {'key': 'app_secret', 'label': 'AppSecret', 'secret': True, 'required': True},
            ]},
            'platform_config_schema': {'fields': []},
            'sort': 60,
            'is_active': True,
        },
    )


class Migration(migrations.Migration):

    dependencies = [
        ('service_plugins', '0004_oss_schema'),
    ]

    operations = [
        migrations.AlterField(
            model_name='serviceplugin',
            name='category',
            field=models.CharField(
                choices=[
                    ('payment', '支付'), ('sms', '短信'), ('storage', '存储'),
                    ('sign', '电子签'), ('channel', '渠道'), ('other', '其他'),
                ],
                default='other', max_length=16, verbose_name='分类',
            ),
        ),
        migrations.RunPython(seed_douyin_plugin, migrations.RunPython.noop),
    ]
