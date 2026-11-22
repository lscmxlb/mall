"""M6-7 大宗运费：freight_expense → 6403 销售费用。"""
from django.conf import settings
from django.db import migrations, models


def seed(apps, schema_editor):
    if schema_editor.connection.alias == settings.CONTROL_DB_ALIAS:
        return
    Account = apps.get_model('accounting', 'Account')
    AcctSchema = apps.get_model('accounting', 'AcctSchema')
    SchemaDefaultAccount = apps.get_model('accounting', 'SchemaDefaultAccount')

    account = Account.objects.filter(code='6403').first()
    if account is None:
        account = Account.objects.create(
            code='6403', name='销售费用', account_type='expense',
            direction='debit', parent=None, is_summary=False, is_active=True,
        )
    for schema in AcctSchema.objects.all():
        SchemaDefaultAccount.objects.get_or_create(
            schema=schema, key='freight_expense', defaults={'account': account},
        )


def unseed(apps, schema_editor):
    if schema_editor.connection.alias == settings.CONTROL_DB_ALIAS:
        return
    SchemaDefaultAccount = apps.get_model('accounting', 'SchemaDefaultAccount')
    SchemaDefaultAccount.objects.filter(key='freight_expense').delete()


class Migration(migrations.Migration):

    dependencies = [
        ('accounting', '0019_salary_expense_account'),
    ]

    operations = [
        migrations.AlterField(
            model_name='schemadefaultaccount',
            name='key',
            field=models.CharField(
                choices=[
                    ('inventory', '库存商品'),
                    ('grir', '应付暂估（GRIR）'),
                    ('payable', '应付账款'),
                    ('prepaid', '预付账款'),
                    ('advance_received', '预收款项（合同负债）'),
                    ('receivable', '应收账款'),
                    ('revenue', '主营业务收入'),
                    ('cogs', '主营业务成本'),
                    ('tax_input', '应交税费—进项税额'),
                    ('tax_output', '应交税费—销项税额'),
                    ('tax_payable', '应交税费—未交增值税'),
                    ('cash', '库存现金'),
                    ('bank', '银行存款'),
                    ('suspense', '暂记科目'),
                    ('fx_gain_loss', '汇兑损益'),
                    ('retained_earnings', '利润分配—未分配利润'),
                    ('current_year_profit', '本年利润'),
                    ('production_wip', '生产成本—基本生产成本'),
                    ('labor_cost', '应付职工薪酬（生产工费贷方）'),
                    ('inventory_adjustment', '待处理财产损溢'),
                    ('rounding', '尾差调整'),
                    ('discount', '现金折扣'),
                    ('price_variance', '采购价差'),
                    ('project_cost', '合同履约成本（项目成本）'),
                    ('fixed_asset', '固定资产原值'),
                    ('accumulated_depreciation', '累计折旧'),
                    ('depreciation_expense', '折旧费用'),
                    ('disposal_gain_loss', '资产处置损益（6115）'),
                    ('salary_expense', '工资费用（管理费用）'),
                    ('freight_expense', '销售费用—运输费（6403）'),
                ],
                max_length=32,
                verbose_name='科目用途',
            ),
        ),
        migrations.RunPython(seed, unseed),
    ]