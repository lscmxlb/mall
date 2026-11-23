#!/usr/bin/env python3
"""M6 大宗交易演示数据：在 dev（或本地）部署上按真实业务顺序造一套可演示的数据，并把每次调用归档。

Why this exists: 仓库里的 `m6_trade_e2e.py` 跑在**副本库**上且跑完自清理，不能用来给
dev 留演示数据。本脚本只走 HTTP（和 admin SPA 用的同一批端点），按
「元数据 → 主数据 → 指数/协议价/授信 → 合同 → 提货/派车/过磅 → 质检 → 结算 → 运费 →
竞拍 → 暂定价补差 → 报表」的真实顺序造数，**造完不清理**，供演示与回归对照。

Safety: 只写业务单据，不碰租户生命周期（停用/归档）、模块开关与其他控制面写操作
（dev-mall.top66.net 是共享生产机）。所有演示数据带统一名称前缀；重复执行时主数据按
名称复用、单据按 note 标记复用，步骤失败只记录不中断，便于分批排查。

Payload 契约以**部署分支 HEAD**的 `trade/serializers.py` 为准（写序列化器都是显式
`serializers.Serializer`，未声明的键会被静默丢弃 —— 所以标记字段必须用 `note`，
用 `remark`/`description` 会"看起来成功、实际没存"，幂等判断随之失效）。

Usage:
    export BASE=https://dev-mall.top66.net
    export ADMIN_TOKEN=<POST /api/auth/login/ 返回的 token>      # 二选一
    export MALL_PASSWORD='***'                                   # 未给 token 时自动登录
    python3 m6_demo_data.py --out data/ [--only S1,S2]

口令不写进仓库：只能通过环境变量传入。
"""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request

BASE = os.environ.get("BASE", "https://dev-mall.top66.net").rstrip("/")
TOKEN = os.environ.get("ADMIN_TOKEN", "")
OUT = os.environ.get("OUT", "data")
P = "演示煤炭"            # 主数据/单据名称前缀
CODE = "DEMO-COAL"        # 编码前缀
MARK = "M6演示"           # 单据 note 标记，用于幂等复用

_log = []
_chain = []
_created = {}             # 关键 id/单号，最后落盘供文档引用


# ------------------------------------------------------------------ http

def _record(step, method, path, req_body, status, resp):
    _log.append({
        "step": step, "method": method, "url": BASE + path,
        "request": req_body, "status": status, "response": resp,
    })
    ok = status is not None and 200 <= status < 300
    _chain.append(f"{'OK ' if ok else 'ERR'} {status or '---'} {method} {path} :: {step}")
    return ok


def call(step, method, path, body=None, expect_ok=True, retries=2):
    """一次调用 + 全量归档。网络层失败有限重试；4xx/5xx 如实记录不重试。"""
    url = BASE + path
    data = None if body is None else json.dumps(body).encode()
    raw, status = "", None
    for attempt in range(retries + 1):
        req = urllib.request.Request(url, data=data, method=method)
        req.add_header("Content-Type", "application/json")
        if TOKEN:
            req.add_header("Authorization", f"Token {TOKEN}")
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                raw, status = r.read().decode("utf-8", "replace"), r.status
            break
        except urllib.error.HTTPError as e:
            raw, status = e.read().decode("utf-8", "replace"), e.code
            break
        except Exception as e:  # noqa: BLE001 网络/超时
            if attempt < retries:
                time.sleep(2)
                continue
            _record(f"{step}（重试 {retries} 次仍失败）", method, path, body, None, str(e))
            return None
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        parsed = raw[:400]
    ok = _record(step, method, path, body, status, parsed)
    if not ok:
        brief = str(parsed)[:200].replace("\n", " ")
        mark = "!!" if expect_ok else "~~"
        print(f"  {mark} {step}: HTTP {status} {brief}", file=sys.stderr)
    return parsed if ok else None


def login():
    global TOKEN
    if TOKEN:
        return True
    pwd = os.environ.get("MALL_PASSWORD", "")
    user = os.environ.get("MALL_USERNAME", "admin")
    if not pwd:
        print("需要 ADMIN_TOKEN 或 MALL_PASSWORD", file=sys.stderr)
        return False
    req = urllib.request.Request(BASE + "/api/auth/login/", method="POST",
                                 data=json.dumps({"username": user, "password": pwd}).encode())
    req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=45) as r:
        TOKEN = json.loads(r.read().decode())["token"]
    return True


def rows_of(resp):
    """列表/分页/包装键（results、rows、data）统一取行。"""
    if isinstance(resp, dict):
        for key in ("results", "rows", "data"):
            if isinstance(resp.get(key), list):
                return resp[key]
        return []
    return resp or []


def find(rows, pred, default=None):
    for r in rows or []:
        if pred(r):
            return r
    return default


# ------------------------------------------------------------------ 步骤 0：元数据

def step_meta():
    print("\n=== S0 元数据（/api/trade/meta/）===")
    m = call("0.1 大宗元数据", "GET", "/api/trade/meta/") or {}
    cur = find(rows_of(m.get("currencies")), lambda c: c.get("code") == "CNY") \
        or (rows_of(m.get("currencies")) or [{}])[0]
    _created["currency_id"] = cur.get("id")
    print(f"  币种 CNY id={cur.get('id')} 客户 {len(rows_of(m.get('partners')))} "
          f"供应商 {len(rows_of(m.get('carriers')))} 单位 {len(rows_of(m.get('uoms')))} "
          f"仓库 {len(rows_of(m.get('warehouses')))}")
    ton = find(rows_of(m.get("uoms")), lambda u: u.get("name") == "吨")
    if ton:
        _created["uom_id"] = ton.get("id")
        print(f"  已存在单位 吨 id={ton.get('id')}")


# ------------------------------------------------------------------ 步骤 1：主数据

