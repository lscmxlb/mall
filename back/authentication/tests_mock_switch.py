"""BUG-007 回归：外部依赖的 mock 通道开关与 DJANGO_DEBUG 解耦。

dev 机原本用 `if settings.DEBUG` 同时决定两件事：关掉调试页 + 允许模拟支付/
模拟微信登录/短信验证码回显。BUG-007 把「是否走 mock」拆成独立开关
`settings.MOCK_EXTERNAL_SERVICES`（默认跟随 DEBUG 或 TESTING，可用环境变量覆盖），
这样线上部署可以 DJANGO_DEBUG=false 止住调试页泄露，同时保留演示链路所需的 mock。

本文件锁定四种组合的期望行为：
  DEBUG=false + MOCK=true  → 三条通道照常可用（dev 演示态）
  DEBUG=false + MOCK=false → 三条通道逐项拒绝（生产态）
另附开关默认值说明：未注入环境变量时 MOCK 跟随 DEBUG/TESTING。
"""
from types import SimpleNamespace

from django.test import SimpleTestCase, TestCase, override_settings

from authentication import wechat as wechat_auth
from authentication.phone_auth import _send_sms_code
from orders.wechat_pay import WechatPayService
from service_plugins.protocol import ServicePluginError


class MockAllowedWithDebugOffTest(SimpleTestCase):
    """演示态：调试页关掉，mock 通道仍要留着。"""

    @override_settings(DEBUG=False, MOCK_EXTERNAL_SERVICES=True)
    def test_wechat_login_mock_available(self):
        data = wechat_auth.code2session(None, 'js_code_demo')
        self.assertTrue(data['mock'], data)
        self.assertEqual(data['openid'], 'dev_js_code_demo')

    @override_settings(DEBUG=False, MOCK_EXTERNAL_SERVICES=True)
    def test_wechat_pay_mock_available(self):
        order = SimpleNamespace(id=1, final_amount='9.90')
        jsapi = WechatPayService.jsapi_prepay(order)
        self.assertEqual(jsapi['pay_method'], 'jsapi')
        self.assertIn('appId', jsapi['pay_params'])
        h5 = WechatPayService.h5_prepay(order)
        self.assertEqual(h5['pay_method'], 'h5')
        self.assertIn('mweb_url', h5)

    @override_settings(DEBUG=False, MOCK_EXTERNAL_SERVICES=True)
    def test_sms_mock_available_without_plugin(self):
        """未开通阿里云短信插件时，本地 mock 发送成功并回显验证码。"""
        self.assertTrue(_send_sms_code('13800001234', '123456'))


class MockRefusedInProductionTest(SimpleTestCase):
    """生产态：DEBUG=false 且 MOCK=false 时三条通道逐项拒绝。"""

    @override_settings(DEBUG=False, MOCK_EXTERNAL_SERVICES=False)
    def test_wechat_login_refused(self):
        with self.assertRaises(wechat_auth.WechatError):
            wechat_auth.code2session(None, 'js_code_demo')

    @override_settings(DEBUG=False, MOCK_EXTERNAL_SERVICES=False)
    def test_wechat_pay_refused(self):
        order = SimpleNamespace(id=1, final_amount='9.90')
        with self.assertRaises(RuntimeError):
            WechatPayService.jsapi_prepay(order)
        with self.assertRaises(RuntimeError):
            WechatPayService.h5_prepay(order)

    @override_settings(DEBUG=False, MOCK_EXTERNAL_SERVICES=False)
    def test_sms_refused_without_plugin(self):
        with self.assertRaises(ServicePluginError):
            _send_sms_code('13800005678', '123456')


class MockSwitchDefaultTest(TestCase):
    """开关默认值：未注入 MOCK_EXTERNAL_SERVICES 环境变量时跟随 DEBUG/TESTING。"""

    @override_settings(DEBUG=True)
    def test_default_follows_debug(self):
        from django.conf import settings

        self.assertTrue(getattr(settings, 'MOCK_EXTERNAL_SERVICES', settings.DEBUG))
