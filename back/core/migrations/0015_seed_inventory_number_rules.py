"""M2 库存单据单号规则（出入库/盘点/调拨/确认）。"""
from django.db import migrations

NUMBER_RULES = [
    # biz_type, name, prefix, date_pattern, seq_length
    ('inout', '出入库单号', 'IO', '%Y%m%d', 4),
    ('inventory', '盘点单号', 'IV', '%Y%m%d', 4),
    ('movement', '调拨单号', 'TR', '%Y%m%d', 4),
    ('inout_confirm', '出入库确认单号', 'IC', '%Y%m%d', 4),
    ('movement_confirm', '调拨确认单号', 'MC', '%Y%m%d', 4),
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
        ('core', '0014_seed_dunning_number_rule'),
    ]

    operations = [
        migrations.RunPython(seed_number_rules, unseed_number_rules),
    ]
