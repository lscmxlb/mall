"""中国会计准则科目表种子（《企业会计准则应用指南汇编 2024》口径，D31）。

含新收入（合同资产/合同负债/合同履约成本/合同取得成本/应收退货成本）、
新租赁（使用权资产/租赁负债）、新金融工具（债权投资/其他债权投资/其他权益工具投资）
相关科目；科目编号为一级 4 位 + 明细 2 位递增的企业自定义方案。
"""
import calendar
from datetime import date

from django.conf import settings
from django.db import migrations
from django.utils import timezone

# (code, name, type, direction, parent_code, is_summary)
ACCOUNTS = [
    # 资产类
    ('1001', '库存现金', 'asset', 'debit', None, False),
    ('1002', '银行存款', 'asset', 'debit', None, False),
    ('1012', '其他货币资金', 'asset', 'debit', None, False),
    ('1101', '交易性金融资产', 'asset', 'debit', None, False),
    ('1121', '应收票据', 'asset', 'debit', None, False),
    ('1122', '应收账款', 'asset', 'debit', None, False),
    ('1123', '预付账款', 'asset', 'debit', None, False),
    ('1124', '合同资产', 'asset', 'debit', None, False),
    ('1125', '合同资产减值准备', 'asset', 'credit', None, False),
    ('1131', '应收股利', 'asset', 'debit', None, False),
    ('1132', '应收利息', 'asset', 'debit', None, False),
    ('1221', '其他应收款', 'asset', 'debit', None, False),
    ('1231', '坏账准备', 'asset', 'credit', None, False),
    ('1401', '材料采购', 'asset', 'debit', None, False),
    ('1402', '在途物资', 'asset', 'debit', None, False),
    ('1403', '原材料', 'asset', 'debit', None, False),
    ('1404', '材料成本差异', 'asset', 'debit', None, False),
    ('1405', '库存商品', 'asset', 'debit', None, False),
    ('1406', '发出商品', 'asset', 'debit', None, False),
    ('1407', '商品进销差价', 'asset', 'credit', None, False),
    ('1408', '委托加工物资', 'asset', 'debit', None, False),
    ('1409', '合同履约成本', 'asset', 'debit', None, False),
    ('1410', '合同履约成本减值准备', 'asset', 'credit', None, False),
    ('1411', '周转材料', 'asset', 'debit', None, False),
    ('1412', '合同取得成本', 'asset', 'debit', None, False),
    ('1413', '合同取得成本减值准备', 'asset', 'credit', None, False),
    ('1414', '应收退货成本', 'asset', 'debit', None, False),
    ('1471', '存货跌价准备', 'asset', 'credit', None, False),
    ('1501', '债权投资', 'asset', 'debit', None, False),
    ('1502', '债权投资减值准备', 'asset', 'credit', None, False),
    ('1503', '其他债权投资', 'asset', 'debit', None, False),
    ('1504', '其他权益工具投资', 'asset', 'debit', None, False),
    ('1511', '长期股权投资', 'asset', 'debit', None, False),
    ('1512', '长期股权投资减值准备', 'asset', 'credit', None, False),
    ('1518', '继续涉入资产', 'asset', 'debit', None, False),
    ('1521', '投资性房地产', 'asset', 'debit', None, False),
    ('1522', '投资性房地产累计折旧', 'asset', 'credit', None, False),
    ('1523', '投资性房地产减值准备', 'asset', 'credit', None, False),
    ('1531', '长期应收款', 'asset', 'debit', None, False),
    ('1532', '未实现融资收益', 'asset', 'credit', None, False),
    ('1601', '固定资产', 'asset', 'debit', None, False),
    ('1602', '累计折旧', 'asset', 'credit', None, False),
    ('1603', '固定资产减值准备', 'asset', 'credit', None, False),
    ('1604', '在建工程', 'asset', 'debit', None, False),
    ('1605', '工程物资', 'asset', 'debit', None, False),
    ('1606', '使用权资产', 'asset', 'debit', None, False),
    ('1607', '使用权资产累计折旧', 'asset', 'credit', None, False),
    ('1608', '使用权资产减值准备', 'asset', 'credit', None, False),
    ('1609', '固定资产清理', 'asset', 'debit', None, False),
    ('1701', '无形资产', 'asset', 'debit', None, False),
    ('1702', '累计摊销', 'asset', 'credit', None, False),
    ('1703', '无形资产减值准备', 'asset', 'credit', None, False),
    ('1711', '商誉', 'asset', 'debit', None, False),
    ('1712', '商誉减值准备', 'asset', 'credit', None, False),
    ('1801', '长期待摊费用', 'asset', 'debit', None, False),
    ('1811', '递延所得税资产', 'asset', 'debit', None, False),
    ('1901', '待处理财产损溢', 'asset', 'debit', None, False),
    ('1902', '待处理账务', 'asset', 'debit', None, False),
    # 负债类
    ('2001', '短期借款', 'liability', 'credit', None, False),
    ('2101', '交易性金融负债', 'liability', 'credit', None, False),
    ('2201', '应付票据', 'liability', 'credit', None, False),
    ('2202', '应付账款', 'liability', 'credit', None, True),
    ('220201', '应付账款—货款', 'liability', 'credit', '2202', False),
    ('220202', '应付账款—暂估', 'liability', 'credit', '2202', False),
    ('2203', '合同负债', 'liability', 'credit', None, False),
    ('2204', '预收账款', 'liability', 'credit', None, False),
    ('2211', '应付职工薪酬', 'liability', 'credit', None, False),
    ('2221', '应交税费', 'liability', 'credit', None, True),
    ('222101', '应交增值税', 'liability', 'credit', '2221', True),
    ('22210101', '进项税额', 'liability', 'debit', '222101', False),
    ('22210102', '销项税额', 'liability', 'credit', '222101', False),
    ('22210103', '已交税金', 'liability', 'debit', '222101', False),
    ('22210104', '转出未交增值税', 'liability', 'debit', '222101', False),
    ('22210105', '进项税额转出', 'liability', 'credit', '222101', False),
    ('222102', '未交增值税', 'liability', 'credit', '2221', False),
    ('222103', '应交所得税', 'liability', 'credit', '2221', False),
    ('222104', '应交个人所得税', 'liability', 'credit', '2221', False),
    ('222105', '应交城市维护建设税', 'liability', 'credit', '2221', False),
    ('222106', '应交教育费附加', 'liability', 'credit', '2221', False),
    ('222107', '应交地方教育附加', 'liability', 'credit', '2221', False),
    ('222108', '应交印花税', 'liability', 'credit', '2221', False),
    ('222109', '应交房产税', 'liability', 'credit', '2221', False),
    ('222110', '应交土地使用税', 'liability', 'credit', '2221', False),
    ('2231', '应付利息', 'liability', 'credit', None, False),
    ('2232', '应付股利', 'liability', 'credit', None, False),
    ('2241', '其他应付款', 'liability', 'credit', None, False),
    ('2401', '递延收益', 'liability', 'credit', None, False),
    ('2501', '长期借款', 'liability', 'credit', None, False),
    ('2502', '应付债券', 'liability', 'credit', None, False),
    ('2503', '继续涉入负债', 'liability', 'credit', None, False),
    ('2701', '长期应付款', 'liability', 'credit', None, False),
    ('2702', '租赁负债', 'liability', 'credit', None, False),
    ('2711', '专项应付款', 'liability', 'credit', None, False),
    ('2801', '预计负债', 'liability', 'credit', None, False),
    ('2901', '递延所得税负债', 'liability', 'credit', None, False),
    # 共同类
    ('3001', '清算资金往来', 'common', 'debit', None, False),
    ('3002', '货币兑换', 'common', 'debit', None, False),
    ('3101', '衍生工具', 'common', 'debit', None, False),
    ('3201', '套期工具', 'common', 'debit', None, False),
    ('3202', '被套期项目', 'common', 'debit', None, False),
    # 所有者权益类
    ('4001', '实收资本', 'equity', 'credit', None, False),
    ('4002', '资本公积', 'equity', 'credit', None, False),
    ('4003', '其他权益工具', 'equity', 'credit', None, False),
    ('4101', '盈余公积', 'equity', 'credit', None, False),
    ('4103', '本年利润', 'equity', 'credit', None, False),
    ('4104', '利润分配', 'equity', 'credit', None, True),
    ('410401', '未分配利润', 'equity', 'credit', '4104', False),
    ('410402', '提取盈余公积', 'equity', 'credit', '4104', False),
    ('4201', '库存股', 'equity', 'debit', None, False),
    ('4301', '其他综合收益', 'equity', 'credit', None, False),
    # 成本类
    ('5001', '生产成本', 'cost', 'debit', None, True),
    ('500101', '基本生产成本', 'cost', 'debit', '5001', False),
    ('500102', '辅助生产成本', 'cost', 'debit', '5001', False),
    ('5101', '制造费用', 'cost', 'debit', None, False),
    ('5201', '劳务成本', 'cost', 'debit', None, False),
    ('5301', '研发支出', 'cost', 'debit', None, True),
    ('530101', '费用化支出', 'cost', 'debit', '5301', False),
    ('530102', '资本化支出', 'cost', 'debit', '5301', False),
    # 损益类
    ('6001', '主营业务收入', 'revenue', 'credit', None, False),
    ('6051', '其他业务收入', 'revenue', 'credit', None, False),
    ('6101', '公允价值变动损益', 'revenue', 'credit', None, False),
    ('6111', '投资收益', 'revenue', 'credit', None, False),
    ('6112', '净敞口套期损益', 'revenue', 'credit', None, False),
    ('6115', '资产处置损益', 'revenue', 'credit', None, False),
    ('6117', '其他收益', 'revenue', 'credit', None, False),
    ('6201', '营业外收入', 'revenue', 'credit', None, False),
    ('6301', '主营业务成本', 'expense', 'debit', None, False),
    ('6401', '其他业务成本', 'expense', 'debit', None, False),
    ('6402', '税金及附加', 'expense', 'debit', None, False),
    ('6403', '销售费用', 'expense', 'debit', None, False),
    ('6601', '管理费用', 'expense', 'debit', None, False),
    ('6602', '财务费用', 'expense', 'debit', None, False),
    ('6603', '研发费用', 'expense', 'debit', None, False),
    ('6604', '汇兑损益', 'expense', 'debit', None, False),
    ('6701', '信用减值损失', 'expense', 'debit', None, False),
    ('6702', '资产减值损失', 'expense', 'debit', None, False),
    ('6711', '营业外支出', 'expense', 'debit', None, False),
    ('6801', '所得税费用', 'expense', 'debit', None, False),
    ('6901', '以前年度损益调整', 'expense', 'debit', None, False),
]

