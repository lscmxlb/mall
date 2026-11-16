"""冒烟测试：不依赖数据库，验证框架可启动与关键约定未被破坏（Phase 0 起逐阶段扩展）。"""

from django.core.management import call_command


def test_django_check():
    call_command('check')


def test_control_plane_router():
    from django_project.db_routers import ControlPlaneRouter
    from products.models import Product
    from tenants.models import Tenant

    router = ControlPlaneRouter()
    assert router.db_for_read(Tenant) == 'control'
    assert router.db_for_write(Tenant) == 'control'
    assert router.db_for_read(Product) is None
    assert router.allow_migrate('control', 'tenants') is True
    assert router.allow_migrate('default', 'tenants') is False
    assert router.allow_migrate('control', 'roles') is True
    assert router.allow_migrate('default', 'roles') is True


def test_module_path_mapping():
    from tenants.modules import module_for_path

    assert module_for_path('/api/products/') == 'mall'
    assert module_for_path('/api/finance/accounting-profile/') == 'finance'
    assert module_for_path('/api/users/') is None


def test_console_urls_resolve():
    from django.urls import resolve

    assert resolve('/console/api/tenants/').view_name == 'console_tenant_list'
    assert resolve('/console/api/tenants/demo/modules/toggle/').view_name == 'console_tenant_module_toggle'


def test_phase2_urls_resolve():
    from django.urls import resolve

    assert resolve('/api/partners/').view_name == 'partner_list'
    assert resolve('/api/partners/1/update/').view_name == 'partner_update'
    assert resolve('/api/purchase/orders/').view_name == 'purchase_order_list'
    assert resolve('/api/purchase/orders/1/confirm/').view_name == 'purchase_order_confirm'
    assert resolve('/api/purchase/orders/1/receive/').view_name == 'purchase_order_receive'
    assert resolve('/api/finance/payables/').view_name == 'payable_list'
    assert resolve('/api/finance/payables/1/pay/').view_name == 'payable_pay'
    assert resolve('/api/workflow/approval-policies/').view_name == 'approval_policy_list'
    assert resolve('/api/workflow/approvals/1/approve/').view_name == 'approval_approve'
    assert resolve('/api/workflow/flows/').view_name == 'workflow_flow_list'


def test_phase2_domain_contracts():
    from finance.models import Payable
    from partners.models import BusinessPartner
    from purchase.models import PurchaseOrder
    from tenants.modules import module_for_path
    from workflow.models import ApprovalPolicy

    assert {c for c, _ in PurchaseOrder.Status.choices} == {
        'draft', 'confirmed', 'partial_received', 'received', 'cancelled'}
    assert {c for c, _ in Payable.Status.choices} == {'unpaid', 'partial', 'paid'}
    assert {c for c, _ in BusinessPartner.Type.choices} == {
        'supplier', 'customer', 'both', 'employee'}
    assert dict(ApprovalPolicy.DOC_TYPE_CHOICES)['purchase_order'] == '采购单'
    assert module_for_path('/api/partners/') == 'purchase'
    assert module_for_path('/api/purchase/orders/') == 'purchase'
    assert module_for_path('/api/finance/payables/') == 'finance'


def test_m1_urls_resolve():
    from django.urls import resolve

    assert resolve('/api/auth/wechat/login/').view_name == 'wechat_login'
    assert resolve('/console/api/tenants/local/wechat/').view_name == 'console_tenant_wechat'


def test_m1_tenant_wechat_fields():
    from tenants.models import Tenant

    field_names = {f.name for f in Tenant._meta.get_fields()}
    assert 'wx_appid' in field_names
    assert 'wx_secret_encrypted' in field_names
    assert isinstance(Tenant.wx_secret, property)
    assert isinstance(Tenant.wechat_configured, property)


def test_m1_secret_encryption_roundtrip():
    from tenants.security import encrypt_secret, decrypt_secret

    assert encrypt_secret('') == ''
    token = encrypt_secret('m1-smoke-secret')
    assert token and token != 'm1-smoke-secret'
    assert decrypt_secret(token) == 'm1-smoke-secret'
    assert decrypt_secret('not-a-valid-token') == ''


def test_m1_wechat_binding_contract():
    from authentication.models import WechatBinding

    assert WechatBinding._meta.get_field('openid').unique is True
    assert WechatBinding._meta.get_field('user').remote_field.related_name == 'wechat_bindings'


def test_m1_wechat_config_contract():
    from types import SimpleNamespace

    from authentication.wechat import tenant_wechat_config

    assert tenant_wechat_config(None) is None
    assert tenant_wechat_config(SimpleNamespace(wx_appid='', wx_secret='')) is None
    assert tenant_wechat_config(SimpleNamespace(wx_appid='wx1', wx_secret='s1')) == {
        'appid': 'wx1', 'secret': 's1'}


def test_m2_urls_resolve():
    from django.urls import resolve

    assert resolve('/api/products/').view_name == 'product_list'
    assert resolve('/api/products/1/').view_name == 'product_detail'
    assert resolve('/api/products/1/images/').view_name == 'product_images'
    assert resolve('/api/products/categories/').view_name == 'product_categories'
    assert resolve('/api/cart/add/').view_name == 'cart_add'
    assert resolve('/api/cart/count/').view_name == 'cart_count'


def test_m3_urls_resolve():
    from django.urls import resolve

    assert resolve('/api/cart/items/').view_name == 'cart_list'
    assert resolve('/api/cart/update/').view_name == 'cart_update'
    assert resolve('/api/cart/remove/').view_name == 'cart_remove'
    assert resolve('/api/cart/remove_batch/').view_name == 'cart_remove_batch'
    assert resolve('/api/cart/clear/').view_name == 'cart_clear'
    assert resolve('/api/orders/').view_name == 'order_list'
    assert resolve('/api/orders/create/').view_name == 'order_create'
    assert resolve('/api/orders/preview/').view_name == 'order_preview'
    assert resolve('/api/orders/1/').view_name == 'order_detail'
    assert resolve('/api/orders/1/cancel/').view_name == 'order_cancel'
    assert resolve('/api/orders/1/complete/').view_name == 'order_complete'
    assert resolve('/api/orders/1/pay/').view_name == 'order_pay'
    assert resolve('/api/orders/1/pay/confirm/').view_name == 'order_pay_confirm'
    assert resolve('/api/users/addresses/').view_name == 'address_list'
    assert resolve('/api/users/address/create/').view_name == 'address_create'
    assert resolve('/api/users/address/1/update/').view_name == 'address_update'
    assert resolve('/api/users/address/1/delete/').view_name == 'address_delete'


