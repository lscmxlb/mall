"""Phase 1 冒烟测试：不依赖数据库，验证 SKU 粒度/库存流水/订单渠道化的关键约定未被破坏。"""


def test_number_rule_contract():
    from core.models import NumberRule
    from core.services import next_number

    fields = {f.name for f in NumberRule._meta.get_fields()}
    assert {'biz_type', 'name', 'prefix', 'date_pattern', 'seq_length', 'seq', 'is_active'} <= fields
    assert callable(next_number)


def test_sku_granularity_contract():
    from products.models import Product, Sku
    from products.services import ensure_default_sku

    assert {code for code, _ in Product.MATERIAL_TYPE_CHOICES} == {'raw', 'semi', 'finished'}
    product_fields = {f.name for f in Product._meta.get_fields()}
    assert 'price' not in product_fields and 'stock' not in product_fields
    sku_fields = {f.name for f in Sku._meta.get_fields()}
    assert {'code', 'price', 'cost', 'specs', 'is_active'} <= sku_fields
    assert callable(ensure_default_sku)


def test_stock_movement_biz_types():
    from warehouse.models import StockMovement

    codes = {code for code, _ in StockMovement.BIZ_TYPE_CHOICES}
    assert codes == {
        'opening', 'purchase_in', 'sale_lock', 'sale_unlock', 'sale_out',
        'refund_in', 'adjust', 'transfer_in', 'transfer_out',
        'produce_issue', 'produce_in',
        # M2 库存单据新增业务类型
        'supplier_return_out', 'other_in', 'other_out',
        'inventory_gain', 'inventory_loss', 'reverse',
        # M4 项目领料新增业务类型
        'project_issue',
    }


def test_order_status_transitions():
    from orders.services import STATUS_TRANSITIONS

    assert STATUS_TRANSITIONS['pending'] == {'confirmed', 'cancelled'}
    assert STATUS_TRANSITIONS['confirmed'] == {'shipped', 'delivered', 'refunded'}
    assert STATUS_TRANSITIONS['shipped'] == {'delivered'}
    assert STATUS_TRANSITIONS['delivered'] == {'refunded'}
    assert 'cancelled' not in STATUS_TRANSITIONS and 'refunded' not in STATUS_TRANSITIONS


def test_order_channel_contract():
    from orders.models import Channel, MallOrder, Order, OrderItem

    for model in (Channel, MallOrder, Order, OrderItem):
        fields = {f.name for f in model._meta.get_fields()}
        assert fields, model.__name__
    assert 'channel' in {f.name for f in Order._meta.get_fields()}
    assert {'product', 'sku', 'sku_code', 'specs_snapshot'} <= {f.name for f in OrderItem._meta.get_fields()}
    assert {'receiver_name', 'receiver_phone', 'province', 'city', 'district', 'detail'} <= {
        f.name for f in MallOrder._meta.get_fields()
    }


def test_phase1_urls_resolve():
    from django.urls import resolve

    expected = {
        '/api/products/create/': 'product_create',
        '/api/products/1/skus/save/': 'sku_save',
        '/api/orders/create/': 'order_create',
        '/api/orders/preview/': 'order_preview',
        '/api/orders/channels/': 'channel_list',
        '/api/orders/1/pay/': 'order_pay',
        '/api/orders/1/transition/': 'order_transition',
        '/api/orders/inventory-logs/': 'inventory_log_list',
        '/api/cart/add/': 'cart_add',
        '/api/warehouse/goods/adjust/': 'warehouse_goods_adjust',
    }
    for path, name in expected.items():
        assert resolve(path).url_name == name, path


def test_tenant_routing_disabled_under_tests():
    from django.conf import settings

    assert settings.TESTING is True
    assert settings.TENANT_ROUTING_ENABLED is False
