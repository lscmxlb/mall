# Generated for PRODUCT_DETAIL_SPEC v1.0

from django.db import migrations, models


DEFAULT_SERVICE_TAGS = ['正品保证', '快速配送', '售后无忧']


def backfill_service_tags(apps, schema_editor):
    Product = apps.get_model('products', 'Product')
    Product.objects.filter(service_tags=[]).update(service_tags=DEFAULT_SERVICE_TAGS)


def clear_default_service_tags(apps, schema_editor):
    Product = apps.get_model('products', 'Product')
    Product.objects.filter(service_tags=DEFAULT_SERVICE_TAGS).update(service_tags=[])


class Migration(migrations.Migration):

    dependencies = [
        ('products', '0013_m2_inventory_flags'),
    ]

    operations = [
        migrations.AddField(
            model_name='product',
            name='params',
            field=models.JSONField(blank=True, default=list, help_text='[{name, value}]，最多 30 条', verbose_name='商品参数'),
        ),
        migrations.AddField(
            model_name='product',
            name='service_tags',
            field=models.JSONField(blank=True, default=list, help_text='标签文本列表，最多 8 个', verbose_name='服务保障'),
        ),
        migrations.RunPython(backfill_service_tags, clear_default_service_tags),
    ]