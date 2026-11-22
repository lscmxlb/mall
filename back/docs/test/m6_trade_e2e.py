#!/usr/bin/env python
"""M6 大宗交易验收（T1–T6）：菜单/权限/编号 + T5 报表 + T6 地磅模拟联调。

在 **副本库** 上以 APIClient（Token 认证，走真实 URL/序列化/权限）与少量
服务调用执行，覆盖：

  1 菜单 7000 段（含 7110 经营报表 / 7120 价格补差 / 7121 按钮）与权限键
  2 编号规则 TC/TD/TO/WT/QC/TS/FS/AU/PA
  3 T6 健康检查：适配器注册、设备接入、模拟队列统计
  4 T6 三条模拟入口：poll 两段过磅、callback 按车牌、manual 补录
  5 T5 采样窗口 / 长协自动月度计划 / 执行摘要 / 五类经营报表 / 补差列表
  6 普通用户 403
  7 终清理（前缀 M6ACC-）与取号还原

运行（不要直接对开发库执行）：
    bash back/docs/test/m6_trade_e2e.sh

退出码 0 = 全部通过。安全约定：所有数据带 ``M6ACC-`` / ``m6acc_`` 前缀，
运行前后自清理并还原取号序列；密码不落盘。
"""
import os
import sys
from datetime import date
from decimal import Decimal

import django

BACK_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, BACK_DIR)
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'django_project.settings')
django.setup()

from django.conf import settings  # noqa: E402
from django.contrib.auth import get_user_model  # noqa: E402
from django.utils import timezone  # noqa: E402
from rest_framework.authtoken.models import Token  # noqa: E402
from rest_framework.test import APIClient  # noqa: E402

PREFIX = 'M6ACC-'
USER_PREFIX = 'm6acc_'
TODAY = timezone.localdate()
PASS = 0
FAIL = 0
FAILS = []

User = get_user_model()

SEQ_BIZ = [
    'trade_contract', 'trade_delivery', 'trade_transport', 'weigh_ticket',
    'trade_quality', 'trade_settlement', 'trade_freight', 'trade_auction',
    'trade_adjustment',
]


def check(name, cond, detail=''):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f'  [PASS] {name} = {detail}')
    else:
        FAIL += 1
        FAILS.append(name)
        print(f'  [FAIL] {name}: {detail}')


def eq(name, expected, actual):
    check(name, expected == actual, f'期望 {expected}，实际 {actual}')


def num_eq(name, expected, actual):
    """数值断言：兼容服务层 Decimal 与 JSON 序列化后的 float/字符串。"""
    try:
        ok = (Decimal(str(actual)).quantize(Decimal('0.0001'))
              == Decimal(str(expected)).quantize(Decimal('0.0001')))
    except Exception:
        ok = False
    check(name, ok, f'期望 {expected}，实际 {actual}')


def body(resp):
    try:
        return resp.json()
    except Exception:
        return {}


def api(token):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')
    client.defaults['HTTP_HOST'] = 'localhost'
    return client


def call(name, client, method, url, data=None, expect=None):
    kwargs = {}
    if data is not None:
        kwargs['data'] = data
        kwargs['format'] = 'json'
    resp = getattr(client, method)(url, **kwargs)
    ok = resp.status_code == expect if expect else 200 <= resp.status_code < 300
    if not ok:
        check(name, False, f'HTTP {resp.status_code} {body(resp)}')
    else:
        check(name, True, f'HTTP {resp.status_code}')
    return resp


def seq_snapshot():
    from core.models import NumberRule

    return {
        r.biz_type: r.seq
        for r in NumberRule.objects.filter(biz_type__in=SEQ_BIZ)
    }


def seq_restore(snapshot):
    from core.models import NumberRule

    for biz, seq in snapshot.items():
        NumberRule.objects.filter(biz_type=biz).update(seq=seq)