def step_masters():
    print("\n=== S1 主数据（吨/客户/承运商/商品/堆场/期初库存）===")
    if not _created.get("uom_id"):
        ton = call("1.1 建单位吨", "POST", "/api/common/uoms/create/",
                   {"name": "吨", "symbol": "t", "precision": 4, "is_base": True}) or {}
        _created["uom_id"] = ton.get("id")
    print(f"  单位 吨 id={_created.get('uom_id')}")

    partners = rows_of(call("1.2 往来单位列表", "GET", "/api/partners/?page_size=200"))
    buyer = find(partners, lambda x: x.get("name") == f"{P}集团（北方焦化）")
    if buyer is None:
        buyer = call("1.3 建客户", "POST", "/api/partners/create/", {
            "name": f"{P}集团（北方焦化）", "type": "customer", "code": f"{CODE}-CUST",
            "contact_person": "刘经理", "phone": "13900000001",
        }) or {}
    carrier = find(partners, lambda x: x.get("name") == f"{P}顺达物流运输")
    if carrier is None:
        carrier = call("1.4 建承运商", "POST", "/api/partners/create/", {
            "name": f"{P}顺达物流运输", "type": "supplier", "code": f"{CODE}-CARR",
            "contact_person": "陈队长", "phone": "13900000002",
        }) or {}
    _created["partner_id"] = buyer.get("id")
    _created["carrier_id"] = carrier.get("id")
    print(f"  客户 id={buyer.get('id')} 承运商 id={carrier.get('id')}")

    prods = rows_of(call("1.5 商品列表", "GET", "/api/products/?page_size=200"))
    prod = find(prods, lambda x: x.get("title") == f"{P}·动力煤 Q5500")
    if prod is None:
        # ContentBase.content 是非空 TextField，缺它 API 直接 400
        made = call("1.6 建商品（含默认 SKU）", "POST", "/api/products/create/", {
            "title": f"{P}·动力煤 Q5500",
            "summary": "5500 kcal/kg 动力煤，按吨结算，M6 大宗交易演示商品（草稿，不上商城）",
            "content": f"{P} 动力煤 Q5500：收到基低位发热量 5500 kcal/kg，"
                       "灰分 ≤15%，全硫 ≤1%，全水分 ≤12%；"
                       "装车地磅结算，按吨计价。M6 大宗交易演示商品。",
            "status": "draft", "has_specs": False,
            "uom": _created["uom_id"], "price": "720.00", "material_type": "raw",
        }) or {}
        if made.get("id"):
            prods = rows_of(call("1.7 复查商品", "GET", "/api/products/?page_size=200"))
            prod = find(prods, lambda x: x.get("id") == made.get("id")) or made
    prod = prod or {}
    sku = (prod.get("skus") or [{}])[0]
    _created["product_id"] = prod.get("id")
    _created["sku_id"] = sku.get("id")
    print(f"  商品 id={prod.get('id')} sku={sku.get('id')} code={sku.get('code')}")

    whs = rows_of(call("1.8 仓库列表", "GET", "/api/warehouse/list/"))
    wh = find(whs, lambda w: w.get("code") == CODE)
    if wh is None:
        made = call("1.9 建堆场仓库", "POST", "/api/warehouse/create/", {
            "name": f"{P}·秦皇岛堆场", "code": CODE, "type": "self",
            "contact": "堆场值班", "phone": "0335-8888888",
            "province": "河北省", "city": "秦皇岛市", "district": "海港区",
            "address": "秦皇岛港东侧堆场", "description": "M6 大宗交易演示堆场",
        }) or {}
        if made.get("id"):
            whs = rows_of(call("1.10 复查仓库", "GET", "/api/warehouse/list/"))
            wh = find(whs, lambda w: w.get("id") == made.get("id")) or made
    wh = wh or {}
    _created["warehouse_id"] = wh.get("id")
    print(f"  仓库 id={wh.get('id')} {wh.get('name')}")

    # 堆场先入库 60000 吨，保证签收出库有货可扣（估值接口返回 {total_value, rows}）
    val = call("1.11 库存估值", "GET",
               f"/api/warehouse/valuation/?warehouse_id={wh.get('id')}") or {}
    rows = rows_of(val)
    on_hand = sum(float(r.get("quantity") or 0) for r in rows
                  if r.get("sku") == _created["sku_id"])
    _created["stock_before"] = on_hand
    if on_hand < 60000:
        io = call("1.12 其他入库 60000 吨", "POST", "/api/warehouse/inouts/create/", {
            "io_type": "other_receipt", "doc_date": time.strftime("%Y-%m-%d"),
            "warehouse_id": wh.get("id"), "description": f"{MARK} {P} 期初堆场库存",
            "lines": [{"sku_id": _created["sku_id"], "quantity": 60000,
                       "unit_cost": "650.0000", "description": "期初堆场库存"}],
        })
        if io and io.get("id"):
            _created["opening_inout_no"] = io.get("doc_no")
            call("1.13 入库单过账", "POST", f"/api/warehouse/inouts/{io['id']}/complete/", {})
    print(f"  期初在库 {on_hand} 吨")


# ------------------------------------------------------------------ 步骤 2：行情/协议价/授信

def step_market():
    print("\n=== S2 价格指数 / 行情 / 协议价 / 授信 ===")
    idx = rows_of(call("2.1 指数列表", "GET", "/api/trade/indexes/"))
    row = find(idx, lambda x: x.get("code") == f"{CODE}-BSPI")
    if row is None:
        row = call("2.2 建价格指数", "POST", "/api/trade/indexes/", {
            "code": f"{CODE}-BSPI", "name": f"{P}·环渤海动力煤 5500 指数",
            "source": "manual", "quote_unit": "元/吨",
            "currency_id": _created["currency_id"], "uom_id": _created["uom_id"],
            "sampling_rule": "月度自然月算术平均", "is_active": True,
        }) or {}
    _created["index_id"] = row.get("id")
    print(f"  指数 id={row.get('id')} {row.get('name')}")

    quotes = rows_of(call("2.3 已有行情", "GET", f"/api/trade/indexes/{row.get('id')}/quotes/"))
    dates = {q.get("quote_date") for q in quotes or []}
    plan = [("2026-11-03", "718.000000"), ("2026-11-06", "722.000000"),
            ("2026-11-10", "725.000000"), ("2026-11-13", "721.000000"),
            ("2026-11-17", "728.000000"), ("2026-11-20", "730.000000")]
    for n, (d, price) in enumerate(plan, 1):
        if d in dates:
            continue
        call(f"2.4.{n} 行情 {d}", "POST", f"/api/trade/indexes/{row.get('id')}/quotes/",
             {"quote_date": d, "price": price, "status": "confirmed"})
    avg = call("2.5 采样均价预览", "GET",
               f"/api/trade/indexes/{row.get('id')}/sample/?start=2026-11-01&end=2026-11-30")
    if avg:
        print(f"  11 月采样均价={avg.get('average')} 样本={avg.get('quote_count')}")
        _created["november_average"] = avg.get("average")

    agr = rows_of(call("2.6 协议价列表", "GET", "/api/trade/agreements/"))
    if not find(agr, lambda x: x.get("sku") == _created["sku_id"]):
        call("2.7 建客户协议价", "POST", "/api/trade/agreements/", {
            "partner_id": _created["partner_id"], "sku_id": _created["sku_id"],
            "uom_id": _created["uom_id"], "price": "716.000000", "min_qty": "100",
            "currency_id": _created["currency_id"],
            "valid_from": "2026-11-01", "valid_to": "2026-12-31", "is_active": True,
        })

    call("2.8 设授信额度 8000 万", "POST", "/api/trade/credit-limits/set/", {
        "partner_id": _created["partner_id"], "currency_id": _created["currency_id"],
        "limit_amount": "80000000", "status": "active",
    })
    credits = rows_of(call("2.9 授信列表", "GET", "/api/trade/credit-limits/"))
    mine = find(credits, lambda c: c.get("partner") == _created["partner_id"]) or {}
    print(f"  授信 额度={mine.get('limit_amount')} 已用={mine.get('used_amount')}")


