from django.db import migrations

# 冻结映射快照（与 orders.models.Order.DOC_STATUS_MAP 一致），历史行按旧 status 回填影子字段
DOC_STATUS_MAP = {
    'pending': 'DR',
    'confirmed': 'IP',
    'shipped': 'CO',
    'delivered': 'CO',
    'cancelled': 'VO',
    'refunded': 'RE',
}


def backfill(apps, schema_editor):
    Order = apps.get_model('orders', 'Order')
    for status, doc_status in DOC_STATUS_MAP.items():
        Order.objects.filter(status=status).update(doc_status=doc_status)


def noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('orders', '0016_order_doc_status_order_posted_order_posting_note'),
    ]

    operations = [
        migrations.RunPython(backfill, noop),
    ]
