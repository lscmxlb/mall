"""补「采购价差」科目与默认映射（M3-3 三单匹配价差过账）。"""
from django.conf import settings
from django.db import migrations


def seed(apps, schema_editor):
    if schema_editor.connection.alias == settings.CONTROL_DB_ALIAS:
        return
    Account = apps.get_model('accounting', 'Account')
    AcctSchema = apps.get_model('accounting', 'AcctSchema')
    SchemaDefaultAccount = apps.get_model('accounting', 'SchemaDefaultAccount')

    account, _ = Account.objects.update_or_create(
        code='1404',
        defaults={
            'name': '材料成本差异',
            'account_type': 'asset',
            'direction': 'debit',
            'parent': None,
            'is_summary': False,
            'is_active': True,
        },
    )
    for schema in AcctSchema.objects.all():
        SchemaDefaultAccount.objects.get_or_create(
            schema=schema, key='price_variance', defaults={'account': account},
        )


def unseed(apps, schema_editor):
    if schema_editor.connection.alias == settings.CONTROL_DB_ALIAS:
        return
    SchemaDefaultAccount = apps.get_model('accounting', 'SchemaDefaultAccount')
    SchemaDefaultAccount.objects.filter(key='price_variance').delete()


class Migration(migrations.Migration):

    dependencies = [
        ('accounting', '0009_invoice_is_return_invoice_partner_ref_and_more'),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]