# ------------------------------------------------------------------ 合同工具

def find_contract(name):
    """合同列表序列化器不含 note，只能按 id 逐张取详情比对（演示库合同数很少）。"""
    rows = rows_of(call("查找已有合同", "GET", "/api/trade/contracts/?page_size=100"))
    for r in rows[:40]:
        detail = call(f"合同详情 {r.get('doc_no')}", "GET",
                      f"/api/trade/contracts/{r.get('id')}/") or {}
        if MARK in (detail.get("note") or "") and (detail.get("note") or "").endswith(name):
            return detail
    return None


def _make_contract(tag, name, contract_type, lines, extra=None, total_qty="20000"):
    body = {
        "partner_id": _created["partner_id"], "currency_id": _created["currency_id"],
        "uom_id": _created["uom_id"], "contract_type": contract_type,
        "pricing_mode": lines[0]["pricing_mode"], "sign_date": "2026-11-10",
        "total_qty": total_qty, "tolerance_pct": "5", "min_order_qty": "0",
        "order_multiple": "0", "delivery_mode": "road", "freight_bearer": "buyer",
        "load_place": "秦皇岛港", "unload_place": "唐山曹妃甸电厂",
        "conversion_rate": "1", "quality_standard": "Q5500 发热量≥5000kcal 全硫≤1%",
        "note": f"{MARK} · {name}", "lines": lines,
    }
    body.update(extra or {})
    c = call(f"{tag} 建合同（{name}）", "POST", "/api/trade/contracts/", body)
    if not c:
        return None
    print(f"  合同 {c.get('doc_no')} id={c.get('id')} 状态={c.get('status')} "
          f"行={len(c.get('lines') or [])}")
    return c


def activate(tag, cid):
    call(f"{tag} 合同提交", "POST", f"/api/trade/contracts/{cid}/submit/", {})
    call(f"{tag} 合同进入执行", "POST", f"/api/trade/contracts/{cid}/execute/", {})
    return call(f"{tag} 合同详情", "GET", f"/api/trade/contracts/{cid}/") or {}


# ------------------------------------------------------------------ 步骤 3：现货合同

def step_spot_contract():
    print("\n=== S3 现货合同（固定价）+ 付款节点 + 定金 ===")
    got = find_contract("现货主合同")
    if got:
        _created["spot_contract_id"] = got.get("id")
        _created["spot_contract_no"] = got.get("doc_no")
        line = (got.get("lines") or [{}])[0]
        _created["spot_line_id"] = line.get("id")
        print(f"  已存在，复用 {got.get('doc_no')} 状态={got.get('status')}")
        if got.get("status") == "draft":
            activate("3.2", got["id"])
        return
    lines = [{
        "sku_id": _created["sku_id"], "uom_id": _created["uom_id"], "qty": "20000",
        "pricing_mode": "fixed", "fixed_price": "720.000000",
        "quality_standard": "Q5500", "tolerance_pct": "5",
        "min_order_qty": "0", "order_multiple": "0", "delivery_period": "2026-11",
        "line_no": 1,
    }]
    c = _make_contract("3.1", "现货主合同", "spot", lines)
    if not c:
        return
    cid = c["id"]
    _created["spot_contract_id"] = cid
    _created["spot_contract_no"] = c.get("doc_no")
    _created["spot_line_id"] = (c.get("lines") or [{}])[0].get("id")
    detail = activate("3.2", cid)
    print(f"  状态={detail.get('status')} 合同金额={detail.get('total_amount')}")

    nodes = rows_of(call("3.5 付款节点", "GET", f"/api/trade/contracts/{cid}/payment-nodes/"))
    if not nodes:
        call("3.6 批量设付款节点 30/60/10", "POST",
             f"/api/trade/contracts/{cid}/payment-nodes/", {
                 "rows": [{"trigger": "sign", "ratio": "30",
                           "note": f"{MARK} 签约首付 30%"},
                          {"trigger": "before_delivery", "ratio": "60",
                           "note": f"{MARK} 发货前 60%"},
                          {"trigger": "after_invoice", "ratio": "10",
                           "note": f"{MARK} 开票后尾款 10%"}],
             })
        nodes = rows_of(call("3.7 复查付款节点", "GET",
                             f"/api/trade/contracts/{cid}/payment-nodes/"))
    for n, node in enumerate(nodes or [], 1):
        print(f"  节点{n} {node.get('trigger')} 比例={node.get('ratio')} "
              f"金额={node.get('amount')} 状态={node.get('status')}")
    if nodes and nodes[0].get("status") == "pending":
        call("3.8 首期节点确认收款", "POST",
             f"/api/trade/payment-nodes/{nodes[0].get('id')}/pay/", {})

    deps = rows_of(call("3.9 定金列表", "GET", f"/api/trade/contracts/{cid}/deposits/"))
    if not deps:
        dep = call("3.10 登记履约定金 50 万", "POST",
                   f"/api/trade/contracts/{cid}/deposits/", {
                       "amount": "500000", "direction": "receive",
                       "due_date": "2026-11-12", "note": f"{MARK} 履约定金",
                   })
        if dep and dep.get("id") and dep.get("status") == "pending":
            call("3.11 定金收讫", "POST", f"/api/trade/deposits/{dep['id']}/receive/", {})


# ------------------------------------------------------------------ 步骤 4：长协合同

