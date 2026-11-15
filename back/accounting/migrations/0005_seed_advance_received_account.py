"""补「预收款项（合同负债）」默认科目映射（M1-4 收付款/核销）。"""
from django.conf import settings
from django.db import migrations


def seed(apps, schema_editor):
    if schema_editor.connection.alias == settings.CONTROL_DB_ALIAS:
        return
    Account = apps.get_model('accounting', 'Account')
    AcctSchema = apps.get_model('accounting', 'AcctSchema')
    SchemaDefaultAccount = apps.get_model('accounting', 'SchemaDefaultAccount')

    account = Account.objects.filter(code='2203').first()
    if account is None:
        return
    for schema in AcctSchema.objects.all():
        SchemaDefaultAccount.objects.get_or_create(
            schema=schema, key='advance_received', defaults={'account': account},
        )


def unseed(apps, schema_editor):
    if schema_editor.connection.alias == settings.CONTROL_DB_ALIAS:
        return
    SchemaDefaultAccount = apps.get_model('accounting', 'SchemaDefaultAccount')
    SchemaDefaultAccount.objects.filter(key='advance_received').delete()


class Migration(migrations.Migration):

    dependencies = [
        ('accounting', '0004_invoice_invoiceline_invoice_idx_invoice_direction'),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]
