"""视频号渠道网关（P4-7/D15）：复用 channels.py 通用同步/上下架契约。

- 同步与上下架一律经 invoke_plugin(tenant, 'wechat_channels', ...)；
- DEBUG/TESTING 下适配器走确定性 mock；生产接入需视频号小店开放能力（一期未开通）。
"""
from .channels import (
    ChannelError,
    build_push_payload,
    plugin_enabled as _plugin_enabled,
    set_channel_shelf,
    sync_channel_listing,
)
from .services import ensure_wechat_channels_listing

PLUGIN_CODE = 'wechat_channels'
LABEL = '视频号'


class WechatChannelsError(ChannelError):
    """视频号渠道业务错误（视图层统一转 400）。"""


def plugin_enabled(tenant):
    """租户是否已启用视频号插件（无租户上下文视为未启用）。"""
    return _plugin_enabled(tenant, PLUGIN_CODE)


def sync_wechat_channels_listing(product, tenant):
    """同步商品到视频号（push_product）：回填 external_id/状态快照；返回 listing。"""
    try:
        return sync_channel_listing(
            plugin_code=PLUGIN_CODE, label=LABEL, product=product, tenant=tenant,
            ensure_listing=ensure_wechat_channels_listing,
        )
    except ChannelError as exc:
        raise WechatChannelsError(str(exc)) from exc


def set_wechat_channels_shelf(product, tenant, status):
    """视频号上架/下架（set_status）：幂等（同状态直返）；未同步拒绝。返回 listing。"""
    try:
        return set_channel_shelf(
            plugin_code=PLUGIN_CODE, label=LABEL, product=product, tenant=tenant,
            status=status, ensure_listing=ensure_wechat_channels_listing,
        )
    except ChannelError as exc:
        raise WechatChannelsError(str(exc)) from exc