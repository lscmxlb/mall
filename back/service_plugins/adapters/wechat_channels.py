"""视频号渠道插件适配器（P4-7/D15）：自媒体渠道类插件（租户自有模式）。

- invoke：push_product（同步商品到视频号）、set_status（上架/下架）；
- 调试规则：DEBUG/TESTING 下确定性 mock（不发起真实网络请求）；
  生产一期未开通——视频号小店开放能力与店铺授权链路就绪后替换实现，协议契约不变。
"""
from ..protocol import PluginAdapter, ServicePluginError, debug_fallback_enabled, register_plugin

MOCK_EXTERNAL_PREFIX = 'mock_wxch_'


@register_plugin
class WechatChannelsAdapter(PluginAdapter):
    code = 'wechat_channels'

    def invoke(self, tenant_plugin, action, payload, config=None):
        config = config or {}
        if action == 'push_product':
            return self._push_product(payload, config)
        if action == 'set_status':
            return self._set_status(payload, config)
        raise ServicePluginError(f'视频号插件不支持操作：{action}')

    def _production_blocked(self):
        raise ServicePluginError('视频号小店生产对接需开通开放能力后接入（一期仅调试环境 mock）')

    def _push_product(self, payload, config):
        product_id = payload.get('product_id')
        title = (payload.get('title') or '').strip()
        if not product_id or not title:
            raise ServicePluginError('同步参数不完整（product_id / title）')
        skus = payload.get('skus') or []
        if not skus:
            raise ServicePluginError('商品无有效 SKU，不能同步到视频号')
        if not debug_fallback_enabled():
            self._production_blocked()
        return {
            'external_id': f'{MOCK_EXTERNAL_PREFIX}{product_id}',
            'external_status': 'approved',
            'message': '调试环境模拟同步成功（视频号商品审核通过）',
            'debug': True,
        }

    def _set_status(self, payload, config):
        external_id = (payload.get('external_id') or '').strip()
        target = payload.get('status')
        if not external_id or target not in ('on_sale', 'off_sale'):
            raise ServicePluginError('上下架参数不完整（external_id / status）')
        if not debug_fallback_enabled():
            self._production_blocked()
        return {
            'success': True,
            'external_id': external_id,
            'external_status': 'on_sale' if target == 'on_sale' else 'off_sale',
            'message': '调试环境模拟操作成功',
            'debug': True,
        }