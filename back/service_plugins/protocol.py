"""ServicePlugin 协议（D5）：适配器基类 + 注册表 + 自动发现。

插件适配器实现方约定：
- 在 service_plugins/adapters/ 下新建模块，定义 PluginAdapter 子类并加 @register_plugin；
- invoke 为主动调用入口（下单/发短信等），callback 为外部异步通知入口，reconcile 供对账任务用；
- 业务错误一律抛 ServicePluginError（上层转 400，回调场景同时留痕）；
- 未注册适配器的插件在 DEBUG/TESTING 下走确定性调试回退（沿用 M1 mock 先例），生产拒绝。
"""
import importlib
import pkgutil

from django.conf import settings


class ServicePluginError(Exception):
    """插件业务错误（配置缺失/状态不允许/上游拒绝等），调用方与回调方统一捕获。"""


class PluginAdapter:
    """插件适配器基类：无状态单例，禁止在实例上保存请求级数据。"""

    code = ''

    def invoke(self, tenant_plugin, action, payload, config=None):
        """租户侧主动调用。config 为解密后的租户配置（已过启用与就绪校验）。"""
        raise ServicePluginError(f'插件 {self.code} 未实现 invoke')

    def callback(self, tenant_plugin, request):
        """外部回调处理。返回可序列化结果；失败抛 ServicePluginError。"""
        raise ServicePluginError(f'插件 {self.code} 未实现 callback')

    def reconcile(self, tenant_plugin):
        """对账（可选）：返回 {'status': ..., 'detail': ...} 供定时任务消费。"""
        return {'status': 'skip', 'detail': '该插件暂不支持对账'}


_ADAPTERS = {}
_discovered = False


def register_plugin(adapter_cls):
    if not getattr(adapter_cls, 'code', ''):
        raise ValueError(f'{adapter_cls.__name__} 缺少 code 属性')
    _ADAPTERS[adapter_cls.code] = adapter_cls()
    return adapter_cls


def _ensure_discovered():
    global _discovered
    if _discovered:
        return
    _discovered = True
    from . import adapters

    for module_info in pkgutil.iter_modules(adapters.__path__):
        importlib.import_module(f'{adapters.__name__}.{module_info.name}')


def get_adapter(code):
    """按插件编码取适配器实例；未注册返回 None。"""
    _ensure_discovered()
    return _ADAPTERS.get(code)


def registered_codes():
    _ensure_discovered()
    return sorted(_ADAPTERS)


def debug_fallback_enabled():
    """调试回退开关：DEBUG 或测试环境允许无适配器时确定性 mock，生产拒绝。"""
    return bool(getattr(settings, 'DEBUG', False)) or bool(getattr(settings, 'TESTING', False))
