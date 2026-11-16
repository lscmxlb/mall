#!/bin/bash
# M3 通用采购销售链验收 E2E（Spec §7.3，M3-9）
#
# 覆盖 20 组场景（登录/CSRF 仅计一次）：
#   0  预清理（M3E2E- 前缀 + 隔离年度 2036，可重复执行）+ 取号序列快照
#   1  登录租户 #1 与 CSRF
#   2  菜单下发（19 个 M3 路由）与权限键
#   3  生成 2036 年度期间（幂等）
#   4  夹具（客户/两供应商/两商品/SKU/仓库/CNY/账期/价目表/折扣方案）
#   5  取价：价目表 100 + 阶梯折扣 5% → 最终价 95（快速报价接口）
#   6  采购申请 PR → 提交（免审直通）→ 转采购单（草稿，金额 100）
#   7  询价 RFQ（挂申请、邀两家）→ 发送 → 两家报价 → 比价最优 → 授标 → 转 PO
#   8  PO 确认 + 全额收货 20 → 库存 20、应付 100（5.00×20）
#   9  采购发票挂 PO（20×6.00 + 13% 税 = 135.60）→ 完成自动三单匹配 → 价差过账
#  10  三单匹配摘要：价差 20.00、量差 0、状态 price_diff；付款 120.00（应付净额）核销
#  11  报价单按价目表取价（10×100，5% 折扣，合计 950）→ 发出 → 接受 → 转销售订单
#  12  销售订单确认 → 出库 6 → 开票（6×95=570）→ 应收 570（账期 30 天）→ 收款核销
#  13  POS：建终端/开班 100 → 现金收银（2×100 九折 + 13% 税 = 203.40，找零 46.60）
#  14  POS：终端价目表自动取价（10×95=950，微信）→ 小票文本 → 班结（现金抽屉 303.40，短款 3.40）
#  15  销售员佣金：5% 回款规则 → 佣金单 2036-03 计算 28.50 → 生成应付；平台抽佣台账无变化
#  16  订阅：月付 300 + 6% 税 → 计费开票 318 + 应收 → 暂停拒计费 → 恢复
#  17  营销渠道 / 战役 CRUD 与编号（CH / CP）
#  18  匿名访问 M3 接口 → 401
#  19  终清理（残留核验全 0）+ 取号序列还原
#
# 用法（密码只从环境变量读取，不写入仓库）：
#   export T1_PWD=...   # 租户 #1 管理员 admin
#   bash back/docs/test/m3_b2b_e2e.sh
#
# 前置：后端运行于 127.0.0.1:8020（BASE 可覆盖）。
# 隔离：脚本要求后端与 manage.py 指向同一库；建议使用临时实例：
#   cp back/db.sqlite3 /tmp/m3_b2b_e2e.sqlite3
#   SQLITE_DB_NAME=/tmp/m3_b2b_e2e.sqlite3 PYTEST_VERSION=1 \
#     back/.venv/bin/python back/manage.py runserver 127.0.0.1:8121
#   export SQLITE_DB_NAME=/tmp/m3_b2b_e2e.sqlite3 PYTEST_VERSION=1
#   BASE=http://127.0.0.1:8121 bash back/docs/test/m3_b2b_e2e.sh
#   使用隔离年度 2036 与 “M3E2E-” 前缀自建自清，中途失败可重跑。
# 兼容：macOS 自带 bash 3.2——请求体先写入变量，命令替换内不嵌套转义引号。

set -u

BASE=${BASE:-http://127.0.0.1:8020}
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
BACK_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
PY="$BACK_DIR/.venv/bin/python"
OUT=${OUT:-/tmp/m3_b2b_e2e_out}
rm -rf "$OUT" && mkdir -p "$OUT"

: "${T1_PWD:?请先 export T1_PWD（租户 #1 admin 密码）}"
T1_USER=${T1_USER:-admin}

H='Host: localhost'
J='Content-Type: application/json'
PASS=0; FAIL=0
ok(){ PASS=$((PASS+1)); echo "  [PASS] $1 = $2"; }
bad(){ FAIL=$((FAIL+1)); echo "  [FAIL] $1: 期望 $2，实际 $3"; }
ast_eq(){ if [ "$2" = "$3" ]; then ok "$1" "$3"; else bad "$1" "$2" "$3"; fi; }
ast_has(){ case "$3" in *"$2"*) ok "$1" "$3";; *) bad "$1" "包含 $2" "$3";; esac; }
jget(){ "$PY" -c "import json;d=json.load(open('$1'));print(d$2)" 2>/dev/null || true; }
jexp(){ "$PY" -c "import json;d=json.load(open('$1'));print($2)" 2>/dev/null || true; }
req(){
  local name=$1 expected=$2 file=$3; shift 3
  local code
  code=$(curl -s -o "$file" -w '%{http_code}' "$@")
  ast_eq "$name" "$expected" "$code"
}

# 菜单树断言：mcheck route /path | keys 权限键...
mcheck(){
  "$PY" - "$OUT/menu.json" "$@" <<'PYEOF' 2>/dev/null || true
import json, sys
d = json.load(open(sys.argv[1]))
def flat(ns):
    out = []
    for n in ns:
        out.append(n); out.extend(flat(n.get('children') or []))
    return out
nodes = flat(d['results'])
routes = {n['route_path'] for n in nodes}
keys = set(d['permission_keys'])
mode = sys.argv[2]
if mode == 'route':
    print('YES' if sys.argv[3] in routes else 'NO')
elif mode == 'keys':
    miss = [k for k in sys.argv[3:] if k not in keys]
    print('YES' if not miss else 'NO:missing=' + ','.join(miss))
PYEOF
}

# 过账 Fact 行金额断言：fact_sum <doc_type> <doc_id> <account_code> <1=借/2=贷>
fact_sum(){
  M3_DT="$1" M3_DID="$2" M3_ACC="$3" M3_SIDE="$4" "$PY" "$BACK_DIR/manage.py" shell -c "
import os
from accounting.models import Fact
f = Fact.objects.filter(doc_type=os.environ['M3_DT'], doc_id=int(os.environ['M3_DID']),
                        posting_type='actual', kind='original').order_by('-id').first()
if f is None:
    print('NA')
else:
    field = 'amount_acct_dr' if os.environ['M3_SIDE'] == '1' else 'amount_acct_cr'
    total = sum(getattr(line, field) for line in f.lines.select_related('account')
                if line.account.code == os.environ['M3_ACC'])
    print('%.2f' % total)
" 2>/dev/null | tail -1
}

