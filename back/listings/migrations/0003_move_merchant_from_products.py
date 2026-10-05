"""P4-2 商品归属搬运（D8）：Product.merchant → MallListing.merchant 后删旧字段。

在 products 删字段迁移之前执行；自营（merchant 空）商品保持 listing.merchant 为空。
"""
from django.db import migrations


def move_merchant_to_listing(apps, schema_editor):
    Product = apps.get_model('products', 'Product')
    MallListing = apps.get_model('listings', 'MallListing')
    rows = Product.objects.filter(merchant__isnull=False).values_list('id', 'merchant_id')
    for product_id, merchant_id in rows:
        MallListing.objects.filter(product_id=product_id).update(merchant_id=merchant_id)


class Migration(migrations.Migration):

    dependencies = [
        ('listings', '0002_seed_from_products'),
        ('merchants', '0002_merchant_rebuild'),
    ]

    operations = [
        migrations.RunPython(move_merchant_to_listing, migrations.RunPython.noop),
    ]