def step_long_term_contract():
    print("\n=== S4 长协合同（指数浮动价）+ 月度计划 + 采样窗口 ===")
    got = find_contract("长协指数合同")
    if got:
        _created["lt_contract_id"] = got.get("id")
        _created["lt_contract_no"] = got.get("doc_no")
        print(f"  已存在，复用 {got.get('doc_no')}")
        return
    lines = [{
        "sku_id": _created["sku_id"], "uom_id": _created["uom_id"], "qty": "30000",
        "pricing_mode": "floating", "price_index_id": _created["index_id"],
        "premium": "-3.000000", "quality_standard": "Q5500", "tolerance_pct": "5",
        "min_order_qty": "0", "order_multiple": "0", "delivery_period": "2026-11",
        "line_no": 1,
    }]
    c = _make_contract("4.1", "长协指数合同", "long_term", lines,
                       extra={"valid_from": "2026-06-01", "valid_to": "2026-12-31",
                              "deposit_required": True, "deposit_amount": "1000000",
                              "price_index_id": _created["index_id"],
                              "premium": "-3.000000"},
                       total_qty="30000")
    if not c:
        return
    cid = c["id"]
    _created["lt_contract_id"] = cid
    _created["lt_contract_no"] = c.get("doc_no")
    activate("4.2", cid)
    plans = call("4.4 生成长协月度计划 2026-06~12", "POST",
                 f"/api/trade/contracts/{cid}/generate-plans/",
                 {"start_period": "2026-06", "end_period": "2026-12",
                  "note": f"{MARK} 长协月度提货计划"})
    if plans:
        print(f"  计划 {plans.get('count')} 期：" +
              ", ".join(f"{p.get('period')}={p.get('planned_qty')}"
                        for p in (plans.get("results") or [])[:7]))
    win = call("4.5 采样窗口预览 2026-11", "GET",
               f"/api/trade/contracts/{cid}/sampling-window/?period=2026-11")
    for r in rows_of(win) or []:
        print(f"  行{r.get('line_no')} 适用={r.get('applicable')} 指数价={r.get('index_price')} "
              f"升贴水={r.get('premium')} 终价={r.get('unit_price')} 样本={r.get('quote_count')}")
    ex = call("4.6 执行摘要", "GET", f"/api/trade/contracts/{cid}/execution/")
    if ex:
        print(f"  执行摘要 keys={list(ex.keys())[:9]}")


# ------------------------------------------------------------------ 步骤 5：物流主数据

def step_logistics_masters():
    print("\n=== S5 地磅设备 + 质检标准 ===")
    devs = rows_of(call("5.1 地磅列表", "GET", "/api/trade/weigh-devices/"))
    dev = find(devs, lambda d: d.get("code") == f"{CODE}-WB01")
    if dev is None:
        dev = call("5.2 建 1 号地磅", "POST", "/api/trade/weigh-devices/", {
            "code": f"{CODE}-WB01", "name": f"{P}·1 号地磅", "protocol": "http",
            "adapter_code": "default", "warehouse_id": _created["warehouse_id"],
            "is_active": True,
        }) or {}
    _created["device_id"] = dev.get("id")
    print(f"  地磅 id={dev.get('id')} {dev.get('name')}")

    stds = rows_of(call("5.3 质检标准列表", "GET", "/api/trade/quality-standards/"))
    std = find(stds, lambda s: s.get("name") == f"{P}·动力煤 Q5500 标准")
    if std is None:
        std = call("5.4 建质检标准（4 项指标）", "POST", "/api/trade/quality-standards/", {
            "name": f"{P}·动力煤 Q5500 标准", "version": "1.0",
            "sku_id": _created["sku_id"], "is_active": True,
            "note": f"{MARK} 动力煤奖罚指标",
            "indicators": [
                {"code": "qnet_ar", "name": "收到基低位发热量", "unit": "kcal/kg",
                 "min": "5000", "max": None, "target": "5500", "direction": "higher",
                 "penalty_rate": "5", "bonus_rate": "2"},
                {"code": "ash", "name": "灰分", "unit": "%",
                 "min": None, "max": "15", "target": "10", "direction": "lower",
                 "penalty_rate": "3", "bonus_rate": "1"},
                {"code": "sulfur", "name": "全硫", "unit": "%",
                 "min": None, "max": "1", "target": "0.6", "direction": "lower",
                 "penalty_rate": "5", "bonus_rate": "1"},
                {"code": "moisture", "name": "全水分", "unit": "%",
                 "min": None, "max": "12", "target": "8", "direction": "lower",
                 "penalty_rate": "2", "bonus_rate": "0"},
            ],
        }) or {}
    _created["standard_id"] = std.get("id")
    print(f"  质检标准 id={std.get('id')} 指标={len(std.get('indicators') or [])} 项")

    # M6-7 行业模板：本地已开发，dev 尚未部署 —— 预期 404，如实记录，不算缺陷
    call("5.5 行业模板列表（M6-7，dev 未部署，预期 404）", "GET",
         "/api/trade/quality-standards/presets/", expect_ok=False)


# 优于一档目标值 → 发热量 +2%、灰分 +1%、全硫 +1% ⇒ 合计 +4%
GOOD_QC = [
    {"code": "qnet_ar", "name": "收到基低位发热量", "value": "5520"},
    {"code": "ash", "name": "灰分", "value": "9.2"},
    {"code": "sulfur", "name": "全硫", "value": "0.55"},
    {"code": "moisture", "name": "全水分", "value": "7.5"},
]
# 发热量低于下限 5000（-5%）、全水分高于上限 12（-2%）⇒ 合计 -7%，结论「降级」
BAD_QC = [
    {"code": "qnet_ar", "name": "收到基低位发热量", "value": "4880"},
    {"code": "ash", "name": "灰分", "value": "12.4"},
    {"code": "sulfur", "name": "全硫", "value": "0.88"},
    {"code": "moisture", "name": "全水分", "value": "12.6"},
]


# ------------------------------------------------------------------ 步骤 6：车次链路

