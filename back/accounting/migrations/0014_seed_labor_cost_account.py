"""生产工费贷方科目映射（M4-1 DocProduction）：labor_cost → 2211 应付职工薪酬。"""
from django.conf import settings
from django.db import migrations


def seed(apps, schema_editor):
    if schema_editor.connection.alias == settings.CONTROL_DB_ALIAS:
        return
    Account = apps.get_model('accounting', 'Account')
    AcctSchema = apps.get_model('accounting', 'AcctSchema')
    SchemaDefaultAccount = apps.get_model('accounting', 'SchemaDefaultAccount')

    account = Account.objects.filter(code='2211').first()
    if account is None:
        account = Account.objects.create(
            code='2211', name='应付职工薪酬', account_type='liability',
            direction='credit', parent=None, is_summary=False, is_active=True,
        )
    for schema in AcctSchema.objects.all():
        SchemaDefaultAccount.objects.get_or_create(
            schema=schema, key='labor_cost', defaults={'account': account},
        )


def unseed(apps, schema_editor):
    if schema_editor.connection.alias == settings.CONTROL_DB_ALIAS:
        return
    SchemaDefaultAccount = apps.get_model('accounting', 'SchemaDefaultAccount')
    SchemaDefaultAccount.objects.filter(key='labor_cost').delete()


class Migration(migrations.Migration):

    dependencies = [
        ('accounting', '0013_alter_schemadefaultaccount_key'),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]