def test_m4_permission_cache_scoped_by_db():
    """RBAC 权限缓存键必须带当前连接库维度（控制平面与租户平面互不污染，M4 回归）。"""
    from django.core.cache import cache
    from django.db import connection

    from roles import services

    original = connection.settings_dict['NAME']
    key_a = services._cache_key('perms', 1)
    cache.set(key_a, 'A', 5)
    try:
        connection.settings_dict['NAME'] = f'{original}.other'
        key_b = services._cache_key('perms', 1)
        assert key_b != key_a
        assert cache.get(key_b) is None
    finally:
        connection.settings_dict['NAME'] = original
        cache.delete(key_a)


def test_p3_urls_resolve():
    from django.urls import resolve

    expected = {
        '/api/production/boms/': 'bom_list',
        '/api/production/boms/create/': 'bom_create',
        '/api/production/boms/requirements/': 'bom_requirements',
        '/api/production/boms/1/': 'bom_detail',
        '/api/production/boms/1/update/': 'bom_update',
        '/api/production/boms/1/activate/': 'bom_activate',
        '/api/production/boms/1/delete/': 'bom_delete',
    }
    for path, name in expected.items():
        assert resolve(path).url_name == name, path


def test_p3_bom_domain_contracts():
    from tenants.modules import module_for_path

    from production.models import Bom, BomItem
    from production.services import MAX_EXPLODE_DEPTH, explode, requirement_plan

    assert {c for c, _ in Bom.Status.choices} == {'draft', 'active', 'archived'}
    bom_fields = {f.name for f in Bom._meta.get_fields()}
    assert {'code', 'sku', 'version', 'status', 'remark', 'activated_at'} <= bom_fields
    assert ('sku', 'version') in [tuple(u) for u in Bom._meta.unique_together]
    item_fields = {f.name for f in BomItem._meta.get_fields()}
    assert {'bom', 'sku', 'quantity', 'loss_rate'} <= item_fields
    assert isinstance(BomItem.effective_quantity, property)
    assert ('bom', 'sku') in [tuple(u) for u in BomItem._meta.unique_together]
    assert MAX_EXPLODE_DEPTH > 0
    assert callable(explode) and callable(requirement_plan)
    assert module_for_path('/api/production/boms/') == 'production'
    assert module_for_path('/api/production/boms/1/activate/') == 'production'


def test_p3_bom_effective_quantity():
    from decimal import Decimal

    from production.models import BomItem

    item = BomItem(quantity=Decimal('2'), loss_rate=Decimal('5'))
    assert item.effective_quantity == Decimal('2.1')
    item = BomItem(quantity=Decimal('1'), loss_rate=Decimal('0'))
    assert item.effective_quantity == Decimal('1')


def test_p3_order_urls_resolve():
    from django.urls import resolve

    expected = {
        '/api/production/orders/': 'production_order_list',
        '/api/production/orders/create/': 'production_order_create',
        '/api/production/orders/1/': 'production_order_detail',
        '/api/production/orders/1/update/': 'production_order_update',
        '/api/production/orders/1/confirm/': 'production_order_confirm',
        '/api/production/orders/1/issue/': 'production_order_issue',
        '/api/production/orders/1/produce/': 'production_order_produce',
        '/api/production/orders/1/cancel/': 'production_order_cancel',
        '/api/production/orders/1/delete/': 'production_order_delete',
        '/api/production/orders/1/logs/': 'production_order_logs',
    }
    for path, name in expected.items():
        assert resolve(path).url_name == name, path


def test_p3_order_domain_contracts():
    from tenants.modules import module_for_path

    from production.models import (
        ProductionOrder,
        ProductionOrderLine,
        ProductionOrderLog,
    )
    from production import services
    from warehouse.models import StockMovement

    assert set(ProductionOrder.Status.values) == {
        'draft', 'confirmed', 'in_progress', 'completed', 'cancelled'}
    order_fields = {f.name for f in ProductionOrder._meta.get_fields()}
    assert {
        'code', 'bom', 'sku', 'quantity', 'warehouse', 'parent_order', 'order_date',
        'produced_quantity', 'waste_quantity', 'confirmed_at', 'started_at',
        'completed_at', 'cancelled_at',
    } <= order_fields
    assert ProductionOrder._meta.get_field('parent_order').remote_field.related_name == 'sub_orders'
    line_fields = {f.name for f in ProductionOrderLine._meta.get_fields()}
    assert {'order', 'sku', 'required_quantity', 'issued_quantity'} <= line_fields
    assert isinstance(ProductionOrderLine.outstanding_quantity, property)
    assert ('order', 'sku') in [tuple(u) for u in ProductionOrderLine._meta.unique_together]
    assert ProductionOrderLog._meta.ordering == ['-created_at']
    assert ProductionOrderLog._meta.get_field('order').remote_field.related_name == 'logs'

    biz_types = dict(StockMovement.BIZ_TYPE_CHOICES)
    assert len(biz_types) == 18
    assert biz_types['produce_issue'] == '生产领料'
    assert biz_types['produce_in'] == '生产入库'

    assert module_for_path('/api/production/orders/') == 'production'
    assert module_for_path('/api/production/orders/1/issue/') == 'production'

    for fn in (services.create_order, services.confirm_order, services.issue_materials,
               services.produce_output, services.cancel_order, services.delete_order):
        assert callable(fn)


def test_p3_order_derived_fields():
    from production.models import ProductionOrder, ProductionOrderLine

    order = ProductionOrder(quantity=10, produced_quantity=4)
    assert order.remaining_quantity == 6
    assert order.is_sub_order is False
    order.parent_order_id = 1
    assert order.is_sub_order is True
    line = ProductionOrderLine(required_quantity=20, issued_quantity=5)
    assert line.outstanding_quantity == 15


def test_p3_approval_domain_contracts():
    from production import services
    from workflow import services as workflow_services
    from workflow.models import ApprovalPolicy

    assert dict(ApprovalPolicy.DOC_TYPE_CHOICES)['production_order'] == '生产单'
    assert {'quantity_gte', 'quantity_gt', 'quantity_lte', 'quantity_lt', 'sku_id'} <= \
        workflow_services.CONDITION_KEYS
    assert workflow_services._HANDLERS.get('production_order') is not None
    for fn in (services.confirm_order, services._do_confirm,
               services._on_production_approval, services.register_approval_handler):
        assert callable(fn)


def test_p3_approval_condition_matching():
    from workflow.services import match_condition

    assert match_condition(None, {}) is True
    assert match_condition({}, {'quantity': '20'}) is True
    assert match_condition({'quantity_gte': 10}, {'quantity': '20'}) is True
    assert match_condition({'quantity_gt': 20}, {'quantity': '20'}) is False
    assert match_condition({'quantity_lte': 20}, {'quantity': '20'}) is True
    assert match_condition({'quantity_lt': 20}, {'quantity': '20'}) is False
    assert match_condition({'sku_id': 7}, {'sku_id': 7}) is True
    assert match_condition({'sku_id': 7}, {'sku_id': 8}) is False
    assert match_condition({'quantity_gte': 10, 'sku_id': 7}, {'quantity': '20', 'sku_id': 7}) is True
    assert match_condition({'quantity_gte': 10, 'sku_id': 7}, {'quantity': '20', 'sku_id': 8}) is False
    assert match_condition({'quantity_gte': 10}, {'quantity': None}) is False
    assert match_condition({'unknown_key': 1}, {'quantity': '20'}) is False


