"""模块注册表路径映射（D7）：API 层模块开关校验用。

未列出的路径属于平台基础能力（用户/角色/审计/工作流/存储/插件等），
不参与模块开关。
"""

MODULE_PATH_PREFIXES = {
    'mall': (
        '/api/products/', '/api/orders/', '/api/cart/', '/api/coupons/', '/api/links/',
        '/api/screening/', '/api/reviews/', '/api/brand/', '/api/aftersale/',
        '/api/display/', '/api/interaction/',
    ),
    'store': ('/api/store/',),
    'warehouse': ('/api/warehouse/', '/api/batch/', '/api/express/'),
    'media': ('/api/articles/', '/api/content/', '/api/media/'),
    'purchase': ('/api/partners/', '/api/purchase/', '/api/procurement/', '/api/sales/'),
    'production': ('/api/production/',),
    'finance': ('/api/finance/', '/api/settlement/'),
}

_PREFIX_TO_MODULE = {
    prefix: module
    for module, prefixes in MODULE_PATH_PREFIXES.items()
    for prefix in prefixes
}


def module_for_path(path):
    """返回请求路径所属模块码；未映射返回 None。"""
    for prefix, module in _PREFIX_TO_MODULE.items():
        if path.startswith(prefix):
            return module
    return None
