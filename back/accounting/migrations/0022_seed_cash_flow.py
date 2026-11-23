"""种子：现金流量表项目 + 科目默认映射（按 2024 企业会计准则科目表）。"""
from django.db import migrations

ITEMS = [
    # (code, name, activity, direction, sort_order)
    ('CF01', '销售商品、提供劳务收到的现金', 'operating', 'in', 10),
    ('CF02', '收到的税费返还', 'operating', 'in', 20),
    ('CF03', '收到其他与经营活动有关的现金', 'operating', 'in', 30),
    ('CF04', '购买商品、接受劳务支付的现金', 'operating', 'out', 40),
    ('CF05', '支付给职工以及为职工支付的现金', 'operating', 'out', 50),
    ('CF06', '支付的各项税费', 'operating', 'out', 60),
    ('CF07', '支付其他与经营活动有关的现金', 'operating', 'out', 70),
    ('CF08', '收回投资收到的现金', 'investing', 'in', 10),
    ('CF09', '取得投资收益收到的现金', 'investing', 'in', 20),
    ('CF10', '处置固定资产、无形资产和其他长期资产收回的现金净额', 'investing', 'in', 30),
    ('CF11', '购建固定资产、无形资产和其他长期资产支付的现金', 'investing', 'out', 40),
    ('CF12', '投资支付的现金', 'investing', 'out', 50),
    ('CF13', '吸收投资收到的现金', 'financing', 'in', 10),
    ('CF14', '取得借款收到的现金', 'financing', 'in', 20),
    ('CF15', '偿还债务支付的现金', 'financing', 'out', 30),
    ('CF16', '分配股利、利润或偿付利息支付的现金', 'financing', 'out', 40),
    ('CF17', '收到其他与筹资活动有关的现金', 'financing', 'in', 50),
    ('CF18', '支付其他与筹资活动有关的现金', 'financing', 'out', 60),
]

# code -> (借方项目, 贷方项目)；借方发生=付现，贷方发生=收现；None 表示不归类
MAPPINGS = {
    '1001': (None, None), '1002': (None, None), '1012': (None, None),
    '1101': ('CF12', 'CF08'),
    '1121': ('CF07', 'CF01'), '1122': ('CF07', 'CF01'),
    '1123': ('CF04', None), '1124': ('CF07', 'CF01'), '1125': (None, None),
    '1131': ('CF12', 'CF09'), '1132': ('CF12', 'CF09'),
    '1221': ('CF07', 'CF03'), '1231': ('CF07', 'CF03'),
    '1401': ('CF04', None), '1402': ('CF04', None), '1403': ('CF04', None),
    '1404': ('CF04', None), '1405': ('CF04', None), '1406': ('CF04', None),
    '1407': ('CF04', None), '1408': ('CF04', None), '1409': ('CF04', None),
    '1410': (None, None), '1411': ('CF04', None), '1412': ('CF04', None),
    '1413': (None, None), '1414': ('CF04', None), '1471': (None, None),
    '1472': ('CF04', None),
    '1501': ('CF12', 'CF08'), '1502': (None, None), '1503': ('CF12', 'CF08'),
    '1504': ('CF12', 'CF08'), '1511': ('CF12', 'CF08'), '1512': (None, None),
    '1518': (None, None), '1521': ('CF11', 'CF10'), '1522': (None, None),
    '1523': (None, None), '1531': ('CF12', 'CF08'), '1532': (None, None),
    '1601': ('CF11', 'CF10'), '1602': (None, None), '1603': (None, None),
    '1604': ('CF11', 'CF10'), '1605': ('CF11', 'CF10'), '1606': ('CF11', 'CF10'),
    '1607': (None, None), '1608': (None, None), '1609': ('CF11', 'CF10'),
    '1701': ('CF11', 'CF10'), '1702': (None, None), '1703': (None, None),
    '1711': ('CF11', 'CF10'), '1712': (None, None),
    '1801': ('CF11', None), '1811': (None, None), '1901': (None, None),
    '1902': (None, None),
    '2001': ('CF15', 'CF14'), '2101': ('CF15', 'CF14'),
    '2201': ('CF04', None), '2202': ('CF04', None),
    '2203': (None, 'CF01'), '2204': (None, 'CF01'), '2211': ('CF05', None),
    '2221': (None, None), '222101': (None, None),
    '22210101': (None, None), '22210102': (None, 'CF01'),
    '22210103': ('CF06', None), '22210104': (None, None),
    '22210105': (None, None),
    '222102': ('CF06', None), '222103': ('CF06', None), '222104': ('CF06', None),
    '222105': ('CF06', None), '222106': ('CF06', None), '222107': ('CF06', None),
    '222108': ('CF06', None), '222109': ('CF06', None), '222110': ('CF06', None),
    '2231': ('CF16', None), '2232': ('CF16', None), '2241': ('CF07', 'CF03'),
    '2401': (None, 'CF03'),
    '2501': ('CF15', 'CF14'), '2502': ('CF15', 'CF14'), '2503': (None, None),
    '2701': ('CF15', 'CF14'), '2702': ('CF15', 'CF14'), '2711': ('CF18', 'CF17'),
    '2801': (None, None), '2901': (None, None),
    '3001': (None, None), '3002': (None, None), '3101': (None, None),
    '3201': (None, None), '3202': (None, None),
    '4001': (None, 'CF13'), '4002': (None, 'CF13'), '4003': (None, 'CF13'),
    '4101': (None, None), '4103': (None, None), '4104': (None, None),
    '410401': ('CF16', None), '410402': ('CF16', None),
    '4201': (None, 'CF13'), '4301': (None, None),
    '5001': ('CF04', None), '500101': ('CF04', None), '500102': ('CF04', None),
    '5101': ('CF04', None), '5201': ('CF04', None),
    '5301': ('CF04', None), '530101': ('CF04', None), '530102': ('CF04', None),
    '6001': (None, 'CF01'), '6051': (None, 'CF01'), '6101': (None, None),
    '6111': (None, 'CF09'), '6112': (None, None), '6115': (None, 'CF10'),
    '6117': (None, 'CF03'), '6201': (None, 'CF03'),
    '6301': ('CF04', None), '6401': ('CF04', None), '6402': ('CF06', None),
    '6403': ('CF07', None),
    '6601': ('CF07', None), '6602': ('CF16', None), '6603': ('CF07', None),
    '6604': ('CF07', None),
    '6701': ('CF07', None), '6702': ('CF07', None), '6711': ('CF07', None),
    '6801': ('CF06', None), '6901': ('CF07', None),
}