def test_p3_cost_urls_resolve():
    from django.urls import resolve

    expected = {
        '/api/production/orders/1/costs/': 'production_order_costs',
        '/api/production/orders/1/costs/add/': 'production_order_cost_add',
        '/api/production/orders/1/costs/3/delete/': 'production_order_cost_delete',
    }
    for path, name in expected.items():
        assert resolve(path).url_name == name, path


def test_p3_cost_domain_contracts():
    from tenants.modules import module_for_path

    from production import costing
    from production.models import ProductionOrderCost

    assert set(ProductionOrderCost.CostType.values) == {'labor', 'manufacturing', 'other'}
    cost_fields = {f.name for f in ProductionOrderCost._meta.get_fields()}
    assert {'order', 'cost_type', 'amount', 'remark', 'created_by', 'created_at'} <= cost_fields
    assert ProductionOrderCost._meta.get_field('order').remote_field.related_name == 'cost_lines'
    assert ProductionOrderCost._meta.ordering == ['id']

    assert module_for_path('/api/production/orders/1/costs/') == 'production'

    for fn in (costing.calc_unit_cost, costing.material_cost, costing.labor_cost,
               costing.total_cost, costing.material_breakdown, costing.cost_summary,
               costing.add_cost_line, costing.delete_cost_line, costing.finalize_order_cost):
        assert callable(fn)


def test_p3_cost_calc_unit_cost():
    from decimal import Decimal

    from production import costing

    assert costing.calc_unit_cost(Decimal('300'), 2) == Decimal('150.00')
    assert costing.calc_unit_cost(Decimal('100'), 3) == Decimal('33.33')
    assert costing.calc_unit_cost(Decimal('0'), 5) is None
    assert costing.calc_unit_cost(Decimal('100'), 0) is None
    assert costing.calc_unit_cost(None, 5) is None
    assert costing.calc_unit_cost(Decimal('100'), -1) is None


def test_plg_urls_resolve():
    from django.urls import resolve

    expected = {
        '/console/api/service-plugins/': 'console_service_plugin_list',
        '/console/api/service-plugins/wechat_pay/': 'console_service_plugin_detail',
        '/console/api/service-plugins/wechat_pay/platform-config/': 'console_service_plugin_platform_config',
        '/console/api/tenants/demo/service-plugins/': 'console_tenant_service_plugins',
        '/console/api/tenants/demo/service-plugins/action/': 'console_tenant_service_plugin_action',
        '/console/api/tenants/demo/service-plugins/config/': 'console_tenant_service_plugin_config',
        '/api/service-plugins/callback/wechat_pay/': 'service_plugin_callback',
        '/api/service-plugins/callback/yspay/': 'service_plugin_callback',
        '/api/service-plugins/callback/ehq_sign/': 'service_plugin_callback',
        '/api/orders/1/pay/sync/': 'order_pay_sync',
        '/api/orders/pay-channels/': 'pay_channels',
        '/api/orders/1/contract/': 'order_contract_detail',
        '/api/orders/1/contract/create/': 'order_contract_create',
        '/api/orders/1/contract/sync/': 'order_contract_sync',
        '/api/orders/1/contract/revoke/': 'order_contract_revoke',
    }
    for path, name in expected.items():
        assert resolve(path).url_name == name, path


def test_plg_domain_contracts():
    from tenants.modules import module_for_path

    from service_plugins import services
    from service_plugins.models import CredentialMode, ServicePlugin, TenantPlugin
    from service_plugins.protocol import PluginAdapter, ServicePluginError, debug_fallback_enabled, get_adapter

    assert set(CredentialMode.values) == {'platform_provider', 'tenant_own'}
    assert set(TenantPlugin.Status.values) == {'applied', 'approved', 'enabled', 'disabled', 'rejected'}
    plugin_fields = {f.name for f in ServicePlugin._meta.get_fields()}
    assert {'code', 'name', 'category', 'credential_modes', 'config_schema',
            'platform_config_schema', 'platform_config', 'sort', 'is_active'} <= plugin_fields
    tp_fields = {f.name for f in TenantPlugin._meta.get_fields()}
    assert {'tenant', 'plugin', 'status', 'credential_mode', 'config',
            'apply_note', 'review_note', 'applied_at', 'approved_at'} <= tp_fields
    assert [c.name for c in TenantPlugin._meta.constraints] == ['uniq_tenant_plugin']

    # 插件层为平台基础能力：路径不参与租户模块开关
    assert module_for_path('/api/service-plugins/callback/wechat_pay/') is None

    # PLG-2~PLG-5 起 wechat_pay/aliyun_sms/aliyun_oss/yspay/ehq_sign 适配器已注册；未注册编码仍返回 None；DEBUG/TESTING 允许调试回退
    wp_adapter = get_adapter('wechat_pay')
    assert wp_adapter is not None and wp_adapter.code == 'wechat_pay'
    sms_adapter = get_adapter('aliyun_sms')
    assert sms_adapter is not None and sms_adapter.code == 'aliyun_sms'
    oss_adapter = get_adapter('aliyun_oss')
    assert oss_adapter is not None and oss_adapter.code == 'aliyun_oss'
    yspay_adapter = get_adapter('yspay')
    assert yspay_adapter is not None and yspay_adapter.code == 'yspay'
    ehq_adapter = get_adapter('ehq_sign')
    assert ehq_adapter is not None and ehq_adapter.code == 'ehq_sign'
    assert get_adapter('not_exist_plugin') is None
    assert debug_fallback_enabled() is True
    assert issubclass(ServicePluginError, Exception)
    for method in ('invoke', 'callback', 'reconcile'):
        assert callable(getattr(PluginAdapter, method))

    for fn in (services.apply_plugin, services.approve_plugin, services.reject_plugin,
               services.set_activation_enabled, services.set_tenant_config, services.set_platform_config,
               services.tenant_config, services.platform_config, services.mask_tenant_config,
               services.mask_platform_config, services.config_ready, services.missing_config_keys,
               services.invoke_plugin, services.dispatch_callback):
        assert callable(fn)