DEFAULT_MAPPINGS = {
    'inventory': '1405',
    'grir': '220202',
    'payable': '220201',
    'prepaid': '1123',
    'receivable': '1122',
    'revenue': '6001',
    'cogs': '6301',
    'tax_input': '22210101',
    'tax_output': '22210102',
    'tax_payable': '222102',
    'cash': '1001',
    'bank': '1002',
    'suspense': '1902',
    'fx_gain_loss': '6604',
    'retained_earnings': '410401',
    'current_year_profit': '4103',
    'production_wip': '500101',
    'inventory_adjustment': '1901',
    'rounding': '6602',
    'discount': '6602',
}


def seed(apps, schema_editor):
    if schema_editor.connection.alias == settings.CONTROL_DB_ALIAS:
        return
    Account = apps.get_model('accounting', 'Account')
    AcctSchema = apps.get_model('accounting', 'AcctSchema')
    SchemaDefaultAccount = apps.get_model('accounting', 'SchemaDefaultAccount')
    Period = apps.get_model('accounting', 'Period')
    Currency = apps.get_model('common_doc', 'Currency')

    created = {}
    for code, name, account_type, direction, parent_code, is_summary in ACCOUNTS:
        parent = created.get(parent_code) if parent_code else None
        account, _ = Account.objects.update_or_create(
            code=code,
            defaults={
                'name': name,
                'account_type': account_type,
                'direction': direction,
                'parent': parent,
                'is_summary': is_summary,
                'is_active': True,
            },
        )
        created[code] = account

    currency = Currency.objects.filter(code='CNY').first() or Currency.objects.filter(
        is_base=True,
    ).first()
    if currency is None:
        raise RuntimeError('缺少本位币种，无法创建主账套')
    schema, _ = AcctSchema.objects.update_or_create(
        name='主账套',
        defaults={
            'standard': 'cas2024',
            'currency': currency,
            'costing_method': 'moving_average',
            'is_default': True,
            'is_active': True,
        },
    )
    for key, code in DEFAULT_MAPPINGS.items():
        SchemaDefaultAccount.objects.update_or_create(
            schema=schema, key=key, defaults={'account': created[code]},
        )

    year = timezone.localdate().year
    for month in range(1, 13):
        last_day = calendar.monthrange(year, month)[1]
        Period.objects.get_or_create(
            year=year,
            period_no=month,
            defaults={
                'start_date': date(year, month, 1),
                'end_date': date(year, month, last_day),
            },
        )


def unseed(apps, schema_editor):
    if schema_editor.connection.alias == settings.CONTROL_DB_ALIAS:
        return
    Account = apps.get_model('accounting', 'Account')
    AcctSchema = apps.get_model('accounting', 'AcctSchema')
    Period = apps.get_model('accounting', 'Period')
    AcctSchema.objects.filter(name='主账套').delete()
    Period.objects.filter(year=timezone.localdate().year).delete()
    Account.objects.filter(code__in=[row[0] for row in ACCOUNTS]).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('accounting', '0001_initial'),
        ('common_doc', '0002_seed_uom_currency'),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]