cleanup_prefix(){
  "$PY" "$BACK_DIR/manage.py" shell -c "$(cat <<'PYEOF'
from django.db.models import Q
from accounting.models import Fact, Invoice, InvoiceLine, InvoicePaySchedule, Period
from finance.models import Payment, PaymentAllocate, Payable, Receivable, PaymentTerm
from partners.models import BusinessPartner
from products.models import Product, Sku
from purchase.models import PurchaseOrder, PurchaseOrderItem
from warehouse.models import (
    Cost, CostDetail, CostQueue, InOut, InOutLine, StockMovement, WarehouseGoods,
)
from sales.models import (
    Campaign, Channel, CommissionLine, CommissionRule, CommissionRun, PosOrder,
    PosOrderLine, PosPayment, PosShift, PosTerminal, Quotation, QuotationLine,
    SalesOrder, SalesOrderItem, SalesOrderLog, Subscription, SubscriptionBilling,
    SubscriptionType,
)
from procurement.models import (
    InvoiceBatch, InvoiceBatchLine, MatchInv, MatchPO, Requisition, RequisitionLine,
    RfQ, RfQInvite, RfQLine, RfQResponse, RfQResponseLine,
)
from pricing.models import (
    DiscountBreak, DiscountSchema, PriceList, PriceListVersion, ProductPrice,
)

P = 'M3E2E-'
YEAR = 2036

partner_ids = list(BusinessPartner.objects.filter(name__startswith=P).values_list('id', flat=True))
product_ids = list(Product.objects.filter(title__startswith=P).values_list('id', flat=True))
sku_ids = list(Sku.objects.filter(product__title__startswith=P).values_list('id', flat=True))
invoices = Invoice.objects.filter(Q(partner__name__startswith=P) | Q(doc_date__year=YEAR))
invoice_ids = list(invoices.values_list('id', flat=True))
payments = Payment.objects.filter(Q(partner__name__startswith=P) | Q(doc_date__year=YEAR))
payment_ids = list(payments.values_list('id', flat=True))
inouts = InOut.objects.filter(
    Q(partner__name__startswith=P) | Q(description__contains=P) | Q(doc_date__year=YEAR)
)
inout_ids = list(inouts.values_list('id', flat=True))
terminals = PosTerminal.objects.filter(name__startswith=P)
terminal_ids = list(terminals.values_list('id', flat=True))
pos_orders = PosOrder.objects.filter(
    Q(terminal_id__in=terminal_ids) | Q(customer__name__startswith=P)
)
pos_order_ids = list(pos_orders.values_list('id', flat=True))
commission_runs = CommissionRun.objects.filter(note__startswith=P)
commission_payable_ids = list(
    commission_runs.exclude(payable_id=None).values_list('payable_id', flat=True)
)

Fact.objects.filter(doc_type='invoice', doc_id__in=invoice_ids).delete()
Fact.objects.filter(doc_type='payment', doc_id__in=payment_ids).delete()
Fact.objects.filter(doc_type='inout', doc_id__in=inout_ids).delete()
MatchInv.objects.filter(invoice_line__invoice_id__in=invoice_ids).delete()
MatchPO.objects.filter(invoice_line__invoice_id__in=invoice_ids).delete()
InvoiceBatchLine.objects.filter(
    Q(batch__partner__name__startswith=P) | Q(invoice_id__in=invoice_ids)
).delete()
InvoiceBatch.objects.filter(partner__name__startswith=P).delete()
InvoicePaySchedule.objects.filter(invoice_id__in=invoice_ids).delete()
PosPayment.objects.filter(order_id__in=pos_order_ids).delete()
PosOrderLine.objects.filter(order_id__in=pos_order_ids).delete()
PosOrder.objects.filter(id__in=pos_order_ids).delete()
PosShift.objects.filter(terminal_id__in=terminal_ids).delete()
PosTerminal.objects.filter(id__in=terminal_ids).delete()
PaymentAllocate.objects.filter(
    Q(payment_id__in=payment_ids) | Q(receivable__partner__name__startswith=P)
    | Q(payable__partner__name__startswith=P) | Q(payable_id__in=commission_payable_ids)
).delete()
Payment.objects.filter(id__in=payment_ids).delete()
CommissionLine.objects.filter(
    Q(run__note__startswith=P) | Q(invoice_id__in=invoice_ids)
).delete()
CommissionRun.objects.filter(note__startswith=P).delete()
CommissionRule.objects.filter(name__startswith=P).delete()
SubscriptionBilling.objects.filter(subscription__partner__name__startswith=P).delete()
Subscription.objects.filter(partner__name__startswith=P).delete()
SubscriptionType.objects.filter(name__startswith=P).delete()
Campaign.objects.filter(name__startswith=P).delete()
Channel.objects.filter(name__startswith=P).delete()
Receivable.objects.filter(partner__name__startswith=P).delete()
Payable.objects.filter(
    Q(partner__name__startswith=P) | Q(id__in=commission_payable_ids)
).delete()
InvoiceLine.objects.filter(invoice_id__in=invoice_ids).delete()
Invoice.objects.filter(id__in=invoice_ids).delete()
SalesOrderLog.objects.filter(order__partner__name__startswith=P).delete()
SalesOrderItem.objects.filter(order__partner__name__startswith=P).delete()
SalesOrder.objects.filter(partner__name__startswith=P).delete()
QuotationLine.objects.filter(quotation__partner__name__startswith=P).delete()
Quotation.objects.filter(partner__name__startswith=P).delete()
RfQResponseLine.objects.filter(response__rfq__note__startswith=P).delete()
RfQResponse.objects.filter(rfq__note__startswith=P).delete()
RfQInvite.objects.filter(rfq__note__startswith=P).delete()
RfQLine.objects.filter(rfq__note__startswith=P).delete()
RfQ.objects.filter(note__startswith=P).delete()
RequisitionLine.objects.filter(requisition__note__startswith=P).delete()
Requisition.objects.filter(note__startswith=P).delete()
PurchaseOrderItem.objects.filter(order__partner__name__startswith=P).delete()
PurchaseOrder.objects.filter(partner__name__startswith=P).delete()
InOutLine.objects.filter(inout_id__in=inout_ids).delete()
InOut.objects.filter(id__in=inout_ids).delete()
CostDetail.objects.filter(cost__sku_id__in=sku_ids).delete()
CostQueue.objects.filter(cost__sku_id__in=sku_ids).delete()
Cost.objects.filter(sku_id__in=sku_ids).delete()
StockMovement.objects.filter(sku_id__in=sku_ids).delete()
WarehouseGoods.objects.filter(sku_id__in=sku_ids).delete()
ProductPrice.objects.filter(sku_id__in=sku_ids).delete()
PriceListVersion.objects.filter(price_list__code__startswith=P).delete()
PriceList.objects.filter(code__startswith=P).delete()
DiscountBreak.objects.filter(schema__code__startswith=P).delete()
DiscountSchema.objects.filter(code__startswith=P).delete()
PaymentTerm.objects.filter(code__startswith=P).delete()
Sku.objects.filter(id__in=sku_ids).delete()
Product.objects.filter(id__in=product_ids).delete()
BusinessPartner.objects.filter(id__in=partner_ids).delete()
Period.objects.filter(year=YEAR).delete()

left = (
    Invoice.objects.filter(Q(partner__name__startswith=P) | Q(doc_date__year=YEAR)).count(),
    Payment.objects.filter(Q(partner__name__startswith=P) | Q(doc_date__year=YEAR)).count(),
    Receivable.objects.filter(partner__name__startswith=P).count(),
    Payable.objects.filter(partner__name__startswith=P).count(),
    InOut.objects.filter(
        Q(partner__name__startswith=P) | Q(description__contains=P) | Q(doc_date__year=YEAR)
    ).count(),
    PurchaseOrder.objects.filter(partner__name__startswith=P).count(),
    Requisition.objects.filter(note__startswith=P).count(),
    RfQ.objects.filter(note__startswith=P).count(),
    Quotation.objects.filter(partner__name__startswith=P).count(),
    SalesOrder.objects.filter(partner__name__startswith=P).count(),
    PosOrder.objects.filter(terminal__name__startswith=P).count(),
    PosTerminal.objects.filter(name__startswith=P).count(),
    CommissionRun.objects.filter(note__startswith=P).count(),
    Subscription.objects.filter(partner__name__startswith=P).count(),
    Channel.objects.filter(name__startswith=P).count(),
    Campaign.objects.filter(name__startswith=P).count(),
    PriceList.objects.filter(code__startswith=P).count(),
    DiscountSchema.objects.filter(code__startswith=P).count(),
    PaymentTerm.objects.filter(code__startswith=P).count(),
    Product.objects.filter(title__startswith=P).count(),
    Sku.objects.filter(product__title__startswith=P).count(),
    BusinessPartner.objects.filter(name__startswith=P).count(),
    Period.objects.filter(year=YEAR).count(),
)
print('LEFTOVER=' + '/'.join(str(n) for n in left))
PYEOF
)" 2>&1 | grep LEFTOVER | tail -1
}