def test_plg2_wechat_pay_contracts():
    from types import SimpleNamespace

    from orders import payment_gateway
    from orders.services import pay_order_if_pending
    from service_plugins import wechatpay
    from service_plugins.adapters import wechat_pay as adapter_module
    from service_plugins.protocol import ServicePluginError, get_adapter

    adapter = get_adapter('wechat_pay')
    assert adapter is not None and adapter.code == 'wechat_pay'

    for fn in (payment_gateway.plugin_enabled, payment_gateway.create_wechat_payment,
               payment_gateway.sync_wechat_payment, payment_gateway.refund_wechat_payment,
               pay_order_if_pending):
        assert callable(fn)
    for fn in (wechatpay.get_partner_core, wechatpay.partner_jsapi_prepay, wechatpay.partner_h5_prepay,
               wechatpay.jsapi_pay_params, wechatpay.partner_query_order, wechatpay.partner_refund,
               wechatpay.verify_callback):
        assert callable(fn)

    # 调试 mock：确定性前缀，不发真实网络请求
    tp = SimpleNamespace(tenant=SimpleNamespace(wx_appid=''))
    created = adapter.invoke(tp, 'create_payment',
                             {'out_trade_no': 'PLG2NO1', 'amount_fen': 3000, 'scene': 'mp'}, {})
    assert created['debug'] is True
    assert created['pay_params']['package'] == 'prepay_id=mock_prepay_PLG2NO1'
    h5 = adapter.invoke(tp, 'create_payment',
                        {'out_trade_no': 'PLG2NO1', 'amount_fen': 3000, 'scene': 'h5'}, {})
    assert h5['h5_url'] == 'https://mock.wxpay.local/h5/PLG2NO1'
    queried = adapter.invoke(tp, 'query_order', {'out_trade_no': 'PLG2NO1', 'amount_fen': 3000}, {})
    assert queried['trade_state'] == 'SUCCESS'
    assert queried['transaction_id'] == 'mock_wxtxn_PLG2NO1'
    assert queried['amount']['total'] == 3000
    refunded = adapter.invoke(tp, 'refund', {'out_trade_no': 'PLG2NO1', 'out_refund_no': 'RFPLG2NO1'}, {})
    assert refunded['refund_id'] == 'mock_refund_RFPLG2NO1'
    try:
        adapter.invoke(tp, 'unknown_action', {}, {})
    except ServicePluginError:
        pass
    else:
        raise AssertionError('未知动作应抛 ServicePluginError')

    assert adapter_module.MOCK_PREPAY_PREFIX == 'mock_prepay_'
    assert adapter_module.MOCK_TXN_PREFIX == 'mock_wxtxn_'
    assert adapter_module.MOCK_REFUND_PREFIX == 'mock_refund_'


def test_plg_router_control_plane():
    from django_project.db_routers import ControlPlaneRouter

    from service_plugins.models import ServicePlugin, TenantPlugin

    router = ControlPlaneRouter()
    assert router.db_for_read(ServicePlugin) == 'control'
    assert router.db_for_write(TenantPlugin) == 'control'
    assert router.allow_migrate('control', 'service_plugins') is True
    assert router.allow_migrate('default', 'service_plugins') is False


def test_plg_config_mask_and_ready():
    from tenants.security import encrypt_secret

    from service_plugins import services
    from service_plugins.models import ServicePlugin, TenantPlugin

    plugin = ServicePlugin(
        code='demo', name='Demo', credential_modes=['platform_provider', 'tenant_own'],
        config_schema={'fields': [
            {'key': 'mch', 'label': '商户号', 'required': True},
            {'key': 'secret', 'label': '密钥', 'secret': True, 'required': True},
        ]},
        platform_config_schema={'fields': [
            {'key': 'pk', 'label': '平台密钥', 'secret': True, 'required': True},
        ]},
    )
    assert plugin.secret_keys == ['secret']
    assert plugin.required_keys == ['mch', 'secret']
    assert plugin.platform_secret_keys == ['pk']

    tp = TenantPlugin(
        plugin=plugin, status=TenantPlugin.Status.APPROVED,
        credential_mode='platform_provider',
        config={'mch': '123', 'secret': encrypt_secret('top-secret')},
    )
    assert services.mask_tenant_config(tp) == {'mch': '123', 'secret': '******'}
    assert services.tenant_config(tp)['secret'] == 'top-secret'
    assert services.config_ready(tp) is False
    assert services.missing_config_keys(tp) == ['platform:pk']

    plugin.platform_config = {'pk': encrypt_secret('platform-key')}
    assert services.platform_config(plugin)['pk'] == 'platform-key'
    assert services.config_ready(tp) is True
    assert services.missing_config_keys(tp) == []

    tp.credential_mode = 'tenant_own'
    assert services.config_ready(tp) is True

    # 密文提交 ****** 保持原值；空串清空
    kept = services._write_config(plugin, dict(tp.config), {'secret': '******'}, None)
    assert kept['secret'] == tp.config['secret']
    cleared = services._write_config(plugin, dict(tp.config), {'secret': ''}, None)
    assert cleared['secret'] == ''


def test_plg3_aliyun_sms_contracts():
    from types import SimpleNamespace

    from notifications import sms_gateway
    from service_plugins import aliyunsms, services
    from service_plugins.adapters import aliyun_sms as adapter_module
    from service_plugins.models import CredentialMode
    from service_plugins.protocol import ServicePluginError, get_adapter

    adapter = get_adapter('aliyun_sms')
    assert adapter is not None and adapter.code == 'aliyun_sms'
    assert adapter_module.MOCK_MSG_PREFIX == 'mock_sms_'
    for fn in (sms_gateway.plugin_enabled, sms_gateway.send_sms, sms_gateway.send_verify_code,
               aliyunsms.send_sms):
        assert callable(fn)

    # 调试 mock：确定性 message_ids，不发真实网络请求；模板/签名回退租户配置
    tp = SimpleNamespace(credential_mode=CredentialMode.PLATFORM_PROVIDER)
    sent = adapter.invoke(tp, 'send', {
        'phones': '13100130001', 'template_code': '', 'params': {'code': '123456'},
    }, {'sign_name': '调试签名', 'template_code': 'SMS_MOCK_TPL'})
    assert sent['debug'] is True
    assert sent['message_ids'] == ['mock_sms_13100130001']

    batch = adapter.invoke(tp, 'send', {
        'phones': ['13100130001', '13100130002'], 'sign_name': '调试签名',
        'template_code': 'SMS_MOCK_TPL', 'params': {'code': '123456'},
    }, {})
    assert batch['message_ids'] == ['mock_sms_13100130001', 'mock_sms_13100130002']

    for bad_payload in (
        {'phones': '', 'sign_name': 'x', 'template_code': 'y'},
        {'phones': '13100130001', 'sign_name': '', 'template_code': 'y'},
        {'phones': '13100130001', 'sign_name': 'x', 'template_code': ''},
    ):
        try:
            adapter.invoke(tp, 'send', bad_payload, {})
        except ServicePluginError:
            pass
        else:
            raise AssertionError('缺参应抛 ServicePluginError')
    try:
        adapter.invoke(tp, 'unknown_action', {}, {})
    except ServicePluginError:
        pass
    else:
        raise AssertionError('未知动作应抛 ServicePluginError')

    # 模式感知必填：modes 字段仅对匹配的凭证模式生效
    fake_plugin = SimpleNamespace(tenant_schema_fields=[
        {'key': 'sign_name', 'required': True},
        {'key': 'template_code', 'required': True},
        {'key': 'access_key_id', 'required': True, 'modes': ['tenant_own']},
        {'key': 'access_key_secret', 'required': True, 'modes': ['tenant_own']},
    ])
    own = SimpleNamespace(credential_mode=CredentialMode.TENANT_OWN, plugin=fake_plugin)
    platform = SimpleNamespace(credential_mode=CredentialMode.PLATFORM_PROVIDER, plugin=fake_plugin)
    assert services._required_tenant_keys(own) == [
        'sign_name', 'template_code', 'access_key_id', 'access_key_secret',
    ]
    assert services._required_tenant_keys(platform) == ['sign_name', 'template_code']


