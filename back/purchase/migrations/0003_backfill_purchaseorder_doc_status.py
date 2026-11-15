from django.db import migrations

# 冻结映射快照（与 purchase.models.PurchaseOrder.DOC_STATUS_MAP 一致）
DOC_STATUS_MAP = {
    'draft': 'DR',
    'confirmed': 'IP',
    'partial_received': 'IP',
    'received': 'CO',
    'cancelled': 'VO',
}


def backfill(apps, schema_editor):
    PurchaseOrder = apps.get_model('purchase', 'PurchaseOrder')
    for status, doc_status in DOC_STATUS_MAP.items():
        PurchaseOrder.objects.filter(status=status).update(doc_status=doc_status)


def noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('purchase', '0002_purchaseorder_doc_status_purchaseorder_posted_and_more'),
    ]

    operations = [
        migrations.RunPython(backfill, noop),
    ]
