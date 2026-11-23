"""多准则科目表：小企业会计准则科目种子 + 账套默认科目落位。

企业会计准则（cas2024）科目由 0002 迁移种子创建；小企业会计准则（small_business）
科目在本模块按《小企业会计准则——会计科目、主要账务处理和财务报表》口径维护，
通过 ``apply_standard`` 幂等落位到租户库，并为账套写入默认科目映射。
"""
from django.db import transaction

from .models import Account, AcctSchema, SchemaDefaultAccount

# (code, name, type, direction, parent_code, is_summary)
SMALL_BUSINESS_ACCOUNTS = [
    # 资产类
    ('1001', '库存现金', 'asset', 'debit', None, False),
    ('1002', '银行存款', 'asset', 'debit', None, False),
    ('1012', '其他货币资金', 'asset', 'debit', None, False),
    ('1101', '短期投资', 'asset', 'debit', None, False),
    ('1121', '应收票据', 'asset', 'debit', None, False),
    ('1122', '应收账款', 'asset', 'debit', None, False),
    ('1123', '预付账款', 'asset', 'debit', None, False),
    ('1131', '应收股利', 'asset', 'debit', None, False),
    ('1132', '应收利息', 'asset', 'debit', None, False),
    ('1221', '其他应收款', 'asset', 'debit', None, False),
    ('1401', '材料采购', 'asset', 'debit', None, False),
    ('1402', '在途物资', 'asset', 'debit', None, False),
    ('1403', '原材料', 'asset', 'debit', None, False),
    ('1404', '材料成本差异', 'asset', 'debit', None, False),
    ('1405', '库存商品', 'asset', 'debit', None, False),
    ('1407', '商品进销差价', 'asset', 'credit', None, False),
    ('1408', '委托加工物资', 'asset', 'debit', None, False),
    ('1411', '周转材料', 'asset', 'debit', None, False),
    ('1421', '消耗性生物资产', 'asset', 'debit', None, False),
    ('1501', '长期债券投资', 'asset', 'debit', None, False),
    ('1511', '长期股权投资', 'asset', 'debit', None, False),
    ('1601', '固定资产', 'asset', 'debit', None, False),
    ('1602', '累计折旧', 'asset', 'credit', None, False),
    ('1604', '在建工程', 'asset', 'debit', None, False),
    ('1605', '工程物资', 'asset', 'debit', None, False),
    ('1606', '固定资产清理', 'asset', 'debit', None, False),
    ('1621', '生产性生物资产', 'asset', 'debit', None, False),
    ('1622', '生产性生物资产累计折旧', 'asset', 'credit', None, False),
    ('1701', '无形资产', 'asset', 'debit', None, False),
    ('1702', '累计摊销', 'asset', 'credit', None, False),
    ('1801', '长期待摊费用', 'asset', 'debit', None, False),
    ('1901', '待处理财产损溢', 'asset', 'debit', None, False),
    # 负债类
    ('2001', '短期借款', 'liability', 'credit', None, False),
    ('2201', '应付票据', 'liability', 'credit', None, False),
    ('2202', '应付账款', 'liability', 'credit', None, True),
    ('220201', '应付账款—货款', 'liability', 'credit', '2202', False),
    ('220202', '应付账款—暂估', 'liability', 'credit', '2202', False),
    ('2203', '预收账款', 'liability', 'credit', None, False),
    ('2211', '应付职工薪酬', 'liability', 'credit', None, False),
    ('2221', '应交税费', 'liability', 'credit', None, True),
    ('222101', '应交增值税', 'liability', 'credit', '2221', True),
    ('22210101', '进项税额', 'liability', 'debit', '222101', False),
    ('22210102', '销项税额', 'liability', 'credit', '222101', False),
    ('22210103', '已交税金', 'liability', 'debit', '222101', False),
    ('222102', '未交增值税', 'liability', 'credit', '2221', False),
    ('222103', '应交所得税', 'liability', 'credit', '2221', False),
    ('222104', '应交个人所得税', 'liability', 'credit', '2221', False),
    ('2231', '应付利息', 'liability', 'credit', None, False),
    ('2232', '应付利润', 'liability', 'credit', None, False),
    ('2241', '其他应付款', 'liability', 'credit', None, False),
    ('2401', '递延收益', 'liability', 'credit', None, False),
    ('2501', '长期借款', 'liability', 'credit', None, False),
    ('2701', '长期应付款', 'liability', 'credit', None, False),
    # 所有者权益类
    ('3001', '实收资本', 'equity', 'credit', None, False),
    ('3002', '资本公积', 'equity', 'credit', None, False),
    ('3101', '盈余公积', 'equity', 'credit', None, False),
    ('3103', '本年利润', 'equity', 'credit', None, False),
    ('3104', '利润分配', 'equity', 'credit', None, True),
    ('310401', '未分配利润', 'equity', 'credit', '3104', False),
    # 成本类
    ('4001', '生产成本', 'cost', 'debit', None, True),
    ('400101', '基本生产成本', 'cost', 'debit', '4001', False),
    ('4101', '制造费用', 'cost', 'debit', None, False),
    ('4301', '研发支出', 'cost', 'debit', None, False),
    ('4401', '工程施工', 'cost', 'debit', None, False),
    # 损益类
    ('5001', '主营业务收入', 'revenue', 'credit', None, False),
    ('5051', '其他业务收入', 'revenue', 'credit', None, False),
    ('5111', '投资收益', 'revenue', 'credit', None, False),
    ('5301', '营业外收入', 'revenue', 'credit', None, False),
    ('5401', '主营业务成本', 'expense', 'debit', None, False),
    ('5402', '其他业务成本', 'expense', 'debit', None, False),
    ('5403', '税金及附加', 'expense', 'debit', None, False),
    ('5601', '销售费用', 'expense', 'debit', None, False),
    ('5602', '管理费用', 'expense', 'debit', None, False),
    ('5603', '财务费用', 'expense', 'debit', None, False),
    ('5711', '营业外支出', 'expense', 'debit', None, False),
    ('5801', '所得税费用', 'expense', 'debit', None, False),
]

