"""M6-2 大宗交易 T2 编号规则：提货单/派车单/磅单。"""
from django.db import migrations

NUMBER_RULES = [
    # biz_type, name, prefix, date_pattern, seq_length
    ('trade_delivery', '大宗提货单编号', 'TD', '%Y%m%d', 4),
    ('trade_transport', '派车单编号', 'TO', '%Y%m%d', 4),
    ('weigh_ticket', '过磅单编号', 'WT', '%Y%m%d', 4),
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
        ('core', '0029_seed_trade_number_rules'),
    ]

    operations = [
        migrations.RunPython(seed_number_rules, unseed_number_rules),
    ]