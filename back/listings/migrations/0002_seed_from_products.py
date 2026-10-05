"""存量商品回填商城 listing：is_featured 迁移至 listing，status 按 published 派生。"""
from django.db import migrations
from django.utils import timezone


def seed_listings(apps, schema_editor):
    Product = apps.get_model('products', 'Product')
    MallListing = apps.get_model('listings', 'MallListing')
    rows = []
    for product in Product.objects.all().iterator():
        published = product.status == 'published'
        rows.append(MallListing(
            product_id=product.id,
            status='on_sale' if published else 'off_sale',
            is_featured=product.is_featured,
            on_sale_at=(product.published_at or timezone.now()) if published else None,
        ))
    MallListing.objects.bulk_create(rows, ignore_conflicts=True)


def unseed_listings(apps, schema_editor):
    MallListing = apps.get_model('listings', 'MallListing')
    MallListing.objects.all().delete()


class Migration(migrations.Migration):

    dependencies = [
        ('listings', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(seed_listings, unseed_listings),
    ]