def _delivery_chain(tag, contract, net_qty, plate, driver_name, gross, tare,
                    qc_values, conclusion, seq, doc_date="2026-11-15"):
    """计划→提货单→派车单→提货派车→进场磅→装车→出场磅→磅单确认→质检→签收→派车送达。

    状态机硬约束（trade/services.py）：
      · 提货单 dispatch 要求存在「未取消且处于 dispatched/loaded/in_transit」的派车单，
        所以派车单的 deliver 必须放到提货单签收之后；
      · mark_loading（装车）只接受 weighing_in，因此必须先进场过磅；
      · 出场过磅用毛重-皮重得到净重，直接作为实提量（单位=合同单位 吨）。
    """
    out = {}
    # 同一合同允许多车次；计划期按车牌拆分，避免"已有计划期"撞车，也让每车次各自可确认。
    period = f"2026-11-{plate}"
    plan = call(f"{tag} 建提货计划 {net_qty} 吨", "POST", "/api/trade/delivery-plans/", {
        "contract_id": contract, "period": period,
        "planned_qty": str(net_qty), "planned_date": doc_date,
        "note": f"{MARK} {P} 提货计划 {plate}",
    }, expect_ok=False)
    if not plan:
        # 二次运行时同车牌已建过计划：按合同+期次复用
        existing = call(f"{tag} 查询已有提货计划", "GET",
                        f"/api/trade/delivery-plans/?contract_id={contract}"
                        f"&period={period}&page_size=1", expect_ok=False)
        rows = rows_of(existing) or []
        plan = rows[0] if rows else None
    if plan:
        out["plan_id"] = plan.get("id")
        call(f"{tag} 计划确认", "POST", f"/api/trade/delivery-plans/{plan['id']}/confirm/", {},
             expect_ok=False)
    order = call(f"{tag} 建提货单 {net_qty} 吨", "POST", "/api/trade/delivery-orders/", {
        "contract_id": contract, "sku_id": _created["sku_id"],
        "warehouse_id": _created["warehouse_id"], "uom_id": _created["uom_id"],
        "planned_qty": str(net_qty), "plan_id": out.get("plan_id"),
        "transport_mode": "road", "doc_date": doc_date,
        "note": f"{MARK} {P} 提货车次 {plate}",
    })
    if not order:
        return out
    did = order["id"]
    out.update({"delivery_id": did, "delivery_no": order.get("doc_no")})
    print(f"  提货单 {order.get('doc_no')} id={did} 状态={order.get('status')}")

    veh = call(f"{tag} 建车辆 {plate}", "POST", "/api/trade/vehicles/", {
        "carrier_id": _created["carrier_id"], "plate_no": plate,
        "vehicle_type": "半挂", "max_load": "35", "status": "active",
    }) or {}
    drv = call(f"{tag} 建司机 {driver_name}", "POST", "/api/trade/drivers/", {
        "carrier_id": _created["carrier_id"], "name": driver_name,
        "phone": f"1390000000{seq}", "license_no": "A2", "status": "active",
    }) or {}
    trans = call(f"{tag} 建派车单", "POST", "/api/trade/transport-orders/", {
        "delivery_order_id": did, "carrier_id": _created["carrier_id"],
        "vehicle_id": veh.get("id"), "driver_id": drv.get("id"),
        "freight_rate": "38.000000", "freight_bearer": "buyer",
        "note": f"{MARK} {P} 派车 {plate}",
    })
    if not trans:
        return out
    tid = trans["id"]
    out.update({"transport_id": tid, "transport_no": trans.get("doc_no")})

    call(f"{tag} 提货单派车", "POST", f"/api/trade/delivery-orders/{did}/dispatch/", {})
    call(f"{tag} 派车装车", "POST", f"/api/trade/transport-orders/{tid}/load/", {},
         expect_ok=False)

    tin = call(f"{tag} 进场过磅（毛重 {gross} 吨）", "POST",
               f"/api/trade/delivery-orders/{did}/weigh-in/", {
                   "gross_weight": str(gross), "device_id": _created["device_id"],
                   "plate_no": plate, "weighed_at": f"{doc_date}T08:30:00Z",
               })
    if tin:
        out.update({"ticket_in_id": tin.get("id"), "ticket_no": tin.get("ticket_no")})
    call(f"{tag} 提货单装车放行", "POST", f"/api/trade/delivery-orders/{did}/load/", {})
    tout = call(f"{tag} 出场过磅（皮重 {tare} 吨）", "POST",
                f"/api/trade/delivery-orders/{did}/weigh-out/", {
                    "tare_weight": str(tare), "weighed_at": f"{doc_date}T10:05:00Z",
                })
    if tout:
        out.update({"ticket_id": tout.get("id"), "net_weight": tout.get("net_weight")})
        print(f"  磅单 {tout.get('ticket_no')} 净重={tout.get('net_weight')} 吨")
        call(f"{tag} 磅单确认", "POST", f"/api/trade/weigh-tickets/{tout['id']}/confirm/", {})

    qc = call(f"{tag} 建质检单（结论 {conclusion}）", "POST",
              "/api/trade/quality-inspections/", {
                  "delivery_order_id": did, "standard_id": _created["standard_id"],
                  "sample_no": f"S-{seq}-{plate}", "conclusion": conclusion,
                  "results": qc_values, "inspected_at": f"{doc_date}T11:00:00Z",
                  "note": f"{MARK} {P} 车批化验",
              })
    if qc:
        out["qc_id"] = qc.get("id")
        out["qc_no"] = qc.get("inspection_no")
        conf = call(f"{tag} 质检确认", "POST",
                    f"/api/trade/quality-inspections/{qc['id']}/confirm/", {})
        if conf:
            out["qc_adjust"] = conf.get("adjust_amount")
            print(f"  质检单 {qc.get('inspection_no')} 状态={conf.get('status')} "
                  f"调整额={conf.get('adjust_amount')}")

    signed = call(f"{tag} 签收出库", "POST", f"/api/trade/delivery-orders/{did}/sign/", {})
    if signed:
        out.update({"delivery_status": signed.get("status"),
                    "actual_qty": signed.get("actual_qty")})
        print(f"  签收后状态={signed.get('status')} 实提={signed.get('actual_qty')} 吨")
    call(f"{tag} 派车在途", "POST", f"/api/trade/transport-orders/{tid}/depart/", {},
         expect_ok=False)
    call(f"{tag} 派车送达", "POST", f"/api/trade/transport-orders/{tid}/deliver/", {},
         expect_ok=False)
    td = call(f"{tag} 派车详情", "GET", f"/api/trade/transport-orders/{tid}/") or {}
    out["transport_status"] = td.get("status")
    out["freight_amount"] = td.get("freight_amount")
    print(f"  派车单 {trans.get('doc_no')} 状态={td.get('status')} "
          f"运费={td.get('freight_amount')}")
    return out


