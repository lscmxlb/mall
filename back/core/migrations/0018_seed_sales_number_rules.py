"""M3-4 报价单/销售订单号规则。"""
from django.db import migrations

NUMBER_RULES = [
    # biz_type, name, prefix, date_pattern, seq_length
    ('quotation', '报价单号', 'QT', '%Y%m%d', 4),
    ('sales_order', '销售订单号', 'SO', '%Y%m%d', 4),
]


def seed_number_rules(apps, schema_editor):
    NumberRule = apps.get_model('core', 'NumberRule')
    for biz_type, name, prefix, date_pattern, seq_length in NUMBER_RULES:
        NumberRule.objects.update_or_create(
            biz_type=biz_type,
            defaults={
                'name': name, 'prefix': prefix, 'date_pattern': date_pattern,
                'seq_length': seq_length, 'is_active': True,
            },
        )


def unseed_number_rules(apps, schema_editor):
    NumberRule = apps.get_model('core', 'NumberRule')
    NumberRule.objects.filter(biz_type__in=[row[0] for row in NUMBER_RULES]).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0017_seed_invoice_batch_number_rule'),
    ]

    operations = [
        migrations.RunPython(seed_number_rules, unseed_number_rules),
    ]