seq_capture(){
  "$PY" "$BACK_DIR/manage.py" shell -c "
import json
from core.models import NumberRule
print('SEQJSON=' + json.dumps({r.biz_type: r.seq for r in NumberRule.objects.all()}))
" 2>&1 | grep '^SEQJSON=' | sed 's/^SEQJSON=//' > "$OUT/seq_before.json"
}

seq_restore(){
  if [ ! -s "$OUT/seq_before.json" ]; then echo "SEQRESTORED=0"; return; fi
  "$PY" "$BACK_DIR/manage.py" shell -c "
import json
from core.models import NumberRule
data = json.load(open('$OUT/seq_before.json'))
for biz, seq in data.items():
    NumberRule.objects.filter(biz_type=biz).update(seq=seq)
print('SEQRESTORED=%d' % len(data))
" 2>&1 | grep SEQRESTORED | tail -1
}

echo "== 0. 预清理（隔离年度 2036） =="
CLEANOUT=$(cleanup_prefix); echo "  $CLEANOUT"
seq_capture
ast_eq "取号快照" "True" "$([ -s "$OUT/seq_before.json" ] && echo True || echo False)"

echo "== 1. 登录租户 #1 与 CSRF =="
BODY=$(printf '{"username":"%s","password":"%s"}' "$T1_USER" "$T1_PWD")
req "租户登录" 200 "$OUT/login.json" -X POST "$BASE/api/auth/login/" -H "$H" -H "$J" -c "$OUT/cookie.txt" -d "$BODY"
CSRF=$(awk '$6=="csrftoken"{print $7}' "$OUT/cookie.txt")
[ -n "$CSRF" ] && ok "CSRF token 提取" "ok" || bad "CSRF token 提取" "非空" "空"
C=( -H "$H" -b "$OUT/cookie.txt" -H "$J" -H "X-CSRFToken: $CSRF" )
req "当前用户" 200 "$OUT/me.json" "${C[@]}" "$BASE/api/auth/user/"
ADMIN_ID=$(jget "$OUT/me.json" "['id']")

echo "== 2. 菜单下发与权限键 =="
req "我的菜单树" 200 "$OUT/menu.json" "${C[@]}" "$BASE/api/roles/menus/mine/"
for route in /pricing/lists /pricing/discounts /pricing/quote /finance/payment-terms \
  /procurement/requisitions /procurement/rfqs /procurement/invoice-match \
  /procurement/invoice-batches /procurement/returns /sales/quotations /sales/orders \
  /sales/pos /sales/pos-terminals /sales/commission-rules /sales/commission-runs \
  /sales/subscription-types /sales/subscriptions /sales/campaigns /sales/channels; do
  ast_eq "菜单路由 $route" "YES" "$(mcheck route "$route")"
done
ast_eq "M3 权限键" "YES" "$(mcheck keys pricing:list:view pricing:discount:view pricing:quote:view \
  finance:payment_term:view procurement:requisition:view procurement:rfq:view \
  procurement:match:view procurement:batch:view procurement:return:create \
  sales:quotation:view sales:order:view sales:terminal:view sales:pos:view \
  sales:commission_rule:view sales:commission_run:view sales:subscription_type:view \
  sales:subscription:view sales:campaign:view sales:channel:view)"

echo "== 3. 生成 2036 年度期间 =="
req "生成 2036 期间" 201 "$OUT/p2036.json" -X POST "$BASE/api/accounting/periods/ensure-year/" "${C[@]}" -d '{"year":2036}'
ast_eq "2036 新建 12 期" 12 "$(jget "$OUT/p2036.json" "['created']")"
req "2036 期间幂等" 200 "$OUT/p2036b.json" -X POST "$BASE/api/accounting/periods/ensure-year/" "${C[@]}" -d '{"year":2036}'
ast_eq "2036 重复生成 0" 0 "$(jget "$OUT/p2036b.json" "['created']")"

