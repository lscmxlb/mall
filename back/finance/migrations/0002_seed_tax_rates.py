from django.db import migrations

TAX_RATES = [
    ('vat_1', '增值税 1%', '0.01', 'small_scale', 10),
    ('vat_3', '增值税 3%', '0.03', 'small_scale', 20),
    ('vat_13', '增值税 13%', '0.13', 'general', 10),
    ('vat_9', '增值税 9%（交通运输/不动产等）', '0.09', 'general', 20),
    ('vat_6', '增值税 6%（现代服务）', '0.06', 'general', 30),
    ('vat_0', '免税 / 零税率', '0.0000', 'general', 40),
]


def seed_tax_rates(apps, schema_editor):
    TaxRate = apps.get_model('finance', 'TaxRate')
    for code, name, rate, taxpayer_type, sort in TAX_RATES:
        TaxRate.objects.update_or_create(
            code=code,
            defaults={
                'name': name,
                'rate': rate,
                'taxpayer_type': taxpayer_type,
                'sort': sort,
                'is_active': True,
            },
        )


def unseed_tax_rates(apps, schema_editor):
    TaxRate = apps.get_model('finance', 'TaxRate')
    TaxRate.objects.filter(code__in=[r[0] for r in TAX_RATES]).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('finance', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(seed_tax_rates, unseed_tax_rates),
    ]
