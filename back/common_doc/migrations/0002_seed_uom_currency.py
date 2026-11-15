"""预置计量单位/换算与币种/汇率（spec §4.5/§4.6）。

数量类基准单位「件」、重量类基准单位「千克」；本位币 CNY。
"""
import datetime

from django.conf import settings
from django.db import migrations

UOMS = [
    # (name, symbol, precision, is_base)
    ('件', 'pcs', 0, True),
    ('箱', 'box', 0, False),
    ('千克', 'kg', 3, True),
    ('克', 'g', 0, False),
]

UOM_CONVERSIONS = [
    # (from_symbol, to_symbol, multiply, divide)
    ('box', 'pcs', 12, 1),
    ('kg', 'g', 1000, 1),
]

CURRENCIES = [
    # (code, name, symbol, precision, is_base)
    ('CNY', '人民币', '¥', 2, True),
    ('USD', '美元', '$', 2, False),
    ('EUR', '欧元', '€', 2, False),
]

RATES = [
    # (from_code, to_code, rate_date, multiply, divide, rate_type)
    ('USD', 'CNY', (2026, 1, 1), 7.1, 1, 'spot'),
    ('EUR', 'CNY', (2026, 1, 1), 7.8, 1, 'spot'),
]


def seed(apps, schema_editor):
    if schema_editor.connection.alias == settings.CONTROL_DB_ALIAS:
        return
    UOM = apps.get_model('common_doc', 'UOM')
    UOMConversion = apps.get_model('common_doc', 'UOMConversion')
    Currency = apps.get_model('common_doc', 'Currency')
    ConversionRate = apps.get_model('common_doc', 'ConversionRate')

    uoms = {}
    for name, symbol, precision, is_base in UOMS:
        uom, _ = UOM.objects.update_or_create(
            symbol=symbol,
            defaults={'name': name, 'precision': precision, 'is_base': is_base, 'is_active': True},
        )
        uoms[symbol] = uom

    for from_symbol, to_symbol, multiply, divide in UOM_CONVERSIONS:
        UOMConversion.objects.update_or_create(
            from_uom=uoms[from_symbol], to_uom=uoms[to_symbol],
            defaults={'multiply': multiply, 'divide': divide},
        )

    currencies = {}
    for code, name, symbol, precision, is_base in CURRENCIES:
        currency, _ = Currency.objects.update_or_create(
            code=code,
            defaults={'name': name, 'symbol': symbol, 'precision': precision,
                      'is_base': is_base, 'is_active': True},
        )
        currencies[code] = currency

    for from_code, to_code, rate_date, multiply, divide, rate_type in RATES:
        ConversionRate.objects.update_or_create(
            from_currency=currencies[from_code], to_currency=currencies[to_code],
            rate_date=datetime.date(*rate_date), rate_type=rate_type,
            defaults={'multiply': multiply, 'divide': divide},
        )


def unseed(apps, schema_editor):
    if schema_editor.connection.alias == settings.CONTROL_DB_ALIAS:
        return
    UOM = apps.get_model('common_doc', 'UOM')
    Currency = apps.get_model('common_doc', 'Currency')
    UOM.objects.filter(symbol__in=[u[1] for u in UOMS]).delete()
    Currency.objects.filter(code__in=[c[0] for c in CURRENCIES]).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('common_doc', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]
