"""M4-2 项目成本科目映射：project_cost → 1472 合同履约成本。"""
from django.conf import settings
from django.db import migrations


def seed(apps, schema_editor):
    if schema_editor.connection.alias == settings.CONTROL_DB_ALIAS:
        return
    Account = apps.get_model('accounting', 'Account')
    AcctSchema = apps.get_model('accounting', 'AcctSchema')
    SchemaDefaultAccount = apps.get_model('accounting', 'SchemaDefaultAccount')

    account = Account.objects.filter(code='1472').first()
    if account is None:
        account = Account.objects.create(
            code='1472', name='合同履约成本', account_type='asset',
            direction='debit', parent=None, is_summary=False, is_active=True,
        )
    for schema in AcctSchema.objects.all():
        SchemaDefaultAccount.objects.get_or_create(
            schema=schema, key='project_cost', defaults={'account': account},
        )


def unseed(apps, schema_editor):
    if schema_editor.connection.alias == settings.CONTROL_DB_ALIAS:
        return
    SchemaDefaultAccount = apps.get_model('accounting', 'SchemaDefaultAccount')
    SchemaDefaultAccount.objects.filter(key='project_cost').delete()


class Migration(migrations.Migration):

    dependencies = [
        ('accounting', '0015_alter_schemadefaultaccount_key'),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]