def test_plg4_aliyun_oss_contracts():
    from types import SimpleNamespace

    from django.core.files.uploadedfile import SimpleUploadedFile

    from content import storage_gateway
    from content.models import MediaFile
    from service_plugins import services
    from service_plugins.adapters import aliyun_oss as adapter_module
    from service_plugins.models import CredentialMode
    from service_plugins.protocol import ServicePluginError, get_adapter

    adapter = get_adapter('aliyun_oss')
    assert adapter is not None and adapter.code == 'aliyun_oss'
    assert adapter_module.MOCK_URL_PREFIX == 'https://mock.oss.local/'
    assert adapter_module.MOCK_KEY_MARK == 'mock_oss_'
    assert storage_gateway.PLUGIN_CODE == 'aliyun_oss'
    for fn in (storage_gateway.plugin_enabled, storage_gateway.store_upload):
        assert callable(fn)

    # 调试 mock：确定性对象键，平台共享模式按 tenants/<租户编码>/ 隔离，不发真实网络请求
    tp = SimpleNamespace(credential_mode=CredentialMode.PLATFORM_PROVIDER,
                         tenant=SimpleNamespace(code='local'))
    up = adapter.invoke(tp, 'upload', {'filename': 'a.png', 'content': b'png-bytes'}, {})
    assert up['debug'] is True
    assert up['key'] == 'tenants/local/mock_oss_a.png'
    assert up['url'] == 'https://mock.oss.local/tenants/local/mock_oss_a.png'

    # 租户配置 path_prefix 优先（自动补斜杠）；文件名清洗防路径穿越
    up = adapter.invoke(tp, 'upload',
                        {'filename': '../../evil file.png', 'content': b'x'}, {'path_prefix': 'shop1'})
    assert up['key'] == 'shop1/mock_oss_evil_file.png'

    # 租户自有模式：缺 path_prefix 时无租户前缀
    own_tp = SimpleNamespace(credential_mode=CredentialMode.TENANT_OWN)
    up = adapter.invoke(own_tp, 'upload', {'filename': 'b.jpg', 'content': b'x'}, {})
    assert up['key'] == 'mock_oss_b.jpg'

    for bad_payload in ({}, {'filename': 'a.png'}, {'filename': 'a.png', 'content': b''}):
        try:
            adapter.invoke(tp, 'upload', bad_payload, {})
        except ServicePluginError:
            pass
        else:
            raise AssertionError('缺参应抛 ServicePluginError')
    try:
        adapter.invoke(tp, 'unknown_action', {}, {})
    except ServicePluginError:
        pass
    else:
        raise AssertionError('未知动作应抛 ServicePluginError')

    # 模式感知必填：bucket/endpoint/AK/SK 仅租户自有模式要求
    fake_plugin = SimpleNamespace(tenant_schema_fields=[
        {'key': 'path_prefix', 'required': False},
        {'key': 'access_key_id', 'required': True, 'modes': ['tenant_own']},
        {'key': 'access_key_secret', 'required': True, 'modes': ['tenant_own']},
        {'key': 'bucket', 'required': True, 'modes': ['tenant_own']},
        {'key': 'endpoint', 'required': True, 'modes': ['tenant_own']},
    ])
    own = SimpleNamespace(credential_mode=CredentialMode.TENANT_OWN, plugin=fake_plugin)
    platform = SimpleNamespace(credential_mode=CredentialMode.PLATFORM_PROVIDER, plugin=fake_plugin)
    assert services._required_tenant_keys(own) == [
        'access_key_id', 'access_key_secret', 'bucket', 'endpoint',
    ]
    assert services._required_tenant_keys(platform) == []

    # MediaFile 对外 URL/存储介质归一化：外部存储优先，本地降级
    external = MediaFile(external_url='https://cdn.example.com/a.png')
    assert external.storage == 'oss'
    assert external.url == 'https://cdn.example.com/a.png'
    local = MediaFile()
    assert local.storage == 'local'
    assert local.url == ''

    # 文件类型推断：声明值合法优先，其次按 content_type 前缀
    img = SimpleUploadedFile('x.png', b'x', content_type='image/png')
    assert storage_gateway._guess_file_type(img) == 'image'
    assert storage_gateway._guess_file_type(img, 'video') == 'video'
    blob = SimpleUploadedFile('x.bin', b'x', content_type='application/octet-stream')
    assert storage_gateway._guess_file_type(blob) == 'other'


