"""M4-1 生产计划编号规则：独立需求/预测/资源。"""
from django.db import migrations

NUMBER_RULES = [
    # biz_type, name, prefix, date_pattern, seq_length
    ('demand', '独立需求单号', 'DM', '%Y%m%d', 4),
    ('forecast', '销售预测单号', 'FC', '%Y%m', 4),
    ('resource', '产能资源编码', 'RS', '', 4),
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
        ('core', '0022_seed_marketing_number_rules'),
    ]

    operations = [
        migrations.RunPython(seed_number_rules, unseed_number_rules),
    ]