def seed_cash_flow(apps, schema_editor):
    CashFlowItem = apps.get_model('accounting', 'CashFlowItem')
    CashFlowAccountMap = apps.get_model('accounting', 'CashFlowAccountMap')
    Account = apps.get_model('accounting', 'Account')

    items = {}
    for code, name, activity, direction, sort_order in ITEMS:
        item, _ = CashFlowItem.objects.update_or_create(
            code=code,
            defaults={
                'name': name, 'activity': activity, 'direction': direction,
                'sort_order': sort_order, 'is_active': True,
            },
        )
        items[code] = item

    accounts = list(Account.objects.all())
    by_id = {account.id: account for account in accounts}
    resolved = {}

    def resolve(account):
        """向上继承：科目本身未配置映射时沿用最近上级配置。"""
        chain = []
        node = account
        while node is not None and node.id not in resolved:
            chain.append(node)
            node = by_id.get(node.parent_id) if node.parent_id else None
        for node in reversed(chain):
            mapping = MAPPINGS.get(node.code)
            if mapping is None and node.parent_id:
                mapping = resolved.get(node.parent_id)
            resolved[node.id] = mapping

    for account in accounts:
        resolve(account)

    for account in accounts:
        mapping = resolved.get(account.id)
        if not mapping:
            continue
        debit_code, credit_code = mapping
        if not debit_code and not credit_code:
            continue
        CashFlowAccountMap.objects.update_or_create(
            account_id=account.id,
            defaults={
                'debit_item_id': items[debit_code].id if debit_code else None,
                'credit_item_id': items[credit_code].id if credit_code else None,
            },
        )


def unseed_cash_flow(apps, schema_editor):
    CashFlowAccountMap = apps.get_model('accounting', 'CashFlowAccountMap')
    CashFlowItem = apps.get_model('accounting', 'CashFlowItem')
    CashFlowAccountMap.objects.all().delete()
    CashFlowItem.objects.all().delete()


class Migration(migrations.Migration):

    dependencies = [
        ('accounting', '0021_cashflowitem_cashflowaccountmap'),
    ]

    operations = [
        migrations.RunPython(seed_cash_flow, unseed_cash_flow),
    ]