def test_plg5_yspay_contracts():
    from types import SimpleNamespace

    from orders import payment_gateway
    from orders.models import Payment
    from service_plugins import yspay
    from service_plugins.adapters import yspay as adapter_module
    from service_plugins.protocol import ServicePluginError, get_adapter

    adapter = get_adapter('yspay')
    assert adapter is not None and adapter.code == 'yspay'
    assert adapter_module.MOCK_TRADE_PREFIX == 'mock_yspay_'
    assert adapter_module.MOCK_REFUND_PREFIX == 'mock_refund_YS'
    assert adapter_module.MOCK_H5_PREFIX == 'https://mock.yspay.local/pay/'
    assert payment_gateway.YSPAY_PLUGIN_CODE == 'yspay'
    assert ('yspay', '银盛支付') in Payment.METHOD_CHOICES

    for fn in (payment_gateway.yspay_plugin_enabled, payment_gateway.create_yspay_payment,
               payment_gateway.sync_yspay_payment, payment_gateway.refund_yspay_payment,
               payment_gateway.available_channels):
        assert callable(fn)
    for fn in (yspay.sign_params, yspay.verify_sign, yspay.unified_order,
               yspay.query_order, yspay.refund):
        assert callable(fn)

    # 签名：参数过滤空值 + 字典序拼接 + &key=<secret> 的 MD5 大写
    import hashlib

    signed = yspay.sign_params({'b': '2', 'a': '1', 'empty': ''}, 'secret')
    expected = hashlib.md5('a=1&b=2&key=secret'.encode('utf-8')).hexdigest().upper()
    assert signed == expected
    assert yspay.verify_sign({'a': '1', 'b': '2', 'sign': expected}, 'secret') is True
    assert yspay.verify_sign({'a': '1', 'b': '2', 'sign': 'BAD'}, 'secret') is False

    # 调试 mock：确定性交易号/H5 链接/退款号，不发真实网络请求
    tp = SimpleNamespace(tenant=SimpleNamespace(wx_appid=''))
    created = adapter.invoke(tp, 'create_payment',
                             {'out_trade_no': 'PLG5NO1', 'amount_fen': 5000, 'scene': 'mp'}, {})
    assert created['debug'] is True
    assert created['trade_no'] == 'mock_yspay_PLG5NO1'
    assert created['pay_params']['package'] == 'prepay_id=mock_yspay_PLG5NO1'
    h5 = adapter.invoke(tp, 'create_payment',
                        {'out_trade_no': 'PLG5NO1', 'amount_fen': 5000, 'scene': 'h5'}, {})
    assert h5['redirect_url'] == 'https://mock.yspay.local/pay/PLG5NO1'
    queried = adapter.invoke(tp, 'query_order', {'out_trade_no': 'PLG5NO1', 'amount_fen': 5000}, {})
    assert queried['trade_status'] == 'SUCCESS'
    assert queried['trade_no'] == 'mock_yspay_PLG5NO1'
    assert queried['amount_fen'] == 5000
    refunded = adapter.invoke(tp, 'refund', {'out_trade_no': 'PLG5NO1', 'out_refund_no': 'YSPLG5NO1'}, {})
    assert refunded['refund_no'] == 'mock_refund_YSYSPLG5NO1'
    assert refunded['status'] == 'SUCCESS'

    for bad_payload in ({}, {'out_trade_no': 'X'}, {'out_trade_no': 'X', 'amount_fen': 0}):
        try:
            adapter.invoke(tp, 'create_payment', bad_payload, {})
        except ServicePluginError:
            pass
        else:
            raise AssertionError('缺参应抛 ServicePluginError')
    try:
        adapter.invoke(tp, 'unknown_action', {}, {})
    except ServicePluginError:
        pass
    else:
        raise AssertionError('未知动作应抛 ServicePluginError')

    # 通道列表：微信恒定可用，银盛按插件开关（无租户上下文按未开通）
    channels = {c['code']: c['enabled'] for c in payment_gateway.available_channels(None)}
    assert channels == {'wechat': True, 'yspay': False}


def test_plg5_ehq_contracts():
    from types import SimpleNamespace

    from orders import contract_gateway
    from orders.models import OrderContract
    from service_plugins import ehqsign
    from service_plugins.adapters import ehq_sign as adapter_module
    from service_plugins.protocol import ServicePluginError, get_adapter

    adapter = get_adapter('ehq_sign')
    assert adapter is not None and adapter.code == 'ehq_sign'
    assert adapter_module.MOCK_CONTRACT_PREFIX == 'mock_ehq_'
    assert adapter_module.MOCK_SIGN_URL_PREFIX == 'https://mock.ehqsign.local/sign/'
    assert contract_gateway.PLUGIN_CODE == 'ehq_sign'
    assert contract_gateway.ACTIVE_STATUSES == ('created', 'signing', 'signed')
    assert {v for v, _ in OrderContract.STATUS_CHOICES} == {
        'created', 'signing', 'signed', 'revoked', 'failed',
    }

    for fn in (contract_gateway.ehq_plugin_enabled, contract_gateway.latest_contract,
               contract_gateway.create_order_contract, contract_gateway.sync_order_contract,
               contract_gateway.revoke_order_contract):
        assert callable(fn)
    for fn in (ehqsign.sign_params, ehqsign.verify_sign, ehqsign.get_access_token,
               ehqsign.create_contract, ehqsign.query_contract, ehqsign.revoke_contract):
        assert callable(fn)

    # 调试 mock：确定性合同号/签署链接，不发真实网络请求
    tp = SimpleNamespace(tenant=SimpleNamespace(wx_appid=''))
    created = adapter.invoke(tp, 'create_contract', {
        'order_no': 'PLG5NO1', 'title': '测试合同',
        'signer_name': '张三', 'signer_phone': '13800000000',
    }, {})
    assert created['debug'] is True
    assert created['contract_no'] == 'mock_ehq_PLG5NO1'
    assert created['sign_url'] == 'https://mock.ehqsign.local/sign/mock_ehq_PLG5NO1'
    assert created['status'] == 'signing'
    queried = adapter.invoke(tp, 'query_contract', {'contract_no': 'mock_ehq_PLG5NO1'}, {})
    assert queried['status'] == 'signing'
    revoked = adapter.invoke(tp, 'revoke_contract', {'contract_no': 'mock_ehq_PLG5NO1'}, {})
    assert revoked['status'] == 'revoked'

    for bad_payload in ({}, {'order_no': 'X'}, {'order_no': 'X', 'title': 'T'},
                        {'order_no': 'X', 'title': 'T', 'signer_name': 'N'}):
        try:
            adapter.invoke(tp, 'create_contract', bad_payload, {})
        except ServicePluginError:
            pass
        else:
            raise AssertionError('缺参应抛 ServicePluginError')
    try:
        adapter.invoke(tp, 'unknown_action', {}, {})
    except ServicePluginError:
        pass
    else:
        raise AssertionError('未知动作应抛 ServicePluginError')

    # 无租户上下文：网关按未开通处理
    assert contract_gateway.ehq_plugin_enabled(None) is False


# ============================================================
# Phase 4 渠道扩展（P4-1 渠道 listing 底座与 MallListing）
# ============================================================

def test_p4_listing_urls_resolve():
    from django.urls import resolve

    expected = {
        '/api/products/1/listing/': 'product_listing_update',
        '/api/products/1/listing/on-sale/': 'product_listing_on_sale',
        '/api/products/1/listing/off-sale/': 'product_listing_off_sale',
    }
    for path, name in expected.items():
        assert resolve(path).url_name == name, path


def test_p4_listing_domain_contracts():
    from listings.models import MallListing

    assert {c for c, _ in MallListing.STATUS_CHOICES} == {'on_sale', 'off_sale'}
    fields = {f.name for f in MallListing._meta.get_fields()}
    assert {'product', 'status', 'is_featured', 'sort_order', 'merchant',
            'on_sale_at', 'off_sale_at'} <= fields
    assert MallListing._meta.get_field('product').one_to_one is True


