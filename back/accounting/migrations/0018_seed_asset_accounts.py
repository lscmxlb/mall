"""M4-3 资产科目映射：固定资产/累计折旧/折旧费用/资产处置损益。"""
from django.conf import settings
from django.db import migrations

# key, code, name, account_type, direction
ACCOUNTS = [
    ('fixed_asset', '1601', '固定资产', 'asset', 'debit'),
    ('accumulated_depreciation', '1602', '累计折旧', 'asset', 'credit'),
    ('depreciation_expense', '6601', '管理费用', 'expense', 'debit'),
    ('disposal_gain_loss', '6115', '资产处置损益', 'revenue', 'credit'),
]


def seed(apps, schema_editor):
    if schema_editor.connection.alias == settings.CONTROL_DB_ALIAS:
        return
    Account = apps.get_model('accounting', 'Account')
    AcctSchema = apps.get_model('accounting', 'AcctSchema')
    SchemaDefaultAccount = apps.get_model('accounting', 'SchemaDefaultAccount')

    mapping = {}
    for key, code, name, account_type, direction in ACCOUNTS:
        account = Account.objects.filter(code=code).first()
        if account is None:
            account = Account.objects.create(
                code=code, name=name, account_type=account_type,
                direction=direction, parent=None, is_summary=False, is_active=True,
            )
        mapping[key] = account

    for schema in AcctSchema.objects.all():
        for key, account in mapping.items():
            SchemaDefaultAccount.objects.get_or_create(
                schema=schema, key=key, defaults={'account': account},
            )


def unseed(apps, schema_editor):
    if schema_editor.connection.alias == settings.CONTROL_DB_ALIAS:
        return
    SchemaDefaultAccount = apps.get_model('accounting', 'SchemaDefaultAccount')
    SchemaDefaultAccount.objects.filter(
        key__in=[row[0] for row in ACCOUNTS]).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('accounting', '0017_alter_schemadefaultaccount_key'),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]