def step_deliveries():
    print("\n=== S6 现货合同两车次（一车奖励 +4%，一车降级 -7%）===")
    a = _delivery_chain("6A", _created["spot_contract_id"], 34,
                        "冀C10001", "王建国", 63, 29, GOOD_QC, "pass", 1)
    _created["delivery_a"] = a
    b = _delivery_chain("6B", _created["spot_contract_id"], 36,
                        "冀C10002", "李长海", 65.5, 29.5, BAD_QC, "downgrade", 2)
    _created["delivery_b"] = b


# ------------------------------------------------------------------ 步骤 7：结算

def step_settlement():
    print("\n=== S7 结算单（确认 + 开票）===")
    ids = [d.get("delivery_id") for d in
           (_created.get("delivery_a") or {}, _created.get("delivery_b") or {})
           if d.get("delivery_id")]
    exists = rows_of(call("7.1 结算单列表", "GET", "/api/trade/settlements/?page_size=100"))
    st = find(exists, lambda x: x.get("contract") == _created["spot_contract_id"]
              and x.get("status") != "voided")
    if st is None:
        st = call("7.2 建现货结算单（两车合并）", "POST", "/api/trade/settlements/", {
            "contract_id": _created["spot_contract_id"], "delivery_order_ids": ids,
            "period": "2026-11", "doc_date": "2026-11-16", "other_adjust": "0",
            "note": f"{MARK} {P} 11 月上半月现货结算",
        })
    if not st:
        return
    sid = st["id"]
    _created["settlement_id"] = sid
    _created["settlement_no"] = st.get("doc_no")
    print(f"  结算单 {st.get('doc_no')} 数量={st.get('qty')} 均价={st.get('avg_price')} "
          f"金额={st.get('amount')} 质量调整={st.get('quality_adjust')} "
          f"运费调整={st.get('freight_adjust')} 应收={st.get('final_amount')}")
    call("7.3 结算确认", "POST", f"/api/trade/settlements/{sid}/confirm/", {})
    inv = call("7.4 结算开票", "POST", f"/api/trade/settlements/{sid}/invoice/", {})
    if inv:
        _created["settlement_status"] = inv.get("status")
        _created["settlement_invoice"] = inv.get("invoice_no") or inv.get("invoice")
        print(f"  开票后状态={inv.get('status')} 发票={_created['settlement_invoice']}")


# ------------------------------------------------------------------ 步骤 8：暂定价 + 补差

def step_pending_and_adjustment():
    print("\n=== S8 暂定价合同 → 结算开票 → 指数终价补差 ===")
    got = find_contract("暂定价结算合同")
    c = got
    if c is None:
        lines = [{
            "sku_id": _created["sku_id"], "uom_id": _created["uom_id"], "qty": "5000",
            "pricing_mode": "pending", "price_index_id": _created["index_id"],
            "fixed_price": "700.000000", "premium": "-3.000000",
            "quality_standard": "Q5500", "tolerance_pct": "5",
            "min_order_qty": "0", "order_multiple": "0",
            "delivery_period": "2026-11", "line_no": 1,
        }]
        c = _make_contract("8.1", "暂定价结算合同", "spot", lines, total_qty="5000")
        if c:
            cid = c["id"]
            activate("8.2", cid)
            _created["pending_contract_id"] = cid
            _created["pending_contract_no"] = c.get("doc_no")
            d = _delivery_chain("8.3", cid, 40, "冀C10003", "赵铁柱",
                                69, 29, GOOD_QC, "pass", 3, doc_date="2026-11-18")
            _created["delivery_c"] = d
    else:
        _created["pending_contract_id"] = c.get("id")
        _created["pending_contract_no"] = c.get("doc_no")
        print(f"  已存在，复用 {c.get('doc_no')}")

    cid = _created.get("pending_contract_id")
    if not cid:
        return
    sts = rows_of(call("8.4 结算单列表", "GET", "/api/trade/settlements/?page_size=100"))
    st = find(sts, lambda x: x.get("contract") == cid and x.get("status") != "voided")
    if st is None and (len(_created.get("delivery_c") or {}) > 1):
        st = call("8.5 建暂定价结算单", "POST", "/api/trade/settlements/", {
            "contract_id": cid,
            "delivery_order_ids": [_created["delivery_c"]["delivery_id"]],
            "period": "2026-11", "doc_date": "2026-11-19",
            "note": f"{MARK} {P} 暂定价结算（待补差）",
        })
    if not st:
        return
    sid = st["id"]
    _created["pending_settlement_id"] = sid
    _created["pending_settlement_no"] = st.get("doc_no")
    print(f"  暂定价结算 {st.get('doc_no')} 单价={st.get('avg_price')} "
          f"金额={st.get('final_amount')}")
    call("8.6 暂定价结算确认", "POST", f"/api/trade/settlements/{sid}/confirm/", {})
    inv = call("8.7 暂定价结算开票", "POST", f"/api/trade/settlements/{sid}/invoice/", {})
    if inv:
        print(f"  开票后状态={inv.get('status')}")

    adjs = rows_of(call("8.8 补差单列表", "GET", "/api/trade/adjustments/?page_size=100"))
    adj = find(adjs, lambda x: x.get("settlement") == sid
               and x.get("status") != "voided")
    if adj is None:
        adj = call("8.9 生成价格补差", "POST", "/api/trade/adjustments/", {
            "settlement_id": sid, "doc_date": "2026-11-20",
            "note": f"{MARK} {P} 11 月指数均价补差",
        })
    if not adj:
        return
    aid = adj["id"]
    _created["adjustment_id"] = aid
    _created["adjustment_no"] = adj.get("doc_no")
    print(f"  补差单 {adj.get('doc_no')} 窗口={adj.get('window_start')}~{adj.get('window_end')} "
          f"数量={adj.get('qty')} 暂定价={adj.get('provisional_price')} "
          f"最终价={adj.get('final_price')} 差额={adj.get('amount')}")
    call("8.10 补差确认", "POST", f"/api/trade/adjustments/{aid}/confirm/", {})
    done = call("8.11 补差开票", "POST", f"/api/trade/adjustments/{aid}/invoice/", {})
    if done:
        print(f"  补差开票后状态={done.get('status')} 发票={done.get('invoice_no')}")


# ------------------------------------------------------------------ 步骤 9：运费结算