echo "== 4. 夹具 =="
STAMP=$(date +%s)
BODY=$(printf '{"type":"customer","name":"M3E2E-客户-%s","credit_days":30}' "$STAMP")
req "创建客户" 201 "$OUT/customer.json" -X POST "$BASE/api/partners/create/" "${C[@]}" -d "$BODY"
CUST=$(jget "$OUT/customer.json" "['id']")
BODY=$(printf '{"type":"supplier","name":"M3E2E-供应商A-%s","credit_days":30}' "$STAMP")
req "创建供应商 A" 201 "$OUT/sup_a.json" -X POST "$BASE/api/partners/create/" "${C[@]}" -d "$BODY"
SUP_A=$(jget "$OUT/sup_a.json" "['id']")
BODY=$(printf '{"type":"supplier","name":"M3E2E-供应商B-%s","credit_days":30}' "$STAMP")
req "创建供应商 B" 201 "$OUT/sup_b.json" -X POST "$BASE/api/partners/create/" "${C[@]}" -d "$BODY"
SUP_B=$(jget "$OUT/sup_b.json" "['id']")
BODY=$(printf '{"title":"M3E2E-商品A-%s","summary":"m3 e2e","content":"<p>e2e</p>","status":"published","material_type":"raw","has_specs":false,"price":"100.00","categories":[],"tags":[]}' "$STAMP")
req "创建商品 A" 201 "$OUT/product_a.json" -X POST "$BASE/api/products/create/" "${C[@]}" -d "$BODY"
PID_A=$(jget "$OUT/product_a.json" "['id']")
SKU_A=$(jget "$OUT/product_a.json" "['skus'][0]['id']")
BODY=$(printf '{"title":"M3E2E-商品B-%s","summary":"m3 sub","content":"<p>sub</p>","status":"published","material_type":"finished","has_specs":false,"price":"300.00","categories":[],"tags":[]}' "$STAMP")
req "创建商品 B" 201 "$OUT/product_b.json" -X POST "$BASE/api/products/create/" "${C[@]}" -d "$BODY"
PID_B=$(jget "$OUT/product_b.json" "['id']")
req "仓库列表" 200 "$OUT/wh.json" "${C[@]}" "$BASE/api/warehouse/list/"
WHID=$(jget "$OUT/wh.json" "['results'][0]['id']")
req "币种列表" 200 "$OUT/cur.json" "${C[@]}" "$BASE/api/common/currencies/"
CNY=$(jexp "$OUT/cur.json" "[c['id'] for c in d['results'] if c['code']=='CNY'][0]")
if [ -z "$CUST" ] || [ -z "$SUP_A" ] || [ -z "$SUP_B" ] || [ -z "$SKU_A" ] || [ -z "$WHID" ] || [ -z "$CNY" ]; then
  bad "夹具 id 齐全" "customer/supplierA/supplierB/sku/warehouse/cny" "CUST=$CUST SUP_A=$SUP_A SUP_B=$SUP_B SKU=$SKU_A WH=$WHID CNY=$CNY"
else
  ok "夹具就绪" "CUST=$CUST SUP_A=$SUP_A SUP_B=$SUP_B SKU=$SKU_A WH=$WHID CNY=$CNY"
fi
BODY=$(printf '{"code":"M3E2E-T30","name":"M3E2E-30天2%%","net_days":30,"discount_days":10,"discount_percent":"2"}')
req "创建账期" 201 "$OUT/term.json" -X POST "$BASE/api/finance/payment-terms/create/" "${C[@]}" -d "$BODY"
TERM=$(jget "$OUT/term.json" "['id']")
ast_has "账期标签" "30 天" "$(jget "$OUT/term.json" "['label']")"
BODY='{"code":"M3E2E-DS","name":"M3E2E-阶梯5","schema_type":"tiered"}'
req "创建折扣方案" 201 "$OUT/schema.json" -X POST "$BASE/api/pricing/discount-schemas/create/" "${C[@]}" -d "$BODY"
SCHEMA=$(jget "$OUT/schema.json" "['id']")
BODY='{"seq":1,"min_qty":"10","max_qty":"100","discount_percent":"5"}'
req "创建折扣档 10+ 5%" 201 "$OUT/break.json" -X POST "$BASE/api/pricing/discount-schemas/$SCHEMA/breaks/create/" "${C[@]}" -d "$BODY"
BODY=$(printf '{"code":"M3E2E-PL","name":"M3E2E-销售价目表","list_type":"sales","currency":%s,"discount_schema":%s,"priority":100}' "$CNY" "$SCHEMA")
req "创建价目表" 201 "$OUT/pl.json" -X POST "$BASE/api/pricing/lists/create/" "${C[@]}" -d "$BODY"
PL=$(jget "$OUT/pl.json" "['id']")
BODY='{"version_no":1,"valid_from":"2036-01-01","valid_to":"2036-12-31","pricing_mode":"fixed"}'
req "创建价目表版本" 201 "$OUT/plv.json" -X POST "$BASE/api/pricing/lists/$PL/versions/create/" "${C[@]}" -d "$BODY"
PLV=$(jget "$OUT/plv.json" "['id']")
BODY=$(printf '{"sku":%s,"min_qty":"0","price":"100.000000"}' "$SKU_A")
req "维护商品价 100" 201 "$OUT/price.json" -X POST "$BASE/api/pricing/versions/$PLV/prices/" "${C[@]}" -d "$BODY"

echo "== 5. 取价（基础价 100 + 阶梯 5% → 95） =="
req "快速报价 qty=10" 200 "$OUT/quote.json" "${C[@]}" "$BASE/api/pricing/quote/?sku_id=$SKU_A&qty=10&list_type=sales&date=2036-03-01&partner_id=$CUST"
ast_eq "取价基础价 100" 100.0 "$(jexp "$OUT/quote.json" "float(d['base_price'])")"
ast_eq "取价折扣 5%" 5.0 "$(jexp "$OUT/quote.json" "float(d['discount_percent'])")"
ast_eq "取价最终价 95" 95.0 "$(jexp "$OUT/quote.json" "float(d['final_price'])")"
ast_eq "取价命中测试价目表" "M3E2E-PL" "$(jget "$OUT/quote.json" "['price_list_code']")"

echo "== 6. 采购申请 PR → 转采购单 =="
BODY=$(printf '{"warehouse_id":%s,"partner_id":%s,"required_date":"2036-03-15","note":"M3E2E-PR","items":[{"sku_id":%s,"quantity":"20","estimated_price":"5.00"}]}' "$WHID" "$SUP_A" "$SKU_A")
req "创建采购申请" 201 "$OUT/pr.json" -X POST "$BASE/api/procurement/requisitions/create/" "${C[@]}" -d "$BODY"
PRID=$(jget "$OUT/pr.json" "['id']")
ast_has "PR 编号" "PR" "$(jget "$OUT/pr.json" "['code']")"
ast_eq "PR 预估 100" "100.0" "$(jexp "$OUT/pr.json" "float(d['total_estimated_amount'])")"
req "提交 PR（免审直通）" 200 "$OUT/pr_sub.json" -X POST "$BASE/api/procurement/requisitions/$PRID/submit/" "${C[@]}" -d '{}'
ast_eq "PR 已批准" "approved" "$(jget "$OUT/pr_sub.json" "['status']")"
req "PR 转采购单" 201 "$OUT/pr_conv.json" -X POST "$BASE/api/procurement/requisitions/$PRID/convert/" "${C[@]}" -d '{}'
ast_has "转单 PO 编号" "PO" "$(jget "$OUT/pr_conv.json" "['purchase_order_code']")"
ast_eq "PR 已转单" "converted" "$(jget "$OUT/pr_conv.json" "['requisition']['status']")"

