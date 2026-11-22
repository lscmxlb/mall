"""M6-1 大宗交易编号规则：合同编号。"""
from django.db import migrations

NUMBER_RULES = [
    # biz_type, name, prefix, date_pattern, seq_length
    ('trade_contract', '大宗合同编号', 'TC', '%Y%m%d', 4),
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
        ('core', '0028_seed_request_number_rules'),
    ]

    operations = [
        migrations.RunPython(seed_number_rules, unseed_number_rules),
    ]