"""过账适配器注册表（spec §2.2：accounting 与各业务 app 解耦，对标 MDocBaseType.getAccountingInstance）。

M0 只落注册机制；M1 的 accounting 与各业务 app 通过 register_posting_adapter 接入，
common_doc 不反向 import 任何业务 app。
"""

_POSTING_ADAPTERS = {}


def register_posting_adapter(doc_type, adapter):
    """注册单据过账适配器：adapter.post(doc) 生成分录并置 doc.posted。"""
    _POSTING_ADAPTERS[doc_type] = adapter


def get_posting_adapter(doc_type):
    return _POSTING_ADAPTERS.get(doc_type)


def registered_doc_types():
    return frozenset(_POSTING_ADAPTERS)


def unregister_posting_adapter(doc_type):
    return _POSTING_ADAPTERS.pop(doc_type, None)