echo "== 7. 询价 RFQ（两家报价 → 比价 → 授标 → 转 PO） =="
BODY=$(printf '{"warehouse_id":%s,"partner_id":%s,"required_date":"2036-03-20","note":"M3E2E-PR2","items":[{"sku_id":%s,"quantity":"20","estimated_price":"5.00"}]}' "$WHID" "$SUP_A" "$SKU_A")
req "创建询价用采购申请" 201 "$OUT/pr2.json" -X POST "$BASE/api/procurement/requisitions/create/" "${C[@]}" -d "$BODY"
PRID2=$(jget "$OUT/pr2.json" "['id']")
req "提交询价用采购申请" 200 "$OUT/pr2_sub.json" -X POST "$BASE/api/procurement/requisitions/$PRID2/submit/" "${C[@]}" -d '{}'
BODY=$(printf '{"requisition_id":%s,"supplier_ids":[%s,%s],"warehouse_id":%s,"currency_id":%s,"due_date":"2036-03-12","note":"M3E2E-RFQ"}' "$PRID2" "$SUP_A" "$SUP_B" "$WHID" "$CNY")
req "创建询价单" 201 "$OUT/rfq.json" -X POST "$BASE/api/procurement/rfqs/create/" "${C[@]}" -d "$BODY"
RFQ=$(jget "$OUT/rfq.json" "['id']")
RFQ_LINE=$(jget "$OUT/rfq.json" "['lines'][0]['id']")
ast_eq "询价行数量 20" "20.0000" "$(jget "$OUT/rfq.json" "['lines'][0]['quantity']")"
req "发送询价" 200 "$OUT/rfq_sent.json" -X POST "$BASE/api/procurement/rfqs/$RFQ/send/" "${C[@]}" -d '{}'
ast_eq "询价已发送" "sent" "$(jget "$OUT/rfq_sent.json" "['status']")"
BODY=$(printf '{"partner_id":%s,"items":[{"rfq_line_id":%s,"unit_price":"5.00","lead_time_days":3}]}' "$SUP_A" "$RFQ_LINE")
req "录入供应商 A 报价 5.00" 201 "$OUT/rsp_a.json" -X POST "$BASE/api/procurement/rfqs/$RFQ/responses/" "${C[@]}" -d "$BODY"
RSP_A=$(jget "$OUT/rsp_a.json" "['id']")
BODY=$(printf '{"partner_id":%s,"items":[{"rfq_line_id":%s,"unit_price":"6.00","lead_time_days":5}]}' "$SUP_B" "$RFQ_LINE")
req "录入供应商 B 报价 6.00" 201 "$OUT/rsp_b.json" -X POST "$BASE/api/procurement/rfqs/$RFQ/responses/" "${C[@]}" -d "$BODY"
RSP_B=$(jget "$OUT/rsp_b.json" "['id']")
req "提交报价 A" 200 "$OUT/rsp_a_sub.json" -X POST "$BASE/api/procurement/rfqs/$RFQ/responses/$RSP_A/submit/" "${C[@]}" -d '{}'
req "提交报价 B" 200 "$OUT/rsp_b_sub.json" -X POST "$BASE/api/procurement/rfqs/$RFQ/responses/$RSP_B/submit/" "${C[@]}" -d '{}'
req "比价" 200 "$OUT/compare.json" "${C[@]}" "$BASE/api/procurement/rfqs/$RFQ/compare/"
ast_eq "最优报价为供应商 A" 5.0 "$(jexp "$OUT/compare.json" "float(d['lines'][0]['quotes'][0]['unit_price'])")"
BODY=$(printf '{"response_id":%s}' "$RSP_A")
req "授标供应商 A" 200 "$OUT/award.json" -X POST "$BASE/api/procurement/rfqs/$RFQ/award/" "${C[@]}" -d "$BODY"
ast_eq "询价已授标" "awarded" "$(jget "$OUT/award.json" "['status']")"
req "询价转采购单" 201 "$OUT/rfq_conv.json" -X POST "$BASE/api/procurement/rfqs/$RFQ/convert/" "${C[@]}" -d '{}'
POID=$(jget "$OUT/rfq_conv.json" "['purchase_order_id']")

echo "== 8. PO 确认 + 收货 20 =="
req "确认采购单" 200 "$OUT/po_c.json" -X PUT "$BASE/api/purchase/orders/$POID/confirm/" "${C[@]}"
ast_eq "采购金额 100" "100.00" "$(jget "$OUT/po_c.json" "['total_amount']")"
PO_ITEM=$(jget "$OUT/po_c.json" "['items'][0]['id']")
BODY=$(printf '{"items":[{"item_id":%s,"quantity":20}]}' "$PO_ITEM")
req "全额收货 20" 200 "$OUT/po_r.json" -X POST "$BASE/api/purchase/orders/$POID/receive/" "${C[@]}" -d "$BODY"
ast_eq "采购单已收货" "received" "$(jget "$OUT/po_r.json" "['status']")"
req "商品库存 20" 200 "$OUT/pd1.json" "${C[@]}" "$BASE/api/products/$PID_A/"
ast_eq "库存数量 20" "20" "$(jget "$OUT/pd1.json" "['stock']")"
req "应付列表" 200 "$OUT/ap1.json" "${C[@]}" "$BASE/api/finance/payables/?partner_id=$SUP_A"
ast_eq "应付 100（5×20）" "100.00" "$(jget "$OUT/ap1.json" "['results'][0]['amount']")"
PAYABLE=$(jget "$OUT/ap1.json" "['results'][0]['id']")

echo "== 9. 采购发票挂 PO（20×6 + 13% 税 = 135.60） =="
BODY=$(printf '{"direction":"purchase","doc_date":"2036-03-14","partner":%s,"currency":%s,"conversion_rate":"1","description":"M3E2E-PI","purchase_order":%s,"payment_term":%s,"partner_ref":"M3E2E-INV-1","lines":[{"product":%s,"sku":%s,"quantity":"20","unit_price":"6.00","tax_rate":"0.13","purchase_order_item":%s}]}' "$SUP_A" "$CNY" "$POID" "$TERM" "$PID_A" "$SKU_A" "$PO_ITEM")
req "创建采购发票" 201 "$OUT/pi.json" -X POST "$BASE/api/accounting/invoices/create/" "${C[@]}" -d "$BODY"
PI=$(jget "$OUT/pi.json" "['id']")
ast_eq "发票合计 135.60" "135.60" "$(jget "$OUT/pi.json" "['total_amount']")"
ast_eq "发票账期快照" "M3E2E-30天2%" "$(jget "$OUT/pi.json" "['payment_term_name']")"
req "采购发票完成过账" 200 "$OUT/pi_done.json" -X POST "$BASE/api/accounting/invoices/$PI/action/" "${C[@]}" -d '{"action":"complete"}'
ast_eq "发票已完成" "CO" "$(jget "$OUT/pi_done.json" "['doc_status']")"
ast_eq "发票已过账" "Y" "$(jget "$OUT/pi_done.json" "['posted']")"
ast_eq "付款计划到期日" "2036-04-13" "$(jget "$OUT/pi_done.json" "['pay_schedules'][0]['due_date']")"
ast_eq "付款计划金额" "135.60" "$(jget "$OUT/pi_done.json" "['pay_schedules'][0]['amount']")"
ast_eq "价差分录 借 1404" "20.00" "$(fact_sum invoice "$PI" 1404 1)"
ast_eq "GRIR 冲暂估 借 220202" "100.00" "$(fact_sum invoice "$PI" 220202 1)"
ast_eq "进项税 借 22210101" "15.60" "$(fact_sum invoice "$PI" 22210101 1)"
ast_eq "应付 贷 220201" "135.60" "$(fact_sum invoice "$PI" 220201 2)"