def cleanup():
    """按前缀清理本脚本数据；可重复执行。返回统计串。"""
    from partners.models import BusinessPartner
    from products.models import Product, Sku
    from trade.models import (
        DeliveryOrder, DeliveryPlan, Driver, TradeContract, TransportOrder,
        Vehicle, WeighTicket, WeighbridgeDevice,
    )
    from warehouse.models import Warehouse

    stats = {}
    contracts = TradeContract.objects.filter(partner__name__startswith=PREFIX)
    order_qs = DeliveryOrder.objects.filter(contract__in=contracts)
    stats['weigh_ticket'] = WeighTicket.objects.filter(
        delivery_order__in=order_qs,
    ).delete()[0]
    stats['transport'] = TransportOrder.objects.filter(
        delivery_order__in=order_qs,
    ).delete()[0]
    stats['delivery'] = order_qs.delete()[0]
    stats['plan'] = DeliveryPlan.objects.filter(contract__in=contracts).delete()[0]
    stats['contract'] = contracts.delete()[0]
    stats['device'] = WeighbridgeDevice.objects.filter(
        code__startswith='M6ACC').delete()[0]
    stats['vehicle'] = Vehicle.objects.filter(plate_no__startswith='M6ACC').delete()[0]
    stats['driver'] = Driver.objects.filter(name__startswith=PREFIX).delete()[0]
    partner_qs = BusinessPartner.objects.filter(name__startswith=PREFIX)
    stats['partner'] = partner_qs.delete()[0]
    product_qs = Product.objects.filter(slug__startswith='m6acc')
    stats['sku'] = Sku.objects.filter(product__in=product_qs).delete()[0]
    stats['product'] = product_qs.delete()[0]
    stats['warehouse'] = Warehouse.objects.filter(
        code__startswith='M6ACC').delete()[0]
    return ' '.join(f'{k}={v}' for k, v in stats.items())


def flatten_menus(items, out):
    for node in items:
        out.append(node)
        flatten_menus(node.get('children') or [], out)


