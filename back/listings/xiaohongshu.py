"""小红书渠道网关（P4-7/D15）：复用 channels.py 通用同步/上下架契约。

- 同步与上下架一律经 invoke_plugin(tenant, 'xiaohongshu', ...)；
- DEBUG/TESTING 下适配器走确定性 mock；生产接入需小红书开放平台资质（一期未开通）。
"""
from .channels import (
    ChannelError,
    build_push_payload,
    plugin_enabled as _plugin_enabled,
    set_channel_shelf,
    sync_channel_listing,
)
from .services import ensure_xiaohongshu_listing

PLUGIN_CODE = 'xiaohongshu'
LABEL = '小红书'


class XiaohongshuError(ChannelError):
    """小红书渠道业务错误（视图层统一转 400）。"""


def plugin_enabled(tenant):
    """租户是否已启用小红书插件（无租户上下文视为未启用）。"""
    return _plugin_enabled(tenant, PLUGIN_CODE)


def sync_xiaohongshu_listing(product, tenant):
    """同步商品到小红书（push_product）：回填 external_id/状态快照；返回 listing。"""
    try:
        return sync_channel_listing(
            plugin_code=PLUGIN_CODE, label=LABEL, product=product, tenant=tenant,
            ensure_listing=ensure_xiaohongshu_listing,
        )
    except ChannelError as exc:
        raise XiaohongshuError(str(exc)) from exc


def set_xiaohongshu_shelf(product, tenant, status):
    """小红书上架/下架（set_status）：幂等（同状态直返）；未同步拒绝。返回 listing。"""
    try:
        return set_channel_shelf(
            plugin_code=PLUGIN_CODE, label=LABEL, product=product, tenant=tenant,
            status=status, ensure_listing=ensure_xiaohongshu_listing,
        )
    except ChannelError as exc:
        raise XiaohongshuError(str(exc)) from exc