echo "== 10. 三单匹配摘要 + 付款核销 =="
req "匹配摘要 GET" 200 "$OUT/match.json" "${C[@]}" "$BASE/api/procurement/invoices/$PI/match/"
ast_eq "匹配状态价差" "price_diff" "$(jget "$OUT/match.json" "['po'][0]['status']")"
ast_eq "价差金额 20" "20.00" "$(jget "$OUT/match.json" "['po'][0]['price_diff_amount']")"
ast_eq "量差 0" "0.0000" "$(jget "$OUT/match.json" "['po'][0]['quantity_diff']")"
req "匹配重跑" 200 "$OUT/match_run.json" -X POST "$BASE/api/procurement/invoices/$PI/match/" "${C[@]}" -d '{}'
ast_eq "匹配行 1" 1 "$(jget "$OUT/match_run.json" "['summary']['line_count']")"
BODY=$(printf '{"direction":"pay","partner":%s,"amount":"120.00","method":"bank","doc_date":"2036-03-15","reference":"M3E2E-PAY","allocations":[{"payable":%s,"amount":"120.00"}]}' "$SUP_A" "$PAYABLE")
req "登记付款核销应付" 201 "$OUT/pay.json" -X POST "$BASE/api/finance/payments/" "${C[@]}" -d "$BODY"
ast_eq "付款已过账" "Y" "$(jget "$OUT/pay.json" "['posted']")"
ast_eq "付款核销 120（应付净额，税额单列）" "120.00" "$(jget "$OUT/pay.json" "['allocated_amount']")"
req "应付已付清" 200 "$OUT/ap_done.json" "${C[@]}" "$BASE/api/finance/payables/$PAYABLE/"
ast_eq "应付状态 paid" "paid" "$(jget "$OUT/ap_done.json" "['status']")"

echo "== 11. 报价单（取价 + 折扣）→ 销售订单 =="
BODY=$(printf '{"partner_id":%s,"doc_date":"2036-03-16","valid_until":"2036-04-15","currency_id":%s,"price_list_id":%s,"payment_term_id":%s,"salesperson_id":%s,"warehouse_id":%s,"lines":[{"sku_id":%s,"quantity":"10"}]}' "$CUST" "$CNY" "$PL" "$TERM" "$ADMIN_ID" "$WHID" "$SKU_A")
req "创建报价单（不填单价）" 201 "$OUT/qt.json" -X POST "$BASE/api/sales/quotations/create/" "${C[@]}" -d "$BODY"
QT=$(jget "$OUT/qt.json" "['id']")
ast_eq "报价单价取 100" "100.000000" "$(jget "$OUT/qt.json" "['lines'][0]['unit_price']")"
ast_eq "报价折扣 5%" "5.0000" "$(jget "$OUT/qt.json" "['lines'][0]['discount_percent']")"
ast_eq "报价合计 950" "950.00" "$(jget "$OUT/qt.json" "['total_amount']")"
req "报价发出" 200 "$OUT/qt_sent.json" -X PUT "$BASE/api/sales/quotations/$QT/send/" "${C[@]}"
ast_eq "报价已发出" "sent" "$(jget "$OUT/qt_sent.json" "['status']")"
req "报价接受" 200 "$OUT/qt_ok.json" -X PUT "$BASE/api/sales/quotations/$QT/accept/" "${C[@]}"
ast_eq "报价已接受" "accepted" "$(jget "$OUT/qt_ok.json" "['status']")"
BODY=$(printf '{"warehouse_id":%s,"order_date":"2036-03-16"}' "$WHID")
req "报价转销售订单" 201 "$OUT/so.json" -X POST "$BASE/api/sales/quotations/$QT/convert/" "${C[@]}" -d "$BODY"
SO=$(jget "$OUT/so.json" "['id']")
SO_ITEM=$(jget "$OUT/so.json" "['items'][0]['id']")
ast_eq "订单来源 quotation" "quotation" "$(jget "$OUT/so.json" "['source_type']")"
ast_eq "订单合计 950" "950.00" "$(jget "$OUT/so.json" "['total_amount']")"
ast_eq "订单销售员" "$T1_USER" "$(jget "$OUT/so.json" "['salesperson_name']")"

echo "== 12. 订单确认 → 出库 6 → 开票 570 → 收款核销 =="
req "确认销售订单" 200 "$OUT/so_c.json" -X PUT "$BASE/api/sales/orders/$SO/confirm/" "${C[@]}"
ast_eq "订单已确认" "confirmed" "$(jget "$OUT/so_c.json" "['status']")"
BODY=$(printf '{"warehouse_id":%s,"doc_date":"2036-03-18","items":[{"item_id":%s,"quantity":"6"}]}' "$WHID" "$SO_ITEM")
req "部分出库 6" 200 "$OUT/so_d.json" -X POST "$BASE/api/sales/orders/$SO/deliver/" "${C[@]}" -d "$BODY"
ast_eq "订单部分出库" "partial_delivered" "$(jget "$OUT/so_d.json" "['status']")"
BODY=$(printf '{"doc_date":"2036-03-18","items":[{"item_id":%s,"quantity":"6"}]}' "$SO_ITEM")
req "销售开票 6" 201 "$OUT/so_i.json" -X POST "$BASE/api/sales/orders/$SO/invoice/" "${C[@]}" -d "$BODY"
ast_eq "发票合计 570" "570.00" "$(jget "$OUT/so_i.json" "['invoice']['total_amount']")"
ast_eq "发票已过账" "Y" "$(jget "$OUT/so_i.json" "['invoice']['posted']")"
SI=$(jget "$OUT/so_i.json" "['invoice']['id']")
req "开票后商品" 200 "$OUT/pd1b.json" "${C[@]}" "$BASE/api/products/$PID_A/"
ast_eq "开票后库存 14" "14" "$(jget "$OUT/pd1b.json" "['stock']")"
req "销售发票分录 收入 贷 6001" 200 "$OUT/si.json" "${C[@]}" "$BASE/api/accounting/invoices/$SI/"
ast_eq "销项税 贷 22210102" "0.00" "$(fact_sum invoice "$SI" 22210102 2)"
req "应收列表" 200 "$OUT/ar1.json" "${C[@]}" "$BASE/api/finance/receivables/?partner_id=$CUST"
ast_eq "应收 570" "570.00" "$(jget "$OUT/ar1.json" "['results'][0]['amount']")"
ast_eq "应收到期日" "2036-04-17" "$(jget "$OUT/ar1.json" "['results'][0]['due_date']")"
AR=$(jget "$OUT/ar1.json" "['results'][0]['id']")
BODY=$(printf '{"direction":"receive","partner":%s,"amount":"570.00","method":"bank","doc_date":"2036-03-20","reference":"M3E2E-RCV","allocations":[{"receivable":%s,"amount":"570.00"}]}' "$CUST" "$AR")
req "登记收款核销应收" 201 "$OUT/rcv.json" -X POST "$BASE/api/finance/payments/" "${C[@]}" -d "$BODY"
ast_eq "收款核销 570" "570.00" "$(jget "$OUT/rcv.json" "['allocated_amount']")"
req "应收详情" 200 "$OUT/ar_done.json" "${C[@]}" "$BASE/api/finance/receivables/$AR/"
ast_eq "应收已收清" "paid" "$(jget "$OUT/ar_done.json" "['status']")"
ast_eq "应收未收 0" "0.00" "$(jget "$OUT/ar_done.json" "['outstanding']")"

