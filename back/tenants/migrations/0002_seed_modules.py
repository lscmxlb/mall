from django.db import migrations

MODULES = [
    ('mall', '商城', 'H5 商城渠道（自营，可选入驻模式）', 10),
    ('media', '自媒体', '抖音/视频号/小红书内容与带货渠道', 20),
    ('store', '门店', '线下门店档案与门店订单', 30),
    ('purchase', '采购', '供应商往来、采购单与应付', 40),
    ('production', '生产', 'BOM、生产单与成本归集', 50),
    ('warehouse', '仓储', '仓库档案与库存流水', 60),
    ('finance', '财务', '应收应付与成本核算', 70),
]


def seed_modules(apps, schema_editor):
    ModuleRegistry = apps.get_model('tenants', 'ModuleRegistry')
    for code, name, description, sort in MODULES:
        ModuleRegistry.objects.update_or_create(
            code=code,
            defaults={
                'name': name,
                'description': description,
                'sort': sort,
                'is_default_enabled': True,
            },
        )


def unseed_modules(apps, schema_editor):
    ModuleRegistry = apps.get_model('tenants', 'ModuleRegistry')
    ModuleRegistry.objects.filter(code__in=[m[0] for m in MODULES]).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('tenants', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(seed_modules, unseed_modules),
    ]