def test_p4_listing_serializer_keys():
    from products.serializers import ProductCreateSerializer, ProductSerializer

    fields = ProductSerializer().fields
    assert 'listing_status' in fields
    assert 'is_featured' in fields
    assert 'is_featured' in ProductCreateSerializer().fields


def test_p4_product_is_featured_removed_from_model():
    from products.models import Product

    assert 'is_featured' not in {f.name for f in Product._meta.get_fields()}


# ============================================================
# Phase 4 渠道扩展（P4-2 入驻商档案与商品归属，D8）
# ============================================================

def test_p4_merchant_urls_resolve():
    from django.urls import resolve

    expected = {
        '/api/merchants/': 'merchant_list',
        '/api/merchants/create/': 'merchant_create',
        '/api/merchants/assign-products/': 'merchant_assign_products',
        '/api/merchants/1/': 'merchant_detail',
        '/api/merchants/1/update/': 'merchant_update',
        '/api/merchants/1/delete/': 'merchant_delete',
        '/api/merchants/1/approve/': 'merchant_approve',
        '/api/merchants/1/reject/': 'merchant_reject',
        '/api/merchants/1/suspend/': 'merchant_suspend',
        '/api/merchants/1/resume/': 'merchant_resume',
    }
    for path, name in expected.items():
        assert resolve(path).url_name == name, path


def test_p4_merchant_domain_contracts():
    from merchants.models import Merchant

    assert {c for c, _ in Merchant.STATUS_CHOICES} == {'pending', 'approved', 'suspended', 'rejected'}
    fields = {f.name for f in Merchant._meta.get_fields()}
    assert {'code', 'name', 'logo', 'description', 'contact_name', 'phone',
            'business_license', 'license_number', 'status', 'commission_rate',
            'owner', 'approved_at', 'approved_by', 'review_comment'} <= fields
    assert Merchant._meta.get_field('code').unique is True
    assert Merchant._meta.get_field('logo').remote_field.on_delete.__name__ == 'SET_NULL'


def test_p4_merchant_services_contract():
    from merchants.services import (
        MerchantError,
        approve_merchant,
        assign_listing_merchant,
        create_merchant,
        reject_merchant,
        resume_merchant,
        suspend_merchant,
        update_merchant,
    )

    for func in (create_merchant, update_merchant, approve_merchant, reject_merchant,
                 suspend_merchant, resume_merchant, assign_listing_merchant):
        assert callable(func)
    assert issubclass(MerchantError, Exception)


def test_p4_merchant_serializer_keys():
    from merchants.serializers import MerchantDetailSerializer, MerchantListSerializer

    detail_fields = MerchantDetailSerializer().fields
    assert {'code', 'name', 'logo_id', 'business_license_id', 'status',
            'status_display', 'commission_rate', 'review_comment'} <= set(detail_fields)
    assert MerchantDetailSerializer().fields['code'].read_only is True
    list_fields = MerchantListSerializer().fields
    assert {'id', 'code', 'name', 'status', 'contact_name', 'phone',
            'commission_rate', 'logo_url'} <= set(list_fields)


def test_p4_product_merchant_field_removed_from_model():
    from listings.models import MallListing
    from products.models import Product

    assert 'merchant' not in {f.name for f in Product._meta.get_fields()}
    listing_merchant = MallListing._meta.get_field('merchant')
    assert listing_merchant.remote_field.model.__name__ == 'Merchant'
    assert listing_merchant.remote_field.on_delete.__name__ == 'SET_NULL'


def test_p4_merchant_category_legacy_removed():
    import merchants.models as merchants_models

    assert not hasattr(merchants_models, 'MerchantCategory')
    assert not hasattr(merchants_models, 'MerchantApplication')
    assert not hasattr(merchants_models, 'MerchantEmployee')


# ============================================================
# Phase 4 渠道扩展（P4-3 订单自动拆单，D8）
# ============================================================

def test_p4_split_order_model_contracts():
    from orders.models import Order

    field = Order._meta.get_field('parent_order')
    assert field.remote_field.model.__name__ == 'Order'
    assert field.remote_field.on_delete.__name__ == 'CASCADE'
    assert field.null is True
    assert field.remote_field.related_name == 'sub_orders'


def test_p4_split_order_services_contract():
    from orders.services import (
        _allocate_discount,
        _group_items_by_merchant,
        _sync_parent_status,
        fulfillment_orders,
    )

    for func in (fulfillment_orders, _group_items_by_merchant, _allocate_discount,
                 _sync_parent_status):
        assert callable(func)


def test_p4_split_order_serializer_keys():
    from orders.serializers import OrderDetailSerializer, OrderListSerializer

    detail_fields = set(OrderDetailSerializer().fields)
    assert {'sub_orders', 'parent_order_id'} <= detail_fields
    list_fields = set(OrderListSerializer().fields)
    assert {'parent_order_id', 'is_sub_order', 'sub_orders_count'} <= list_fields


def test_p4_split_order_migration_exists():
    from pathlib import Path

    mig = Path(__file__).resolve().parents[2] / 'orders' / 'migrations' / '0015_order_parent_order.py'
    assert mig.exists()


# ============================================================
# Phase 4 渠道扩展（P4-4 类目抽佣与结算单，D8）
# ============================================================

def test_p4_settlement_urls_resolve():
    from django.urls import resolve

    expected = {
        '/api/settlement/commission-rules/': 'commission_rule_list',
        '/api/settlement/commission-rules/1/': 'commission_rule_detail',
        '/api/settlement/settlements/': 'settlement_list',
        '/api/settlement/settlements/generate/': 'settlement_generate',
        '/api/settlement/settlements/1/': 'settlement_detail',
        '/api/settlement/settlements/1/confirm/': 'settlement_confirm',
        '/api/settlement/settlements/1/pay/': 'settlement_pay',
        '/api/settlement/transactions/': 'settlement_entry_list',
    }
    for path, name in expected.items():
        assert resolve(path).url_name == name, path


