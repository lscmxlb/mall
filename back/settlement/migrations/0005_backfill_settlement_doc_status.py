from django.db import migrations

# 冻结映射快照（与 settlement.models.Settlement.DOC_STATUS_MAP 一致）
DOC_STATUS_MAP = {
    'pending': 'DR',
    'confirmed': 'IP',
    'paid': 'CO',
}


def backfill(apps, schema_editor):
    Settlement = apps.get_model('settlement', 'Settlement')
    for status, doc_status in DOC_STATUS_MAP.items():
        Settlement.objects.filter(status=status).update(doc_status=doc_status)


def noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('settlement', '0004_settlement_doc_status_settlement_posted_and_more'),
    ]

    operations = [
        migrations.RunPython(backfill, noop),
    ]
