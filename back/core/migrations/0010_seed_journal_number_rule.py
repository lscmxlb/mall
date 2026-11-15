from django.db import migrations

NUMBER_RULES = [
    # biz_type, name, prefix, date_pattern, seq_length
    ('journal', '手工凭证号', 'GL', '%Y%m%d', 4),
    ('journal_batch', '凭证批号', 'JB', '%Y%m%d', 4),
]


def seed_number_rules(apps, schema_editor):
    NumberRule = apps.get_model('core', 'NumberRule')
    for biz_type, name, prefix, date_pattern, seq_length in NUMBER_RULES:
        NumberRule.objects.update_or_create(
            biz_type=biz_type,
            defaults={
                'name': name,
                'prefix': prefix,
                'date_pattern': date_pattern,
                'seq_length': seq_length,
                'is_active': True,
            },
        )


def unseed_number_rules(apps, schema_editor):
    NumberRule = apps.get_model('core', 'NumberRule')
    NumberRule.objects.filter(biz_type__in=[r[0] for r in NUMBER_RULES]).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0009_seed_settlement_number_rule'),
    ]

    operations = [
        migrations.RunPython(seed_number_rules, unseed_number_rules),
    ]