def test_p4_settlement_domain_contracts():
    from tenants.modules import module_for_path

    from settlement.models import CommissionRule, Settlement, SettlementEntry

    assert set(Settlement.STATUS_CHOICES) == {
        ('pending', '待确认'), ('confirmed', '已确认'), ('paid', '已打款')}
    assert set(SettlementEntry.TYPE_CHOICES) == {('sale', '销售'), ('refund', '退款冲销')}

    rule_fields = {f.name for f in CommissionRule._meta.get_fields()}
    assert {'name', 'category', 'rate', 'is_active'} <= rule_fields
    assert CommissionRule._meta.get_field('category').null is True

    st_fields = {f.name for f in Settlement._meta.get_fields()}
    assert {'number', 'merchant', 'period_start', 'period_end', 'total_sales',
            'platform_commission', 'refund_amount', 'settlement_amount',
            'status', 'confirmed_at', 'paid_at', 'created_by', 'notes'} <= st_fields
    assert Settlement._meta.get_field('number').unique is True
    assert ('merchant', 'period_start', 'period_end') in [
        tuple(u) for u in Settlement._meta.unique_together]

    entry_fields = {f.name for f in SettlementEntry._meta.get_fields()}
    assert {'merchant', 'order', 'order_number', 'type', 'amount', 'commission',
            'rate_snapshot', 'description', 'settlement'} <= entry_fields
    assert [c.name for c in SettlementEntry._meta.constraints] == ['uniq_settlement_entry_order_type']
    assert SettlementEntry._meta.get_field('order').remote_field.related_name == 'settlement_entries'

    assert module_for_path('/api/settlement/settlements/') == 'finance'
    assert module_for_path('/api/settlement/commission-rules/') == 'finance'


def test_p4_settlement_services_contract():
    from settlement.services import (
        SettlementError,
        compute_order_commission,
        confirm_settlement,
        generate_settlement,
        pay_settlement,
        record_refund_entries,
        record_sale_entries,
        resolve_rate,
    )

    for fn in (resolve_rate, compute_order_commission, record_sale_entries,
               record_refund_entries, generate_settlement, confirm_settlement,
               pay_settlement):
        assert callable(fn)
    assert issubclass(SettlementError, Exception)


def test_p4_settlement_serializer_keys():
    from settlement.serializers import (
        CommissionRuleSerializer,
        SettlementDetailSerializer,
        SettlementEntrySerializer,
        SettlementListSerializer,
    )

    assert {'id', 'name', 'category', 'category_name', 'rate', 'is_active'} <= \
        set(CommissionRuleSerializer().fields)
    assert {'id', 'number', 'merchant', 'merchant_name', 'period_start', 'period_end',
            'total_sales', 'platform_commission', 'refund_amount', 'settlement_amount',
            'status', 'entries', 'created_by_name'} <= set(SettlementDetailSerializer().fields)
    assert {'id', 'number', 'merchant_name', 'settlement_amount', 'status'} <= \
        set(SettlementListSerializer().fields)
    assert {'id', 'merchant_name', 'order_number', 'type', 'amount', 'commission',
            'rate_snapshot', 'settlement_number'} <= set(SettlementEntrySerializer().fields)


def test_p4_settlement_number_rule_seed():
    from pathlib import Path

    mig = Path(__file__).resolve().parents[2] / 'core' / 'migrations' / '0009_seed_settlement_number_rule.py'
    assert mig.exists()


def test_p4_order_ledger_hook_contract():
    from orders.services import transition_order
    from orders import services as orders_services

    assert callable(transition_order)
    assert callable(orders_services._record_settlement_entries)


# ============================================================
# Phase 4 渠道扩展（P4-5 入驻商后台，D8）
# ============================================================

def test_p4_merchant_console_urls_resolve():
    from django.urls import resolve

    expected = {
        '/api/merchant/products/': 'merchant_console_products',
        '/api/merchant/products/1/shelf/': 'merchant_console_product_shelf',
        '/api/merchant/orders/': 'merchant_console_orders',
        '/api/merchant/orders/1/confirm/': 'merchant_console_order_confirm',
        '/api/merchant/orders/1/ship/': 'merchant_console_order_ship',
        '/api/merchant/settlements/': 'merchant_console_settlements',
        '/api/merchant/settlements/1/': 'merchant_console_settlement_detail',
        '/api/merchants/1/account/': 'merchant_account',
    }
    for path, name in expected.items():
        assert resolve(path).url_name == name, path


def test_p4_merchant_console_services_contract():
    from merchants.services import bind_merchant_account
    from merchants import console_views
    from orders import views as orders_views

    assert callable(bind_merchant_account)
    assert callable(console_views.my_product_shelf)
    assert callable(orders_views._can_read_order)
    assert callable(orders_views._can_operate_order)


def test_p4_merchant_console_serializer_keys():
    from merchants.serializers import MerchantAccountSerializer, MerchantDetailSerializer

    assert set(MerchantAccountSerializer().fields) == {'username', 'password'}
    assert 'owner_username' in set(MerchantDetailSerializer().fields)
    assert set(MerchantDetailSerializer().fields) >= {'owner', 'owner_username', 'commission_rate'}


def test_p4_merchant_console_menu_seed():
    from pathlib import Path

    mig = Path(__file__).resolve().parents[2] / 'roles' / 'migrations' / '0009_p4_merchant_console_menu_seed.py'
    assert mig.exists()


def test_p4_douyin_urls_resolve():
    from django.urls import resolve

    expected = {
        '/api/media/douyin/listings/': 'media_douyin_listings',
        '/api/media/douyin/listings/1/sync/': 'media_douyin_sync',
        '/api/media/douyin/listings/1/on-sale/': 'media_douyin_on_sale',
        '/api/media/douyin/listings/1/off-sale/': 'media_douyin_off_sale',
    }
    for path, name in expected.items():
        assert resolve(path).url_name == name, path


def test_p4_douyin_domain_contracts():
    from tenants.modules import module_for_path

    from listings import douyin
    from listings.models import DouyinListing
    from service_plugins.models import ServicePlugin
    from service_plugins.protocol import get_adapter

    fields = {f.name for f in DouyinListing._meta.get_fields()}
    assert {'product', 'status', 'external_id', 'external_status',
            'last_synced_at', 'sync_message', 'created_at', 'updated_at'} <= fields
    assert DouyinListing._meta.ordering == ['-created_at']

    adapter = get_adapter('douyin')
    assert adapter is not None and adapter.code == 'douyin'
    assert 'channel' in dict(ServicePlugin.Category.choices)

    # 渠道类插件路径参与 media 模块开关
    assert module_for_path('/api/media/douyin/listings/') == 'media'

    assert callable(douyin.plugin_enabled)
    assert callable(douyin.build_push_payload)
    assert callable(douyin.sync_douyin_listing)
    assert callable(douyin.set_douyin_shelf)
    assert issubclass(douyin.DouyinError, Exception)


def test_p4_douyin_serializer_keys():
    from listings.serializers import DouyinListingSerializer

    assert set(DouyinListingSerializer().fields) == {
        'id', 'product_id', 'product_title', 'price_min', 'image_url',
        'status', 'external_id', 'external_status',
        'last_synced_at', 'sync_message', 'created_at', 'updated_at',
    }


def test_p4_douyin_migration_and_seed_exist():
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    for rel in (
        'listings/migrations/0004_douyin_listing.py',
        'service_plugins/migrations/0005_douyin_plugin.py',
        'roles/migrations/0010_p4_media_douyin_menu_seed.py',
    ):
        assert (root / rel).exists(), rel
