"""税组种子：升级 TaxRate → Tax 后归类到增值税组（spec §5.7）。"""
from django.conf import settings
from django.db import migrations

CATEGORIES = [
    ('vat', '增值税', '增值税销项/进项统一税组'),
    ('other', '其他税费', '非增值税税种'),
]


def seed_categories(apps, schema_editor):
    if schema_editor.connection.alias == settings.CONTROL_DB_ALIAS:
        return
    TaxCategory = apps.get_model('finance', 'TaxCategory')
    Tax = apps.get_model('finance', 'Tax')
    for code, name, description in CATEGORIES:
        TaxCategory.objects.update_or_create(
            code=code, defaults={'name': name, 'description': description, 'is_active': True},
        )
    vat = TaxCategory.objects.filter(code='vat').first()
    other = TaxCategory.objects.filter(code='other').first()
    if vat is not None:
        Tax.objects.filter(code__startswith='vat_').update(category=vat, tax_type='both')
    if other is not None:
        Tax.objects.exclude(code__startswith='vat_').update(category=other)


def unseed_categories(apps, schema_editor):
    if schema_editor.connection.alias == settings.CONTROL_DB_ALIAS:
        return
    TaxCategory = apps.get_model('finance', 'TaxCategory')
    Tax = apps.get_model('finance', 'Tax')
    Tax.objects.filter(category__code__in=[row[0] for row in CATEGORIES]).update(category=None)
    TaxCategory.objects.filter(code__in=[row[0] for row in CATEGORIES]).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('finance', '0009_bank_taxcategory_alter_tax_options_tax_tax_type_and_more'),
    ]

    operations = [
        migrations.RunPython(seed_categories, unseed_categories),
    ]