def step_freight():
    print("\n=== S9 承运商运费结算（三车次合并）===")
    tids = [d.get("transport_id") for d in
            (_created.get("delivery_a") or {}, _created.get("delivery_b") or {},
             _created.get("delivery_c") or {}) if d.get("transport_id")]
    exists = rows_of(call("9.1 运费结算列表", "GET",
                          "/api/trade/freight-settlements/?page_size=100"))
    fr = find(exists, lambda x: x.get("carrier") == _created["carrier_id"]
              and x.get("period") == "2026-11" and x.get("status") != "voided")
    if fr is None:
        fr = call("9.2 建运费结算", "POST", "/api/trade/freight-settlements/", {
            "carrier_id": _created["carrier_id"], "transport_order_ids": tids,
            "period": "2026-11", "doc_date": "2026-11-20",
            "note": f"{MARK} {P} 11 月运费（3 车次）",
        })
    if not fr:
        return
    fid = fr["id"]
    _created["freight_id"] = fid
    _created["freight_no"] = fr.get("doc_no")
    print(f"  运费结算 {fr.get('doc_no')} 金额={fr.get('amount')} "
          f"派车单={fr.get('transport_order_nos')}")
    conf = call("9.3 运费确认（生成应付）", "POST",
                f"/api/trade/freight-settlements/{fid}/confirm/", {})
    if conf:
        print(f"  确认后状态={conf.get('status')} 应付单号={conf.get('payable_code')}")
        call("9.4 运费付款", "POST", f"/api/trade/freight-settlements/{fid}/pay/", {})
    # M6-7 的承运商收票动作在 dev 尚未部署 —— 预期「未知运费结算动作」，不算缺陷
    call("9.5 运费收票（M6-7，dev 未部署，预期报错）", "POST",
         f"/api/trade/freight-settlements/{fid}/invoice/",
         {"invoice_no": f"{CODE}-FS-0001", "invoice_received_at": "2026-11-21T00:00:00Z"},
         expect_ok=False)
    final = call("9.6 运费结算复查", "GET", f"/api/trade/freight-settlements/{fid}/") or {}
    _created["freight_status"] = final.get("status")
    print(f"  最终状态={final.get('status')} 税额={final.get('tax_amount')}"
          f"（M6-7 字段，dev 未部署时为空）")


# ------------------------------------------------------------------ 步骤 10：竞拍

def step_auction():
    print("\n=== S10 竞拍（英式）：发布 → 保证金 → 出价 → 截标 → 成交转合同 ===")
    aucs = rows_of(call("10.1 竞拍列表", "GET", "/api/trade/auctions/"))
    auc = find(aucs, lambda a: (a.get("title") or "").startswith(P))
    if auc is None:
        auc = call("10.2 建竞拍场次（2 个标的）", "POST", "/api/trade/auctions/", {
            "title": f"{P}·2026 年 11 月煤炭竞价场", "mode": "english",
            "start_at": "2026-11-01T00:00:00Z", "end_at": "2026-12-31T23:59:59Z",
            "currency_id": _created["currency_id"], "deposit_ratio": "10",
            "extension_minutes": "0",
            "note": f"{MARK} 英式增价、保证金 10%、成交自动生成合同",
            "lots": [
                {"line_no": 1, "sku_id": _created["sku_id"], "uom_id": _created["uom_id"],
                 "qty": "5000", "start_price": "700.000000", "min_increment": "10.000000",
                 "buy_now_price": "760.000000", "reserve_price": "710.000000",
                 "deposit_amount": "350000"},
                {"line_no": 2, "sku_id": _created["sku_id"], "uom_id": _created["uom_id"],
                 "qty": "3000", "start_price": "695.000000", "min_increment": "5.000000",
                 "buy_now_price": "750.000000", "reserve_price": "700.000000",
                 "deposit_amount": "210000"},
            ],
        })
    if not auc:
        return
    aid = auc["id"]
    _created.update({"auction_id": aid, "auction_code": auc.get("code")})
    lots = auc.get("lots") or rows_of(
        call("10.3 标的列表", "GET", f"/api/trade/auctions/{aid}/lots/"))
    print(f"  场次 {auc.get('code')} 状态={auc.get('status')} 标的={len(lots or [])}")
    if auc.get("status") == "draft":
        pub = call("10.4 发布场次", "POST", f"/api/trade/auctions/{aid}/publish/", {})
        if pub:
            lots = pub.get("lots") or lots
    if not lots:
        return
    lot = lots[0]
    deps = rows_of(call("10.5 保证金列表", "GET", f"/api/trade/auctions/{aid}/deposits/"))
    dep = find(deps, lambda d: d.get("lot") == lot.get("id"))
    if dep is None:
        dep = call("10.6 登记竞买保证金 35 万", "POST",
                   f"/api/trade/auctions/{aid}/deposits/", {
                       "lot_id": lot.get("id"), "partner_id": _created["partner_id"],
                       "amount": "350000", "note": f"{MARK} 标的 1 竞买保证金",
                   })
    if dep and dep.get("status") == "pending":
        call("10.7 保证金缴纳确认", "POST",
             f"/api/trade/auction-deposits/{dep['id']}/pay/", {})
    for n, price in enumerate(["700.000000", "715.000000", "730.000000"], 1):
        call(f"10.8.{n} 出价 {price}", "POST",
             f"/api/trade/auction-lots/{lot.get('id')}/bids/",
             {"partner_id": _created["partner_id"], "price": price, "qty": "5000"})
    res = call("10.9 结果预览", "GET", f"/api/trade/auctions/{aid}/results/", expect_ok=False)
    for r in rows_of(res) or []:
        print(f"    标的 {r.get('lot_code') or r.get('lot')} 状态={r.get('status')} "
              f"成交价={r.get('deal_price')}")
    cur = call("10.10 场次详情", "GET", f"/api/trade/auctions/{aid}/") or {}
    if cur.get("status") in ("published", "bidding"):
        call("10.11 截标", "POST", f"/api/trade/auctions/{aid}/close/", {})
        award = call("10.12 授标（成交转合同）", "POST",
                     f"/api/trade/auctions/{aid}/award/", {})
        if award:
            _created["auction_status"] = award.get("status")
            results = rows_of(call("10.13 成交结果", "GET",
                                   f"/api/trade/auctions/{aid}/results/"))
            ids = [r.get("contract") for r in results or [] if r.get("contract")]
            _created["auction_contract_ids"] = ids
            print(f"  场次状态={award.get('status')} 成交合同 id={ids}")
            for c_id in ids[:1]:
                d = call(f"10.14 竞拍转合同 {c_id}", "GET",
                         f"/api/trade/contracts/{c_id}/") or {}
                print(f"    合同 {d.get('doc_no')} 类型={d.get('contract_type')} "
                      f"定价={d.get('pricing_mode')} 数量={d.get('total_qty')} "
                      f"金额={d.get('total_amount')}")
    bids = rows_of(call("10.15 出价记录", "GET",
                        f"/api/trade/auction-lots/{lot.get('id')}/bids/"))
    print(f"  出价 {len(bids or [])} 条：" + ", ".join(
        f"{b.get('price')}/{b.get('status')}" for b in (bids or [])[:6]))


