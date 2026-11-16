#!/usr/bin/env python3
"""Create demo business data on the live dev deployment and archive every call.

Why this exists: the repo's ``*_e2e.sh`` harnesses assert through a local
``manage.py`` pointed at the same database, so they cannot run against the
remote dev box.  This script drives the same business chains over HTTP only,
using the real endpoints the SPAs call, and archives each request/response so
the run doubles as a demo-data snapshot for later presentations.

Safety: it creates business documents inside tenant #1 (orders, purchases,
production, inventory docs, journals, sales docs, POS) and deliberately does
NOT touch tenant lifecycle (suspend/archive), module switches, or any other
control-plane mutation -- dev-mall.top66.net is a shared production machine.

Usage:
    export BASE=https://dev-mall.top66.net
    export ADMIN_TOKEN=<DRF token from POST /api/auth/login/>
    python3 demo_data.py --chain 1 --out data/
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

_log = []          # archive of every call
CHAIN = []         # human-readable trace lines


def _record(step, method, path, req_body, status, resp):
    _log.append({
        "step": step, "method": method, "url": BASE + path,
        "request": req_body, "status": status, "response": resp,
    })
    ok = status is not None and 200 <= status < 300
    CHAIN.append(f"{'OK ' if ok else 'ERR'} {status or '---'} {method} {path} :: {step}")
    return ok


def call(step, method, path, body=None, expect_ok=True, retries=2):
    """Issue one API call and archive it. Returns parsed response or None.

    dev-mall.top66.net 是 2 核共享机，偶发连接超时；这里只对网络层失败做有限重试，
    HTTP 业务错误（4xx/5xx）不重试，直接如实归档。
    """
    url = BASE + path
    data = None if body is None else json.dumps(body).encode()
    for attempt in range(retries + 1):
        req = urllib.request.Request(url, data=data, method=method)
        req.add_header("Content-Type", "application/json")
        if TOKEN:
            req.add_header("Authorization", f"Token {TOKEN}")
        try:
            with urllib.request.urlopen(req, timeout=45) as r:
                raw = r.read().decode("utf-8", "replace")
                status = r.status
            break
        except urllib.error.HTTPError as e:
            raw = e.read().decode("utf-8", "replace")
            status = e.code
            break
        except Exception as e:  # network / timeout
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
    if expect_ok and not ok:
        print(f"  !! {step}: HTTP {status} {str(raw)[:180]}", file=sys.stderr)
    return parsed if ok else None


def id_of(resp, key="id"):
    if isinstance(resp, dict):
        return resp.get(key) or (resp.get("order") or {}).get(key)
    return None


def pick_product(resp, want_published=True):
    """Return (product_id, sku_id, title, price) from a products list.

    Note the live contract: the field is ``title`` (not ``name``), price lives on
    ``skus[].price`` with a ``price_min`` rollup, and ``skus`` is embedded in the
    list response, so no detail round-trip is needed.
    """
    rows = resp.get("results", resp) if isinstance(resp, dict) else resp
    for p in rows or []:
        if want_published and p.get("status") != "published":
            continue
        skus = p.get("skus") or []
        if not skus:
            continue
        sku_id = skus[0].get("id")
        price = skus[0].get("price") or p.get("price_min")
        return p.get("id"), sku_id, p.get("title"), price
    for p in rows or []:
        skus = p.get("skus") or []
        if skus:
            return p.get("id"), skus[0].get("id"), p.get("title"), skus[0].get("price")
    return None, None, None, None


def rows_of(resp):
    """Normalise a DRF-ish payload into a list of rows."""
    if isinstance(resp, dict):
        return resp.get("results") or resp.get("data") or []
    return resp or []


def find(rows, pred, default=None):
    for r in rows or []:
        if pred(r):
            return r
    return default


# ---------------------------------------------------------------- chains

def chain1_mall_order():
    """商品 -> 下单 -> 支付 -> 发货 -> 收货 -> 结算"""
    print("\n=== 链 1 · 商城下单全链路 ===")
    prods = call("1.0 取上架商品", "GET", "/api/products/?page_size=20")
    if not prods:
        return
    pid, sku_id, name, price = pick_product(prods)
    print(f"  商品 id={pid} sku={sku_id} 「{name}」¥{price}")

    order = call("1.1 创建订单", "POST", "/api/orders/create/", {
        # 演示用银行转账：非网关方式在 order_pay 里直接落账。
        # 线上 DEBUG=False 且微信支付插件未开通，wechat 走预下单后 pay/sync 会
        # 拒绝确认式回退，订单无法闭环 —— 属设计如此，需真实网关才能走通。
        "payment_method": "bank_transfer",
        "items": [{"product_id": pid, "sku_id": sku_id, "quantity": 2}],
        "receiver": {"name": "演示买家", "phone": "13800001111",
                     "address": "浙江省杭州市西湖区演示路 1 号"},
        "city": "杭州",
        "notes": "DEMO 链1 · 自动化演示数据",
    })
    oid = id_of(order)
    if not oid:
        return
    ono = order.get("order_number") or order.get("order_no")
    print(f"  订单 id={oid} 单号={ono} 金额={order.get('total_amount')}")

    call("1.2 发起支付", "POST", f"/api/orders/{oid}/pay/", {"payment_method": "bank_transfer"})
    d = call("1.3 查订单状态", "GET", f"/api/orders/{oid}/")
    if d:
        print(f"  支付后状态={d.get('status')}")

    # 状态机挂 PUT /api/orders/<id>/transition/，合法序列
    # pending -> confirmed -> shipped -> delivered
    # 支付已把订单推进到 confirmed，所以这里从 shipped 起；重复流转会 400
    for step, target in (("1.4 发货", "shipped"),
                         ("1.5 确认收货", "delivered")):
        call(step, "PUT", f"/api/orders/{oid}/transition/", {"status": target})
    d = call("1.6 终态核对", "GET", f"/api/orders/{oid}/")
    if d:
        print(f"  收货后状态={d.get('status')}")

    import calendar
    y, m = time.localtime()[:2]
    period_end = f"{y}-{m:02d}-{calendar.monthrange(y, m)[1]:02d}"
    call("1.8 生成结算单", "POST", "/api/settlement/settlements/generate/", {
        "period_start": f"{y}-{m:02d}-01", "period_end": period_end})
    st = call("1.9 结算单列表", "GET", "/api/settlement/settlements/?page_size=5")
    if st:
        rows = st.get("results", [])
        # 结算单契约字段是 number（不是 settlement_no）
        print(f"  结算单 {st.get('count')} 张，最新 {rows[0].get('number') if rows else '无'}"
              f" {(rows[0].get('merchant_name'), rows[0].get('status')) if rows else ''}")


def chain2_purchase():
    """采购 -> 收货入库 -> 应付"""
    print("\n=== 链 2 · 采购到应付 ===")
    today = time.strftime("%Y-%m-%d")
    partners = rows_of(call("2.0 供应商列表", "GET", "/api/partners/?page_size=50"))
    prods = call("2.1 取商品", "GET", "/api/products/?page_size=20")
    pid, sku_id, name, price = pick_product(prods) if prods else (None, None, None, None)
    supplier = find(partners, lambda p: p.get("type") in ("supplier", "both"))
    wh = find(rows_of(call("2.1b 仓库列表", "GET", "/api/warehouse/list/")),
              lambda w: w.get("is_default") or w.get("code") == "WH-MAIN")
    if not supplier or not sku_id:
        print("  缺供应商或 SKU 夹具，链 2 跳过")
        return
    print(f"  供应商={supplier.get('name')}(id={supplier.get('id')}) 商品=「{name}」sku={sku_id}")

    # 契约：partner_id / warehouse_id / order_date / note +
    #       items[{sku_id, quantity, unit_price}]（PurchaseOrderItemWriteSerializer）
    po = call("2.2 创建采购单", "POST", "/api/purchase/orders/create/", {
        "partner_id": supplier.get("id"),
        "warehouse_id": (wh or {}).get("id"),
        "order_date": today,
        "note": "DEMO 链2 · 自动化演示数据",
        "items": [{"sku_id": sku_id, "quantity": 10,
                   "unit_price": price or "10.00"}],
    })
    poid = id_of(po)
    if not poid:
        return
    print(f"  采购单 id={poid} 单号={po.get('code')} 金额={po.get('total_amount')}")

    # 确认是 PUT（取消同样是 PUT），收货是 POST
    call("2.3 确认采购单", "PUT", f"/api/purchase/orders/{poid}/confirm/", {})
    detail = call("2.4 采购单明细", "GET", f"/api/purchase/orders/{poid}/")
    lines = (detail or {}).get("items") or []
    recv = [{"item_id": l.get("id"), "quantity": l.get("quantity")} for l in lines if l.get("id")]
    call("2.5 收货入库", "POST", f"/api/purchase/orders/{poid}/receive/", {"items": recv})
    d = call("2.6 采购单终态", "GET", f"/api/purchase/orders/{poid}/")
    if d:
        print(f"  收货后状态={d.get('status')} 已收={[(i.get('received_quantity')) for i in (d.get('items') or [])]}")
    ap = call("2.7 应付列表", "GET", "/api/finance/payables/?page_size=5")
    if ap:
        print(f"  应付 {ap.get('count')} 笔")


def chain3_production():
    """生产 BOM -> 工单 -> 确认 -> 领料 -> 完工入库"""
    print("\n=== 链 3 · 生产 BOM ===")
    today = time.strftime("%Y-%m-%d")
    boms = rows_of(call("3.0 BOM 列表", "GET", "/api/production/boms/?page_size=10"))
    act = find(boms, lambda b: b.get("status") == "active") or (boms[0] if boms else None)
    if not act:
        print("  无 BOM 夹具，链 3 跳过")
        return
    wh = find(rows_of(call("3.0b 仓库列表", "GET", "/api/warehouse/list/")),
              lambda w: w.get("is_default") or w.get("code") == "WH-MAIN")
    print(f"  使用 BOM id={act.get('id')} 产出SKU={act.get('sku')} 「{act.get('product_title')}」")

    # 契约：sku_id(产出) / bom_id / warehouse_id / quantity / order_date / note
    mo = call("3.1 创建生产单", "POST", "/api/production/orders/create/", {
        "sku_id": act.get("sku"), "bom_id": act.get("id"),
        "warehouse_id": (wh or {}).get("id"),
        "quantity": 5, "order_date": today,
        "note": "DEMO 链3 · 自动化演示数据",
    })
    moid = id_of(mo)
    if not moid:
        return
    print(f"  生产单 id={moid} 单号={mo.get('code')}")

    call("3.2 确认生产单", "POST", f"/api/production/orders/{moid}/confirm/", {})
    detail = call("3.3 生产单用料行", "GET", f"/api/production/orders/{moid}/")
    lines = (detail or {}).get("lines") or []
    issue = [{"line_id": l.get("id"), "quantity": l.get("required_quantity")} for l in lines if l.get("id")]
    call("3.4 生产领料", "POST", f"/api/production/orders/{moid}/issue/", {"items": issue})
    call("3.5 完工入库", "POST", f"/api/production/orders/{moid}/produce/",
         {"quantity": 5, "waste_quantity": 0, "remark": "DEMO 链3 完工"})
    d = call("3.6 生产单终态", "GET", f"/api/production/orders/{moid}/")
    if d:
        print(f"  完工后状态={d.get('status')} 产出={d.get('produced_quantity')}")
    call("3.7 生产成本行", "GET", f"/api/production/orders/{moid}/costs/")


def chain4_inventory():
    """M2 库存单据：其他入库 -> 完成 -> 其他出库 -> 完成 -> 流水"""
    print("\n=== 链 4 · M2 库存单据 ===")
    today = time.strftime("%Y-%m-%d")
    wrows = rows_of(call("4.0 仓库列表", "GET", "/api/warehouse/list/"))
    wh = find(wrows, lambda w: w.get("is_default") or w.get("code") == "WH-MAIN") or (wrows[0] if wrows else None)
    prods = call("4.1 取商品", "GET", "/api/products/?page_size=20")
    pid, sku_id, name, price = pick_product(prods) if prods else (None, None, None, None)
    if not wh or not sku_id:
        print("  缺仓库或 SKU 夹具，链 4 跳过")
        return
    print(f"  仓库={wh.get('name')}(id={wh.get('id')}) 商品=「{name}」sku={sku_id}")

    # 契约：io_type(InOut.Type) / doc_date / warehouse_id /
    #       lines[{sku_id, quantity, unit_cost, description}]
    for tag, io_type, qty in (("4.2", "other_receipt", 5), ("4.4", "other_issue", 2)):
        io = call(f"{tag} 建{'入库' if io_type.endswith('receipt') else '出库'}单",
                  "POST", "/api/warehouse/inouts/create/", {
                      "io_type": io_type, "doc_date": today, "warehouse_id": wh.get("id"),
                      "description": f"DEMO 链4 · {io_type}",
                      "lines": [{"sku_id": sku_id, "quantity": qty,
                                 "unit_cost": price or "10.00", "description": "演示"}],
                  })
        ioid = id_of(io)
        if ioid:
            print(f"  单号={io.get('doc_no')} id={ioid}")
            done = call(f"{tag}x 过账", "POST", f"/api/warehouse/inouts/{ioid}/complete/", {})
            if done:
                print(f"  过账后状态={done.get('doc_status')}")

    st = call("4.6 库存单据列表", "GET", "/api/warehouse/inouts/?page_size=5")
    if st:
        print(f"  出入库单 {st.get('count')} 张")
    mv = call("4.7 库存流水", "GET", "/api/warehouse/movements/?page_size=5")
    if mv:
        print(f"  库存流水 {mv.get('count')} 条")
    call("4.8 库存价值", "GET", "/api/warehouse/valuation/")


def chain5_finance():
    """M1 凭证 -> 完成过账 -> 报表"""
    print("\n=== 链 5 · M1 财务凭证与报表 ===")
    today = time.strftime("%Y-%m-%d")
    accts = rows_of(call("5.0 科目表", "GET", "/api/accounting/accounts/?page_size=60"))
    cash = find(accts, lambda a: a.get("code") == "1002")
    rev = find(accts, lambda a: a.get("code") == "6001")
    if not (cash and rev):
        print("  缺 1002/6001 科目，链 5 跳过")
        return
    call("5.1 会计期间", "GET", "/api/accounting/periods/?page_size=24")
    print(f"  科目 {cash.get('code')}「{cash.get('name')}」/ {rev.get('code')}「{rev.get('name')}」")

    # 契约：doc_date / description / lines[{account, debit, credit, description}]
    #       period、doc_status、posted 只读，由服务层按 doc_date 归期
    je = call("5.2 新建凭证", "POST", "/api/accounting/journals/create/", {
        "doc_date": today, "description": "DEMO 链5 · 演示收款凭证",
        "lines": [
            {"account": cash.get("id"), "debit": "100.00", "credit": "0.00", "description": "现金收款"},
            {"account": rev.get("id"), "debit": "0.00", "credit": "100.00", "description": "主营收入"},
        ],
    })
    jid = id_of(je)
    if jid:
        print(f"  凭证 id={jid} 号={je.get('doc_no')} 状态={je.get('doc_status')}")
        # DocAction 动词里没有 post，过账就是 complete
        posted = call("5.3 凭证过账", "POST", f"/api/accounting/journals/{jid}/action/", {"action": "complete"})
        if posted:
            print(f"  过账后状态={posted.get('doc_status')} posted={posted.get('posted')}")
    rpt = call("5.4 试算平衡表", "GET", f"/api/accounting/reports/trial-balance/?year={time.localtime().tm_year}")
    if rpt:
        # 报表契约：{date_from,date_to,rows,totals,balanced,schema,period}
        print(f"  试算平衡 {len(rpt.get('rows') or [])} 行，balanced={rpt.get('balanced')} "
              f"借合计={(rpt.get('totals') or {}).get('closing_debit')} schema={rpt.get('schema')}")
    call("5.5 总分类账", "GET", f"/api/accounting/ledger/summary/?year={time.localtime().tm_year}")


def chain6_b2b():
    """M3 价目表 -> 报价单 -> 转销售订单 -> 出库 -> 开票 -> 应收"""
    print("\n=== 链 6 · M3 B2B 价目到应收 ===")
    today = time.strftime("%Y-%m-%d")
    cur = find(rows_of(call("6.0 币种", "GET", "/api/common/currencies/")),
               lambda c: c.get("is_active", True))
    partners = rows_of(call("6.0b 往来单位", "GET", "/api/partners/?page_size=50"))
    customer = find(partners, lambda p: p.get("type") in ("customer", "both"))
    prods = call("6.1 取商品", "GET", "/api/products/?page_size=20")
    pid, sku_id, name, price = pick_product(prods) if prods else (None, None, None, None)
    wh = find(rows_of(call("6.1b 仓库列表", "GET", "/api/warehouse/list/")),
              lambda w: w.get("is_default") or w.get("code") == "WH-MAIN")
    if not (cur and customer and sku_id):
        print("  缺币种/客户/SKU 夹具，链 6 跳过")
        return

    # 价目表线上为空 —— 演示前先建一张（code 唯一，带时间戳避免撞号）
    stamp = time.strftime("%m%d%H%M")
    pl = call("6.1c 创建价目表", "POST", "/api/pricing/lists/create/", {
        "code": f"DEMO-S{stamp}", "name": f"DEMO 销售价目表 {stamp}",
        "list_type": "sales", "currency": cur.get("id"),
        "description": "DEMO 链6 自动创建", "priority": 10, "is_active": True,
    })
    pl_id = id_of(pl) or (find(rows_of(call("6.1d 价目表列表", "GET", "/api/pricing/lists/?page_size=5")),
                               lambda x: True) or {}).get("id")
    if not pl_id:
        print("  价目表创建失败，链 6 跳过")
        return
    print(f"  客户={customer.get('name')}(id={customer.get('id')}) 价目表 id={pl_id} 商品=「{name}」")

    # 契约：partner_id/doc_date/valid_until/currency_id/price_list_id/warehouse_id/note +
    #       lines[{sku_id, quantity, unit_price}]
    qt = call("6.2 建报价单", "POST", "/api/sales/quotations/create/", {
        "partner_id": customer.get("id"), "doc_date": today,
        "currency_id": cur.get("id"), "price_list_id": pl_id,
        "warehouse_id": (wh or {}).get("id"),
        "note": "DEMO 链6 · 自动化演示报价",
        "lines": [{"sku_id": sku_id, "quantity": 3, "unit_price": price or "19.90"}],
    })
    qid = id_of(qt)
    if not qid:
        return
    print(f"  报价单 id={qid} 号={qt.get('code')} 金额={qt.get('total_amount')}")

    call("6.3 报价送审", "PUT", f"/api/sales/quotations/{qid}/send/", {})
    call("6.4 报价接受", "PUT", f"/api/sales/quotations/{qid}/accept/", {})
    so = call("6.5 报价转销售订单", "POST", f"/api/sales/quotations/{qid}/convert/",
              {"warehouse_id": (wh or {}).get("id"), "order_date": today})
    soid = (so or {}).get("id") or ((so or {}).get("order") or {}).get("id")
    if soid:
        print(f"  销售订单 id={soid} 号={so.get('code')}")
        call("6.6 销售订单确认", "PUT", f"/api/sales/orders/{soid}/confirm/", {})
        od = call("6.6b 销售订单明细", "GET", f"/api/sales/orders/{soid}/")
        items = (od or {}).get("items") or []
        # 出库契约：items[{item_id, quantity}] + warehouse_id/doc_date
        call("6.7 销售出库", "POST", f"/api/sales/orders/{soid}/deliver/", {
            "items": [{"item_id": i.get("id"), "quantity": i.get("quantity")} for i in items],
            "warehouse_id": (wh or {}).get("id"), "doc_date": today})
        inv = call("6.8 开票（生成应收）", "POST", f"/api/sales/orders/{soid}/invoice/",
                   {"doc_date": today, "note": "DEMO 链6 发票"})
        if inv:
            print(f"  发票号={(inv.get('invoice') or {}).get('doc_no')}")
        d = call("6.8b 销售订单终态", "GET", f"/api/sales/orders/{soid}/")
        if d:
            print(f"  终态={d.get('status')}")
    ar = call("6.9 应收列表", "GET", "/api/finance/receivables/?page_size=5")
    if ar:
        print(f"  应收 {ar.get('count')} 笔")


def chain7_pos():
    """M3 POS：建终端 -> 开班 -> 收款 -> 小票 -> 关班"""
    print("\n=== 链 7 · M3 POS 收银 ===")
    today = time.strftime("%Y-%m-%d")
    stamp = time.strftime("%m%d%H%M")
    wrows = rows_of(call("7.0 仓库列表", "GET", "/api/warehouse/list/"))
    wh = find(wrows, lambda w: w.get("is_default") or w.get("code") == "WH-MAIN") or (wrows[0] if wrows else None)
    prods = call("7.1 取商品", "GET", "/api/products/?page_size=20")
    pid, sku_id, name, price = pick_product(prods) if prods else (None, None, None, None)
    if not (wh and sku_id):
        print("  缺仓库或 SKU 夹具，链 7 跳过")
        return

    # 线上无收银终端 —— 先建一个（warehouse_id 必填，其余引用可空）
    term = call("7.2 创建收银终端", "POST", "/api/sales/pos/terminals/create/", {
        "code": f"DEMO-POS-{stamp}", "name": f"DEMO 收银台 {stamp}",
        "warehouse_id": wh.get("id"), "is_active": True, "note": "DEMO 链7 自动创建",
    })
    tid = id_of(term)
    if not tid:
        tid = (find(rows_of(call("7.2b 收银终端列表", "GET", "/api/sales/pos/terminals/?page_size=5")),
                    lambda t: True) or {}).get("id")
    if not tid:
        print("  收银终端创建失败，链 7 跳过")
        return
    print(f"  终端 id={tid} 「{wh.get('name')}」商品=「{name}」¥{price}")

    shift = call("7.3 开班", "POST", "/api/sales/pos/shifts/open/",
                 {"terminal_id": tid, "opening_cash": "500.00", "note": "DEMO 链7"})
    sid = ((shift or {}).get("shift") or {}).get("id")
    if not sid:
        return
    amt = str(price or "9.90")
    # 收款契约：terminal_id / shift_id / lines[{sku_id, quantity, unit_price}] /
    #           payments[{method, amount, tendered}]
    co = call("7.4 POS 收款", "POST", "/api/sales/pos/orders/checkout/", {
        "terminal_id": tid, "shift_id": sid, "doc_date": today,
        "lines": [{"sku_id": sku_id, "quantity": 1, "unit_price": amt}],
        "payments": [{"method": "cash", "amount": amt, "tendered": amt}],
        "note": "DEMO 链7 收银",
    })
    ca_id = id_of(co)
    if ca_id:
        print(f"  收银单 id={ca_id} 号={co.get('code')} 应收={co.get('total_amount')} 发票={co.get('invoice_doc_no')}")
        call("7.5 打印小票", "GET", f"/api/sales/pos/orders/{ca_id}/receipt/")
    call("7.6 关班", "POST", f"/api/sales/pos/shifts/{sid}/close/",
         {"counted_cash": str(float(500.0) + float(amt)), "note": "DEMO 链7 关班"})
    sh = call("7.7 班次核对", "GET", f"/api/sales/pos/shifts/{sid}/")
    if sh:
        s = sh.get("shift") or {}
        print(f"  班次状态={s.get('status')} 销售={s.get('sales_total')} 现金差额={s.get('cash_difference')}")


def chain8_console():
    """平台控制台只读核对（不做任何生命周期写操作）"""
    print("\n=== 链 8 · 平台控制台（只读） ===")
    ctok = os.environ.get("CONSOLE_TOKEN", "")
    if not ctok:
        print("  未提供 CONSOLE_TOKEN，链 8 跳过")
        return
    global TOKEN
    for path in ("/console/api/dashboard/stats/", "/console/api/tenants/",
                 "/console/api/domains/", "/console/api/modules/",
                 "/console/api/subscriptions/", "/console/api/service-plugins/"):
        saved = TOKEN
        TOKEN = ctok
        resp = call(f"8.x 控制台只读 {path}", "GET", path)
        TOKEN = saved
        if isinstance(resp, dict):
            n = resp.get("count", len(rows_of(resp)) if rows_of(resp) else None)
            print(f"  {path} -> count={n if n is not None else '对象'}")
        elif isinstance(resp, list):
            print(f"  {path} -> {len(resp)} 条")


CHAINS = {
    "1": chain1_mall_order, "2": chain2_purchase, "3": chain3_production,
    "4": chain4_inventory, "5": chain5_finance, "6": chain6_b2b,
    "7": chain7_pos, "8": chain8_console,
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--chain", default="1,2,3,4,5,6,7,8",
                    help="comma list of chain numbers")
    ap.add_argument("--out", default=OUT, help="archive directory")
    args = ap.parse_args()

    if not TOKEN:
        sys.exit("ADMIN_TOKEN required (DRF token from POST /api/auth/login/)")
    os.makedirs(args.out, exist_ok=True)

    for c in args.chain.split(","):
        fn = CHAINS.get(c.strip())
        if not fn:
            continue
        # 一条链异常不中断其余链；异常本身也进归档，便于复盘
        try:
            fn()
        except Exception as e:
            CHAIN.append(f"ERR --- ---- {fn.__name__} :: 链异常中断")
            _log.append({"step": f"{fn.__name__} crashed", "error": repr(e)})
            print(f"  !! {fn.__name__} crashed: {e}", file=sys.stderr)

    stamp = time.strftime("%Y%m%d-%H%M%S")
    with open(os.path.join(args.out, f"demo_data_calls_{stamp}.json"), "w") as f:
        json.dump(_log, f, ensure_ascii=False, indent=2)
    with open(os.path.join(args.out, f"demo_data_trace_{stamp}.txt"), "w") as f:
        f.write(f"BASE={BASE}\nchains={args.chain}\n\n")
        f.write("\n".join(CHAIN) + "\n")
    errs = [l for l in CHAIN if l.startswith("ERR")]
    print(f"\ncalls={len(_log)} errors={len(errs)}")
    print(f"archive -> {args.out}/demo_data_calls_{stamp}.json")


if __name__ == "__main__":
    main()
