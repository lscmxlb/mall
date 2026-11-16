"""M4-6 CRM 编号规则：线索/商机/合同。"""
from django.db import migrations

NUMBER_RULES = [
    ('lead', '线索编号', 'LEAD', '%Y%m', 4),
    ('opportunity', '商机编号', 'OPP', '%Y%m', 4),
    ('crm_contract', 'CRM 合同编号', 'CTR', '%Y%m', 4),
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
        ('core', '0025_seed_asset_number_rules'),
    ]

    operations = [
        migrations.RunPython(seed_number_rules, unseed_number_rules),
    ]