echo "== 13. POS 终端 / 开班 / 现金收银 =="
BODY=$(printf '{"code":"M3E2E-PT1","name":"M3E2E-一号收银台","warehouse_id":%s,"price_list_id":%s,"currency_id":%s}' "$WHID" "$PL" "$CNY")
req "创建 POS 终端" 201 "$OUT/terminal.json" -X POST "$BASE/api/sales/pos/terminals/create/" "${C[@]}" -d "$BODY"
TERMINAL=$(jget "$OUT/terminal.json" "['id']")
BODY=$(printf '{"terminal_id":%s,"opening_cash":"100.00"}' "$TERMINAL")
req "开班（期初 100）" 201 "$OUT/shift.json" -X POST "$BASE/api/sales/pos/shifts/open/" "${C[@]}" -d "$BODY"
SHIFT=$(jget "$OUT/shift.json" "['shift']['id']")
BODY=$(printf '{"terminal_id":%s,"shift_id":%s,"doc_date":"2036-03-21","lines":[{"sku_id":%s,"quantity":"2","unit_price":"100","discount_percent":"10","tax_rate":"0.13"}],"payments":[{"method":"cash","amount":"203.40","tendered":"250.00"}]}' "$TERMINAL" "$SHIFT" "$SKU_A")
req "现金收银 2×100 九折 + 13% 税" 201 "$OUT/pos1.json" -X POST "$BASE/api/sales/pos/orders/checkout/" "${C[@]}" -d "$BODY"
POS1=$(jget "$OUT/pos1.json" "['id']")
ast_eq "POS 折扣金额 20" "20.00" "$(jget "$OUT/pos1.json" "['discount_amount']")"
ast_eq "POS 税额 23.40" "23.40" "$(jget "$OUT/pos1.json" "['tax_amount']")"
ast_eq "POS 合计 203.40" "203.40" "$(jget "$OUT/pos1.json" "['total_amount']")"
ast_eq "POS 找零 46.60" "46.60" "$(jget "$OUT/pos1.json" "['change_amount']")"
ast_has "POS 已出库" "IO" "$(jget "$OUT/pos1.json" "['inout_doc_no']")"
ast_has "POS 已开票" "SI" "$(jget "$OUT/pos1.json" "['invoice_doc_no']")"

echo "== 14. POS 价目表取价 / 小票 / 班结 =="
BODY=$(printf '{"terminal_id":%s,"shift_id":%s,"doc_date":"2036-03-21","lines":[{"sku_id":%s,"quantity":"10"}],"payments":[{"method":"wechat","amount":"950.00"}]}' "$TERMINAL" "$SHIFT" "$SKU_A")
req "微信收银（终端价目表 95×10）" 201 "$OUT/pos2.json" -X POST "$BASE/api/sales/pos/orders/checkout/" "${C[@]}" -d "$BODY"
ast_eq "POS 自动取价中的折扣 50" "50.00" "$(jget "$OUT/pos2.json" "['discount_amount']")"
ast_eq "POS 合计 950" "950.00" "$(jget "$OUT/pos2.json" "['total_amount']")"
curl -s -o "$OUT/receipt.txt" -H "$H" -b "$OUT/cookie.txt" "$BASE/api/sales/pos/orders/$POS1/receipt/"
ast_has "小票含单号" "小票号" "$(cat "$OUT/receipt.txt")"
ast_has "小票含合计" "203.40" "$(cat "$OUT/receipt.txt")"
ast_has "小票含找零" "46.60" "$(cat "$OUT/receipt.txt")"
req "当前班次汇总" 200 "$OUT/current.json" "${C[@]}" "$BASE/api/sales/pos/shifts/current/?terminal_id=$TERMINAL"
ast_eq "班次销售 2 笔" 2 "$(jget "$OUT/current.json" "['summary']['sales_count']")"
ast_eq "班次销售额 1153.40" "1153.40" "$(jget "$OUT/current.json" "['summary']['sales_total']")"
ast_eq "现金 203.40" "203.40" "$(jget "$OUT/current.json" "['summary']['cash_total']")"
ast_eq "非现金 950" "950.00" "$(jget "$OUT/current.json" "['summary']['non_cash_total']")"
ast_eq "应有现金 303.40" "303.40" "$(jget "$OUT/current.json" "['summary']['expected_cash']")"
BODY='{"counted_cash":"300.00"}'
req "班结（实点 300）" 200 "$OUT/shift_close.json" -X POST "$BASE/api/sales/pos/shifts/$SHIFT/close/" "${C[@]}" -d "$BODY"
ast_eq "班次已关闭" "closed" "$(jget "$OUT/shift_close.json" "['shift']['status']")"
ast_eq "长短款 -3.40" "-3.40" "$(jget "$OUT/shift_close.json" "['shift']['cash_difference']")"

