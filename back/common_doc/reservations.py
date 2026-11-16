"""大宗交易命名空间预留（BULK_TRADE_SPEC §7 R7）。

M3 不种子菜单/权限/取号规则，仅固定命名空间，防止后续与现有模块撞号：
- 菜单 6000–6999 段；
- 权限前缀 `trade:`；
- 单据编号前缀 TC/TD/WT/TS/AU。
"""

TRADE_MENU_SEGMENT_START = 6000
TRADE_MENU_SEGMENT_END = 6999
TRADE_PERMISSION_PREFIX = 'trade:'

TRADE_NUMBER_PREFIXES = {
    'contract': 'TC',
    'delivery': 'TD',
    'weigh_ticket': 'WT',
    'settlement': 'TS',
    'auction': 'AU',
}


def is_trade_permission(permission_key):
    """判断权限键是否属于大宗交易命名空间。"""
    return (permission_key or '').startswith(TRADE_PERMISSION_PREFIX)


def is_trade_menu_id(menu_id):
    """判断菜单 ID 是否落在预留段内。"""
    return TRADE_MENU_SEGMENT_START <= int(menu_id) <= TRADE_MENU_SEGMENT_END
