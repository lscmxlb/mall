"""M0 数据权限接线：商城订单存量回填组织（默认组织）。"""
from django.db import migrations


def backfill(apps, schema_editor):
    Org = apps.get_model('roles', 'Org')
    Order = apps.get_model('orders', 'Order')

    org = Org.objects.filter(is_default=True).first() or Org.objects.order_by('sort_order', 'id').first()
    if org is not None:
        Order.objects.filter(org__isnull=True).update(org=org)


def noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('orders', '0018_order_org'),
        ('roles', '0017_seed_default_org'),
    ]

    operations = [
        migrations.RunPython(backfill, noop),
    ]
