"""催收级别默认种子（D1-D4，M1-6 spec §5.11）。"""
from django.db import migrations

LEVELS = [
    # code, name, level, days_from, days_to, fee_percent, interest_percent
    ('D1', '到期提醒', 1, 1, 30, '0.00', '0.00'),
    ('D2', '逾期催告', 2, 31, 60, '0.00', '0.00'),
    ('D3', '正式催收', 3, 61, 90, '0.50', '0.05'),
    ('D4', '法务催收', 4, 91, None, '1.00', '0.10'),
]


def seed_levels(apps, schema_editor):
    Dunning = apps.get_model('finance', 'Dunning')
    for code, name, level, days_from, days_to, fee_percent, interest_percent in LEVELS:
        Dunning.objects.update_or_create(
            code=code,
            defaults={
                'name': name,
                'level': level,
                'days_from': days_from,
                'days_to': days_to,
                'fee_percent': fee_percent,
                'interest_percent': interest_percent,
                'is_active': True,
            },
        )


def unseed_levels(apps, schema_editor):
    Dunning = apps.get_model('finance', 'Dunning')
    Dunning.objects.filter(code__in=[row[0] for row in LEVELS]).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('finance', '0013_dunning_receivable_dunning_level_and_more'),
    ]

    operations = [
        migrations.RunPython(seed_levels, unseed_levels),
    ]