def main():
    print(f'== M6 验收开始 db={settings.DATABASES["default"]["NAME"]} ==')
    print('== 0. 预清理 ==')
    print('  ' + cleanup())
    seq_before = seq_snapshot()
    check('取号快照', len(seq_before) >= 9, f'{len(seq_before)} 条')

    from accounting.services import ensure_year_periods
    from common_doc.doc_status import DocStatus
    from common_doc.models import Currency, UOM
    from partners.models import BusinessPartner
    from products.models import Product
    from products.services import ensure_default_sku
    from roles.models import Menu, Role, RoleMenu
    from trade import services
    from trade.models import TradeContract, WeighbridgeDevice
    from trade.simulators import simulator
    from warehouse.models import Warehouse

    simulator.clear()
    ensure_year_periods(TODAY.year)

    admin = User.objects.filter(is_superuser=True).order_by('id').first()
    if admin is None:
        admin = User.objects.create_superuser(
            f'{USER_PREFIX}admin', 'm6acc@test.com', None)
    admin_token, _ = Token.objects.get_or_create(user=admin)
    plain, _ = User.objects.get_or_create(
        username=f'{USER_PREFIX}plain', defaults={'email': 'm6acc_plain@test.com'})
    plain.set_unusable_password()
    plain.save(update_fields=['password'])
    plain_token, _ = Token.objects.get_or_create(user=plain)
    client = api(admin_token)
    plain_client = api(plain_token)

    # ------------------------------------------------------------ 菜单/权限
    print('== 1. 菜单 / 权限键 / 编号 ==')
    menus = {m.id: m for m in Menu.objects.filter(
        id__in=[7000, 7110, 7120, 7121])}
    eq('经营报表菜单路由', '/trade/reports', getattr(menus.get(7110), 'route_path', ''))
    eq('经营报表权限', 'trade:report:view',
       getattr(menus.get(7110), 'permission_key', ''))
    eq('价格补差菜单路由', '/trade/adjustments',
       getattr(menus.get(7120), 'route_path', ''))
    eq('价格补差权限', 'trade:adjustment:view',
       getattr(menus.get(7120), 'permission_key', ''))
    eq('补差按钮权限', 'trade:adjustment:manage',
       getattr(menus.get(7121), 'permission_key', ''))
    eq('补差按钮父菜单', 7120, getattr(menus.get(7121), 'parent_id', None))
    role = Role.objects.filter(id=1).first()
    if role is not None:
        granted = set(RoleMenu.objects.filter(
            role=role, menu_id__in=[7110, 7120, 7121],
        ).values_list('menu_id', flat=True))
        eq('租户超管菜单授权', {7110, 7120, 7121}, granted)
    else:
        print('  [SKIP] 无 Role#1，跳过角色菜单授权断言')

    mine = call('我的菜单树', client, 'get', '/api/roles/menus/mine/', expect=200)
    nodes = []
    flatten_menus(body(mine).get('results') or [], nodes)
    routes = {n.get('route_path') for n in nodes}
    for route in ('/trade/contracts', '/trade/settlements', '/trade/adjustments',
                  '/trade/reports', '/trade/auctions', '/trade/weigh'):
        check(f'菜单可达 {route}', route in routes, f'{len(routes)} 条路由')

    from core.models import NumberRule

    rules = {r.biz_type: r for r in NumberRule.objects.filter(biz_type__in=SEQ_BIZ)}
    for biz, prefix in (
        ('trade_contract', 'TC'), ('trade_delivery', 'TD'),
        ('trade_transport', 'TO'), ('weigh_ticket', 'WT'),
        ('trade_quality', 'QC'), ('trade_settlement', 'TS'),
        ('trade_freight', 'FS'), ('trade_auction', 'AU'),
        ('trade_adjustment', 'PA'),
    ):
        eq(f'编号规则 {biz}', prefix, getattr(rules.get(biz), 'prefix', ''))

    # ------------------------------------------------------------ 基础资料
    print('== 2. 验收基础资料 ==')
    cny = Currency.objects.get(code='CNY')
    kg = UOM.objects.get(symbol='kg')
    customer = BusinessPartner.objects.create(
        name=PREFIX + '客户', type=BusinessPartner.Type.CUSTOMER, credit_days=30,
    )
    carrier = BusinessPartner.objects.create(
        name=PREFIX + '承运商', type=BusinessPartner.Type.SUPPLIER,
    )
    product = Product.objects.create(
        title=PREFIX + '动力煤', slug='m6acc-coal', content='',
        status='published', uom=kg,
    )
    sku = ensure_default_sku(product, price='500.00')
    warehouse = Warehouse.objects.create(
        name=PREFIX + '一号库', code='M6ACC-WH1', type='self', contact='验收',
        phone='13800000000', province='河北', city='唐山', district='曹妃甸',
        address='港口区 1 号',
    )
    from trade.models import Driver, Vehicle

    vehicle = Vehicle.objects.create(
        carrier=carrier, plate_no='M6ACC-A1', max_load=Decimal('50'),
    )
    driver = Driver.objects.create(
        carrier=carrier, name=PREFIX + '司机', phone='13900000000',
    )

    spot = services.create_contract(
        partner=customer, contract_type='spot', sign_date=TODAY, currency=cny,
        uom=kg,
        lines=[{'sku': sku, 'qty': Decimal('500'), 'uom': kg,
                'fixed_price': Decimal('500')}],
        operator=admin,
    )
    spot.sampling_basis = 'natural'
    spot.save(update_fields=['sampling_basis'])
    services.submit_contract(spot, operator=admin)
    spot.refresh_from_db()
    check('现货合同生效', spot.status in ('active', 'executing'), spot.status)

    long_term = services.create_contract(
        partner=customer, contract_type='long_term', sign_date=TODAY,
        valid_from=date(2027, 1, 1), valid_to=date(2027, 6, 30),
        currency=cny, uom=kg,
        lines=[{'sku': sku, 'qty': Decimal('1200'), 'uom': kg,
                'fixed_price': Decimal('500')}],
        operator=admin,
    )
    long_term.sampling_basis = 'natural'
    long_term.save(update_fields=['sampling_basis'])
    services.submit_contract(long_term, operator=admin)
    long_term.refresh_from_db()
    check('长协合同生效', long_term.status in ('active', 'executing'), long_term.status)

    # ------------------------------------------------------------ 设备健康
    print('== 3. T6 地磅健康检查 ==')
    health = call('健康检查', client, 'get', '/api/trade/weighbridge/health/',
                  expect=200)
    payload = body(health)
    eq('健康状态', 'ok', payload.get('status'))
    check('适配器已注册 simulator', 'simulator' in (payload.get('adapters') or []),
          payload.get('adapters'))
    eq('模拟入口已启用', True, payload.get('simulator_enabled'))
    eq('模拟队列适配器', 'simulator', (payload.get('simulator') or {}).get('adapter'))

    device = call('注册模拟地磅', client, 'post', '/api/trade/weigh-devices/', {
        'code': 'M6ACC-WB01', 'name': PREFIX + '模拟地磅', 'protocol': 'http',
        'adapter_code': 'simulator', 'warehouse_id': warehouse.pk,
    }, expect=201)
    eq('设备适配器', 'simulator', body(device).get('adapter_code'))
    health = call('健康检查含设备', client, 'get',
                  '/api/trade/weighbridge/health/', expect=200)
    row = next((d for d in body(health).get('devices') or []
                if d['code'] == 'M6ACC-WB01'), {})
    eq('设备适配器可用', True, row.get('adapter_available'))
    eq('设备队列为空', 0, row.get('queued'))

    # ------------------------------------------------------------ 三条入口
    print('== 4. T6 模拟联调：poll / callback / manual ==')
    order1 = services.create_delivery_order(
        spot, sku=sku, warehouse=warehouse, planned_qty=Decimal('100'),
        operator=admin,
    )
    first = call('poll 毛重进场', client, 'post',
                 '/api/trade/weighbridge/simulate/', {
                     'device_code': 'M6ACC-WB01', 'mode': 'poll',
                     'delivery_order_id': order1.pk, 'gross_weight': '1000',
                 }, expect=201)
    eq('poll 磅单状态', 'weighed_in',
       (body(first).get('ticket') or {}).get('status'))
    second = call('poll 皮重出场', client, 'post',
                  '/api/trade/weighbridge/simulate/', {
                      'device_code': 'M6ACC-WB01', 'mode': 'poll',
                      'delivery_order_id': order1.pk, 'tare_weight': '200',
                  }, expect=201)
    eq('poll 净重', '800.0000', (body(second).get('ticket') or {}).get('net_weight'))
    order1.refresh_from_db()
    eq('提货单实提量', Decimal('800.0000'), order1.actual_qty)

    order2 = services.create_delivery_order(
        spot, sku=sku, warehouse=warehouse, planned_qty=Decimal('50'),
        operator=admin,
    )
    manual = call('manual 补录', client, 'post',
                  '/api/trade/weighbridge/simulate/', {
                      'device_code': 'M6ACC-WB01', 'mode': 'manual',
                      'delivery_order_id': order2.pk,
                      'gross_weight': '900', 'tare_weight': '100',
                  }, expect=201)
    eq('manual 来源', 'manual', (body(manual).get('ticket') or {}).get('source'))

    order3 = services.create_delivery_order(
        spot, sku=sku, warehouse=warehouse, planned_qty=Decimal('50'),
        operator=admin,
    )
    services.create_transport_order(
        order3, carrier=carrier, vehicle=vehicle, driver=driver,
        freight_rate=Decimal('10'), operator=admin,
    )
    callback = call('callback 按车牌', client, 'post',
                    '/api/trade/weighbridge/simulate/', {
                        'device_code': 'M6ACC-WB01', 'mode': 'callback',
                        'plate_no': 'M6ACC-A1', 'gross_weight': '1200',
                    }, expect=201)
    eq('callback 提货单', order3.pk,
       (body(callback).get('ticket') or {}).get('delivery_order'))
    eq('callback 来源', 'device',
       (body(callback).get('ticket') or {}).get('source'))

    health = call('健康检查计数', client, 'get',
                  '/api/trade/weighbridge/health/', expect=200)
    sim = body(health).get('simulator') or {}
    eq('模拟推送/读取', (2, 2), (sim.get('pushed'), sim.get('read')))
    eq('模拟队列清空', 0, sim.get('queued'))
    check('模拟历史留痕', len(sim.get('recent') or []) >= 4,
          f'{len(sim.get("recent") or [])} 条')

    disabled = None
    old = getattr(settings, 'TRADE_WEIGH_SIMULATOR_ENABLED', None)
    settings.TRADE_WEIGH_SIMULATOR_ENABLED = False
    try:
        disabled = client.post('/api/trade/weighbridge/simulate/', {
            'device_code': 'M6ACC-WB01', 'delivery_order_id': order2.pk,
            'gross_weight': '1000',
        }, format='json')
    finally:
        settings.TRADE_WEIGH_SIMULATOR_ENABLED = old
    eq('模拟入口关闭 403', 403, disabled.status_code)

    # ------------------------------------------------------------ T5 链路
    print('== 5. T5 采样 / 长协计划 / 执行 / 报表 / 补差 ==')
    window = call('采样窗口', client, 'get',
                  f'/api/trade/contracts/{long_term.pk}/sampling-window/'
                  '?period=2026-11', expect=200)
    check('采样窗口自然月', body(window).get('window_start') == '2026-11-01',
          body(window).get('window_start'))
    check('固定价行不适用', all(
        row.get('applicable') is False for row in body(window).get('rows') or []
    ), body(window).get('rows'))

    plans = call('自动生成月度计划', client, 'post',
                 f'/api/trade/contracts/{long_term.pk}/generate-plans/', {},
                 expect=201)
    eq('生成 6 个月计划', 6, body(plans).get('count'))
    plan_rows = body(plans).get('results') or []
    eq('均摊月计划量', '200.0000',
       (plan_rows[0].get('planned_qty') if plan_rows else None))
    eq('末月吸收余数', '200.0000',
       (plan_rows[-1].get('planned_qty') if plan_rows else None))

    execution = call('长协执行摘要', client, 'get',
                     f'/api/trade/contracts/{long_term.pk}/execution/',
                     expect=200)
    exec_data = body(execution)
    num_eq('长协计划量', '1200', exec_data.get('planned_qty'))
    eq('长协月份', 6, exec_data.get('months_total'))
    num_eq('长协应完成量', '0', exec_data.get('expected_qty'))
    check('未来长协无缺口', exec_data.get('behind') is False, exec_data.get('gap_qty'))

    for kind in ('execution', 'weigh', 'quality', 'freight', 'inventory'):
        call(f'经营报表 {kind}', client, 'get',
             f'/api/trade/reports/{kind}/?limit=50', expect=200)
    weigh = call('过磅差异报表', client, 'get',
                 f'/api/trade/reports/weigh/?contract_id={spot.pk}&limit=50',
                 expect=200)
    # order1（poll 800）+ order2（manual 800）；order3 只进场未出场不计实提
    num_eq('过磅差异实提合计', '1600',
           (body(weigh).get('totals') or {}).get('actual_qty'))
    call('报表未知类型 404', client, 'get', '/api/trade/reports/unknown/',
         expect=404)

    adjustments = call('补差列表', client, 'get', '/api/trade/adjustments/',
                       expect=200)
    eq('补差初始为空', 0, body(adjustments).get('count'))

    # ------------------------------------------------------------ 权限
    print('== 6. 普通用户 403 ==')
    for url in ('/api/trade/weighbridge/health/',
                '/api/trade/weighbridge/simulate/',
                '/api/trade/reports/execution/',
                '/api/trade/adjustments/'):
        resp = (plain_client.post(url, {}, format='json')
                if 'simulate' in url else plain_client.get(url))
        eq(f'普通用户 403 {url}', 403, resp.status_code)

    # ------------------------------------------------------------ 收尾
    print('== 7. 终清理 ==')
    simulator.clear()
    print('  ' + cleanup())
    from trade.models import DeliveryOrder, TransportOrder

    eq('残留合同 0', 0,
       TradeContract.objects.filter(partner__name__startswith=PREFIX).count())
    eq('残留提货单 0', 0,
       DeliveryOrder.objects.filter(
           contract__partner__name__startswith=PREFIX).count())
    eq('残留派车单 0', 0,
       TransportOrder.objects.filter(
           delivery_order__contract__partner__name__startswith=PREFIX).count())
    eq('残留设备 0', 0,
       WeighbridgeDevice.objects.filter(code__startswith='M6ACC').count())
    eq('残留商品 0', 0, Product.objects.filter(slug__startswith='m6acc').count())
    eq('残留往来单位 0', 0,
       BusinessPartner.objects.filter(name__startswith=PREFIX).count())
    seq_restore(seq_before)
    print('  取号序列已还原')

    print()
    print(f'========== 结果：PASS={PASS} FAIL={FAIL} ==========')
    if FAILS:
        print('失败项：' + '、'.join(FAILS))
    return 0 if FAIL == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