echo "== 15. 销售员佣金（5% 回款）与平台抽佣隔离 =="
SETTLE_BEFORE=$("$PY" "$BACK_DIR/manage.py" shell -c "
from settlement.models import CommissionRule, Settlement, SettlementEntry
print('SETTLE=%d/%d/%d' % (CommissionRule.objects.count(), Settlement.objects.count(), SettlementEntry.objects.count()))
" 2>&1 | grep '^SETTLE=' | tail -1)
BODY=$(printf '{"name":"M3E2E-销售5%%","salesperson_id":%s,"basis":"collection","rate":"5","priority":1}' "$ADMIN_ID")
req "创建佣金规则 5%" 201 "$OUT/crule.json" -X POST "$BASE/api/sales/commission-rules/create/" "${C[@]}" -d "$BODY"
BODY=$(printf '{"salesperson_id":%s,"basis":"collection","period_start":"2036-03-01","period_end":"2036-03-31","note":"M3E2E-RUN"}' "$ADMIN_ID")
req "创建佣金单" 201 "$OUT/crun.json" -X POST "$BASE/api/sales/commission-runs/create/" "${C[@]}" -d "$BODY"
CRUN=$(jget "$OUT/crun.json" "['id']")
ast_has "佣金单编号" "CM" "$(jget "$OUT/crun.json" "['code']")"
req "计算佣金" 200 "$OUT/ccalc.json" -X POST "$BASE/api/sales/commission-runs/$CRUN/calculate/" "${C[@]}" -d '{}'
ast_eq "佣金基数 570" "570.00" "$(jget "$OUT/ccalc.json" "['total_base']")"
ast_eq "佣金 28.50" "28.50" "$(jget "$OUT/ccalc.json" "['total_amount']")"
ast_eq "佣金明细 1 行" 1 "$(jexp "$OUT/ccalc.json" "len(d['lines'])")"
req "佣金生成应付" 200 "$OUT/cpost.json" -X POST "$BASE/api/sales/commission-runs/$CRUN/post/" "${C[@]}" -d '{}'
ast_eq "佣金单已过账" "posted" "$(jget "$OUT/cpost.json" "['status']")"
ast_has "佣金应付单号" "AP" "$(jget "$OUT/cpost.json" "['payable_code']")"
SETTLE_AFTER=$("$PY" "$BACK_DIR/manage.py" shell -c "
from settlement.models import CommissionRule, Settlement, SettlementEntry
print('SETTLE=%d/%d/%d' % (CommissionRule.objects.count(), Settlement.objects.count(), SettlementEntry.objects.count()))
" 2>&1 | grep '^SETTLE=' | tail -1)
ast_eq "平台抽佣台账不受影响" "$SETTLE_BEFORE" "$SETTLE_AFTER"

echo "== 16. 订阅：计费开票 + 暂停/恢复 =="
BODY=$(printf '{"name":"M3E2E-月付服务","product_id":%s,"period_unit":"month","period_count":1,"price":"300.00","tax_rate":"0.06"}' "$PID_B")
req "创建订阅类型" 201 "$OUT/stype.json" -X POST "$BASE/api/sales/subscription-types/create/" "${C[@]}" -d "$BODY"
STYPE=$(jget "$OUT/stype.json" "['id']")
TODAY=$(date +%Y-%m-%d)
BODY=$(printf '{"partner_id":%s,"subscription_type_id":%s,"start_date":"%s","quantity":"1","auto_renew":true}' "$CUST" "$STYPE" "$TODAY")
req "创建订阅" 201 "$OUT/sub.json" -X POST "$BASE/api/sales/subscriptions/create/" "${C[@]}" -d "$BODY"
SUB=$(jget "$OUT/sub.json" "['id']")
ast_has "订阅编号" "SUB" "$(jget "$OUT/sub.json" "['code']")"
req "订阅计费一期" 200 "$OUT/sub_bill.json" -X POST "$BASE/api/sales/subscriptions/$SUB/bill/" "${C[@]}" -d '{}'
ast_eq "计费不含税 300" "300.00" "$(jget "$OUT/sub_bill.json" "['billing']['amount']")"
ast_eq "计费税额 18" "18.00" "$(jget "$OUT/sub_bill.json" "['billing']['tax_amount']")"
ast_eq "计费合计 318" "318.00" "$(jget "$OUT/sub_bill.json" "['billing']['total_amount']")"
ast_eq "计费已开票" "invoiced" "$(jget "$OUT/sub_bill.json" "['billing']['status']")"
req "订阅计费记录" 200 "$OUT/sub_billings.json" "${C[@]}" "$BASE/api/sales/subscriptions/$SUB/billings/"
ast_eq "计费记录 1 条" 1 "$(jget "$OUT/sub_billings.json" "['count']")"
req "暂停订阅" 200 "$OUT/sub_pause.json" -X POST "$BASE/api/sales/subscriptions/$SUB/pause/" "${C[@]}" -d '{}'
ast_eq "订阅已暂停" "paused" "$(jget "$OUT/sub_pause.json" "['status']")"
req "暂停后计费被拒" 400 "$OUT/sub_bill2.json" -X POST "$BASE/api/sales/subscriptions/$SUB/bill/" "${C[@]}" -d '{}'
req "恢复订阅" 200 "$OUT/sub_resume.json" -X POST "$BASE/api/sales/subscriptions/$SUB/resume/" "${C[@]}" -d '{}'
ast_eq "订阅已恢复" "active" "$(jget "$OUT/sub_resume.json" "['status']")"

echo "== 17. 营销渠道 / 战役 =="
BODY=$(printf '{"name":"M3E2E-渠道-%s","channel_type":"douyin"}' "$STAMP")
req "创建营销渠道" 201 "$OUT/channel.json" -X POST "$BASE/api/sales/channels/create/" "${C[@]}" -d "$BODY"
CHANNEL=$(jget "$OUT/channel.json" "['id']")
ast_has "渠道编号 CH" "CH" "$(jget "$OUT/channel.json" "['code']")"
BODY=$(printf '{"name":"M3E2E-战役-%s","channel_id":%s,"status":"planned","start_date":"2036-04-01","end_date":"2036-04-30","budget":"5000.00"}' "$STAMP" "$CHANNEL")
req "创建营销战役" 201 "$OUT/campaign.json" -X POST "$BASE/api/sales/campaigns/create/" "${C[@]}" -d "$BODY"
CAMPAIGN=$(jget "$OUT/campaign.json" "['id']")
ast_has "战役编号 CP" "CP" "$(jget "$OUT/campaign.json" "['code']")"
ast_eq "战役渠道" "M3E2E-渠道-$STAMP" "$(jget "$OUT/campaign.json" "['channel_name']")"
BODY='{"status":"active"}'
req "战役开始" 200 "$OUT/campaign_on.json" -X PUT "$BASE/api/sales/campaigns/$CAMPAIGN/update/" "${C[@]}" -d "$BODY"
ast_eq "战役进行中" "active" "$(jget "$OUT/campaign_on.json" "['status']")"

echo "== 18. 匿名访问 M3 接口 =="
A=( -H "$H" -H "$J" )
req "匿名价目表" 401 "$OUT/anon1.json" "${A[@]}" "$BASE/api/pricing/lists/"
req "匿名采购申请" 401 "$OUT/anon2.json" "${A[@]}" "$BASE/api/procurement/requisitions/"
req "匿名销售订单" 401 "$OUT/anon3.json" "${A[@]}" "$BASE/api/sales/orders/"
req "匿名 POS 收银" 401 "$OUT/anon4.json" "${A[@]}" "$BASE/api/sales/pos/orders/checkout/" -X POST -d '{}'

echo "== 19. 终清理 + 取号序列还原 =="
req "终态库存 2" 200 "$OUT/pd2.json" "${C[@]}" "$BASE/api/products/$PID_A/"
ast_eq "库存 2（20 收 − 6 销 − 2 − 10）" "2" "$(jget "$OUT/pd2.json" "['stock']")"
CLEANOUT=$(cleanup_prefix); echo "  $CLEANOUT"
ast_eq "终清理残留 0" "LEFTOVER=0/0/0/0/0/0/0/0/0/0/0/0/0/0/0/0/0/0/0/0/0/0/0" "$CLEANOUT"
SEQRESTORED=$(seq_restore); echo "  $SEQRESTORED"
ast_has "取号序列还原" "SEQRESTORED=" "$SEQRESTORED"

echo
echo "================ M3 通用采购销售链 E2E 结果 ================"
echo "PASS=$PASS FAIL=$FAIL"
if [ "$FAIL" -gt 0 ]; then exit 1; fi