from django.db import migrations

# 冻结映射快照（与 production.models.ProductionOrder.DOC_STATUS_MAP 一致）
DOC_STATUS_MAP = {
    'draft': 'DR',
    'confirmed': 'IP',
    'in_progress': 'IP',
    'completed': 'CO',
    'cancelled': 'VO',
}


def backfill(apps, schema_editor):
    ProductionOrder = apps.get_model('production', 'ProductionOrder')
    for status, doc_status in DOC_STATUS_MAP.items():
        ProductionOrder.objects.filter(status=status).update(doc_status=doc_status)


def noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('production', '0004_productionorder_doc_status_productionorder_posted_and_more'),
    ]

    operations = [
        migrations.RunPython(backfill, noop),
    ]