# 账套默认科目用途 → 科目编码（按准则）
DEFAULT_CODES = {
    Account.Standard.CAS2024: {
        'inventory': '1405',
        'grir': '220202',
        'payable': '220201',
        'prepaid': '1123',
        'advance_received': '2203',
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
        'labor_cost': '2211',
        'inventory_adjustment': '1901',
        'rounding': '6602',
        'discount': '6602',
        'price_variance': '1404',
        'project_cost': '1472',
        'fixed_asset': '1601',
        'accumulated_depreciation': '1602',
        'depreciation_expense': '6601',
        'disposal_gain_loss': '6115',
        'salary_expense': '6601',
        'freight_expense': '6403',
    },
    Account.Standard.SMALL_BUSINESS: {
        'inventory': '1405',
        'grir': '220202',
        'payable': '220201',
        'prepaid': '1123',
        'advance_received': '2203',
        'receivable': '1122',
        'revenue': '5001',
        'cogs': '5401',
        'tax_input': '22210101',
        'tax_output': '22210102',
        'tax_payable': '222102',
        'cash': '1001',
        'bank': '1002',
        'suspense': '1901',
        'fx_gain_loss': '5603',
        'retained_earnings': '310401',
        'current_year_profit': '3103',
        'production_wip': '400101',
        'labor_cost': '2211',
        'inventory_adjustment': '1901',
        'rounding': '5602',
        'discount': '5603',
        'price_variance': '1404',
        'project_cost': '5401',
        'fixed_asset': '1601',
        'accumulated_depreciation': '1602',
        'depreciation_expense': '5602',
        'disposal_gain_loss': '5711',
        'salary_expense': '5602',
        'freight_expense': '5601',
    },
}


def seed_standard_accounts(standard):
    """幂等落位某准则的科目表；返回新建/更新数量。"""
    if standard == Account.Standard.CAS2024:
        # 企业会计准则科目已由迁移种子创建
        return {'created': 0, 'updated': 0}
    if standard != Account.Standard.SMALL_BUSINESS:
        raise ValueError(f'不支持的会计准则：{standard}')
    created = updated = 0
    nodes = {}
    for code, name, account_type, direction, parent_code, is_summary in (
            SMALL_BUSINESS_ACCOUNTS):
        defaults = {
            'name': name,
            'account_type': account_type,
            'direction': direction,
            'is_summary': is_summary,
            'is_active': True,
        }
        parent = nodes.get(parent_code) if parent_code else None
        if parent is not None:
            defaults['parent'] = parent
        account, is_created = Account.objects.update_or_create(
            standard=standard, code=code, defaults=defaults,
        )
        nodes[code] = account
        if is_created:
            created += 1
        else:
            updated += 1
    return {'created': created, 'updated': updated}


@transaction.atomic
def apply_standard(schema):
    """为新账套落位准则科目与默认科目映射（幂等）。"""
    if not isinstance(schema, AcctSchema):
        raise ValueError('schema 必须是 AcctSchema 实例')
    seeds = seed_standard_accounts(schema.standard)
    mapping = DEFAULT_CODES.get(schema.standard, {})
    accounts = {
        row.code: row for row in Account.objects.filter(standard=schema.standard)
    }
    applied = 0
    missing = []
    for key, code in mapping.items():
        account = accounts.get(code)
        if account is None:
            missing.append(f'{key}:{code}')
            continue
        SchemaDefaultAccount.objects.update_or_create(
            schema=schema, key=key, defaults={'account': account},
        )
        applied += 1
    return {
        'standard': schema.standard,
        'accounts_created': seeds['created'],
        'accounts_updated': seeds['updated'],
        'defaults_applied': applied,
        'missing': missing,
    }