# ------------------------------------------------------------------ 步骤 11：报表

def step_reports():
    print("\n=== S11 五类经营报表 + 地磅健康 ===")
    for kind in ("execution", "weigh", "quality", "freight", "inventory"):
        r = call(f"11.{kind} 报表", "GET", f"/api/trade/reports/{kind}/?limit=50")
        if r is None:
            continue
        if isinstance(r, dict):
            keys = [k for k in r.keys() if k != "generated_at"]
            n = sum(len(v) for v in r.values() if isinstance(v, list))
            print(f"  {kind:<14} 字段={keys[:5]} 行数≈{n}")
        else:
            print(f"  {kind:<14} 行数={len(r)}")
    h = call("11.health 地磅健康", "GET", "/api/trade/weighbridge/health/")
    if h:
        print(f"  适配器={h.get('adapters')} 模拟器开启={h.get('simulator_enabled')} "
              f"回调令牌={h.get('callback_token_configured')} 设备={len(h.get('devices') or [])}")
    call("11.sim 地磅模拟（dev DEBUG=False，预期 403）", "POST",
         "/api/trade/weighbridge/simulate/",
         {"mode": "poll", "device_code": f"{CODE}-WB01",
          "gross_weight": "63", "tare_weight": "29"}, expect_ok=False)
    call("11.bad 未知报表（预期 404）", "GET", "/api/trade/reports/not-exist/",
         expect_ok=False)


def step_readback():
    print("\n=== S12 列表回读（演示页可见性）===")
    counts = {}
    for name, path in (("合同", "/api/trade/contracts/?page_size=50"),
                       ("指数", "/api/trade/indexes/"),
                       ("行情", f"/api/trade/indexes/{_created.get('index_id')}/quotes/"),
                       ("协议价", "/api/trade/agreements/"),
                       ("授信", "/api/trade/credit-limits/"),
                       ("提货计划", "/api/trade/delivery-plans/?page_size=50"),
                       ("提货单", "/api/trade/delivery-orders/?page_size=50"),
                       ("派车单", "/api/trade/transport-orders/?page_size=50"),
                       ("车辆", "/api/trade/vehicles/"),
                       ("司机", "/api/trade/drivers/"),
                       ("磅单", "/api/trade/weigh-tickets/?page_size=50"),
                       ("质检标准", "/api/trade/quality-standards/"),
                       ("质检单", "/api/trade/quality-inspections/?page_size=50"),
                       ("结算单", "/api/trade/settlements/?page_size=50"),
                       ("运费结算", "/api/trade/freight-settlements/?page_size=50"),
                       ("竞拍场次", "/api/trade/auctions/"),
                       ("价格补差", "/api/trade/adjustments/?page_size=50")):
        r = call(f"12 {name}列表", "GET", path, expect_ok=False)
        if r is not None:
            n = r.get("count") if isinstance(r, dict) and "count" in r else len(rows_of(r))
            counts[name] = n
            print(f"  {name:<6} count={n}")
    _created["readback_counts"] = counts


CHAINS = [("S0", step_meta), ("S1", step_masters), ("S2", step_market),
          ("S3", step_spot_contract), ("S4", step_long_term_contract),
          ("S5", step_logistics_masters), ("S6", step_deliveries),
          ("S7", step_settlement), ("S8", step_pending_and_adjustment),
          ("S9", step_freight), ("S10", step_auction),
          ("S11", step_reports), ("S12", step_readback)]

# 前置主数据缺失时直接跳过后续段，避免整段抛 KeyError 把日志刷脏
REQUIRES = {
    "S2": ["sku_id"], "S3": ["sku_id"], "S4": ["sku_id", "index_id"],
    "S5": ["sku_id"], "S6": ["spot_contract_id", "standard_id", "device_id"],
    "S7": ["delivery_a"], "S8": ["sku_id"], "S9": ["carrier_id"],
    "S10": ["sku_id"],
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--only", default="", help="只跑指定段，逗号分隔，如 S0,S1")
    args = ap.parse_args()

    if not login():
        sys.exit(1)
    print(f"BASE={BASE} token={'已提供' if TOKEN else '缺失'}")

    for tag, fn in CHAINS:
        if args.only and tag not in [s.strip().upper() for s in args.only.split(",")]:
            continue
        missing = [k for k in REQUIRES.get(tag, []) if not _created.get(k)]
        if missing:
            print(f"  -- {tag} 跳过：缺少前置 {missing}")
            continue
        try:
            fn()
        except Exception as e:  # noqa: BLE001 单段异常不影响后续留痕
            print(f"  !! {tag} 段异常：{e}", file=sys.stderr)

    os.makedirs(args.out, exist_ok=True)
    stamp = time.strftime("%Y%m%d_%H%M")
    with open(os.path.join(args.out, f"m6_demo_calls_{stamp}.json"), "w") as f:
        json.dump(_log, f, ensure_ascii=False, indent=1)
    with open(os.path.join(args.out, f"m6_demo_created_{stamp}.json"), "w") as f:
        json.dump(_created, f, ensure_ascii=False, indent=1)
    with open(os.path.join(args.out, "m6_demo_created_latest.json"), "w") as f:
        json.dump(_created, f, ensure_ascii=False, indent=1)
    with open(os.path.join(args.out, "m6_demo_run.log"), "a") as f:
        f.write(f"\n==== {stamp} BASE={BASE} ====\n")
        f.write("\n".join(_chain) + "\n")

    errs = [line for line in _chain if line.startswith("ERR")]
    print(f"\n== 调用 {len(_log)} 次，失败 {len(errs)} 次 ==")
    for line in errs:
        print("   " + line)
    print(f"归档：{args.out}/m6_demo_calls_{stamp}.json")
    print("关键标识：" + json.dumps(_created, ensure_ascii=False)[:1200])


if __name__ == "__main__":
    main()
