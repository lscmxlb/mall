"""单据类型命名空间（BULK_TRADE_SPEC §7 R4 预留）。

M3 不创建这些单据；下一期 `trade` app 直接引用常量，
避免过账适配器与审批配置里散落裸字符串。
"""

TRADE_CONTRACT = 'trade_contract'
TRADE_DELIVERY = 'trade_delivery'
WEIGH_TICKET = 'weigh_ticket'
TRADE_SETTLEMENT = 'trade_settlement'

TRADE_DOC_TYPES = frozenset({
    TRADE_CONTRACT,
    TRADE_DELIVERY,
    WEIGH_TICKET,
    TRADE_SETTLEMENT,
})


def is_trade_doc_type(doc_type):
    """判断是否为大宗交易预留单据类型。"""
    return doc_type in TRADE_DOC_TYPES
