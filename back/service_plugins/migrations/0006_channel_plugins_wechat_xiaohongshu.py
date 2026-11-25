"""P4-7 自媒体渠道插件：注册 wechat_channels / xiaohongshu（仅控制库生效）。

一期为调试环境确定性 mock（D15 交付顺序：抖音→视频号→小红书）；
生产接入需视频号小店开放能力与小红书开放平台资质，就绪后替换适配器实现，注册表契约不变。
"""
from django.conf import settings
from django.db import migrations


PLUGINS = [
    {
        'code': 'wechat_channels',
        'name': '视频号小店',
        'description': '视频号自媒体渠道（租户自有店铺）：同步商品与上架/下架；一期为调试环境模拟，生产接入需视频号小店开放能力。',
        'sort': 61,
    },
    {
        'code': 'xiaohongshu',
        'name': '小红书小店',
        'description': '小红书自媒体渠道（租户自有店铺）：同步商品与上架/下架；一期为调试环境模拟，生产接入需小红书开放平台资质。',
        'sort': 62,
    },
]

CONFIG_SCHEMA = {'fields': [
    {'key': 'shop_id', 'label': '店铺ID', 'required': True},
    {'key': 'app_key', 'label': 'AppKey', 'required': True},
    {'key': 'app_secret', 'label': 'AppSecret', 'secret': True, 'required': True},
]}


def seed_channel_plugins(apps, schema_editor):
    alias = schema_editor.connection.alias
    if alias != settings.CONTROL_DB_ALIAS:
        return
    ServicePlugin = apps.get_model('service_plugins', 'ServicePlugin')
    for item in PLUGINS:
        ServicePlugin.objects.using(alias).update_or_create(
            code=item['code'],
            defaults={
                'name': item['name'],
                'category': 'channel',
                'description': item['description'],
                'credential_modes': ['tenant_own'],
                'config_schema': CONFIG_SCHEMA,
                'platform_config_schema': {'fields': []},
                'sort': item['sort'],
                'is_active': True,
            },
        )


class Migration(migrations.Migration):

    dependencies = [
        ('service_plugins', '0005_douyin_plugin'),
    ]

    operations = [
        migrations.RunPython(seed_channel_plugins, migrations.RunPython.noop),
    ]