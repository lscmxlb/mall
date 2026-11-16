#!/bin/bash
# M3 补强验收 E2E：销售退货 + 报价单/销售订单审批策略
#
# 覆盖 12 组场景（登录/CSRF 仅计一次）：
#   0  预清理（M3RE2E- 前缀 + 隔离年度 2037）+ 取号序列快照
#   1  登录租户 #1 与 CSRF
#   2  菜单下发：/sales/returns 与 sales:return:* 权限键
#   3  生成 2037 年度期间
#   4  夹具：客户/商品/SKU/仓库/CNY + 审批流（指定用户节点）
#   5  审批策略：报价单金额≥500、销售订单折扣率≥5%
#   6  报价单发出 → 202 待审（保持草稿）→ 审批通过 → 自动 sent
#   7  报价接受 → 转销售订单 → 确认 → 202 待审（折扣命中）→ 通过 → confirmed
#   8  库存 10 → 出库 2 → 开票 2×95=190 → 应收 190 → 收款核销
#   9  部分退货 1 → 红字 95 + 客户退货入库（库存 9）+ 已收清转退款应付 95
#  10  再退 1 → 退款应付合计 190；超退/红字再退/原票冲销均被拒
#  11  销售发票列表筛选（可退/红字）；终清理残留 0 + 取号序列还原
#
# 用法（密码只从环境变量读取，不写入仓库）：
#   export T1_PWD=...
#   bash back/docs/test/m3_sales_return_e2e.sh
#
# 前置：后端运行于 127.0.0.1:8020（BASE 可覆盖），与 manage.py 同库。
# 隔离：建议使用临时实例（不触碰本机 8020 开发库/进程）：
#   cp back/db.sqlite3 /tmp/m3_sales_return_e2e.sqlite3
#   SQLITE_DB_NAME=/tmp/m3_sales_return_e2e.sqlite3 PYTEST_VERSION=1 \
#     back/.venv/bin/python back/manage.py runserver 127.0.0.1:8121
#   export SQLITE_DB_NAME=/tmp/m3_sales_return_e2e.sqlite3 PYTEST_VERSION=1
#   BASE=http://127.0.0.1:8121 bash back/docs/test/m3_sales_return_e2e.sh
#   使用隔离年度 2037 与 “M3RE2E-” 前缀自建自清，中途失败可重跑。
# 兼容：macOS 自带 bash 3.2——请求体先写入变量，命令替换内不嵌套转义引号。

set -u

BASE=${BASE:-http://127.0.0.1:8020}
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
BACK_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
PY="$BACK_DIR/.venv/bin/python"
OUT=${OUT:-/tmp/m3_sales_return_e2e_out}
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

# 菜单断言：mcheck route /path | keys 权限键...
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

cleanup_prefix(){
  "$PY" "$BACK_DIR/manage.py" shell -c "$(cat <<'PYEOF'
from django.db.models import Q
from accounting.models import Fact, Invoice, InvoiceLine, InvoicePaySchedule, Period
from finance.models import Payment, PaymentAllocate, Payable, Receivable
from partners.models import BusinessPartner
from products.models import Product, Sku
from sales.models import Quotation, QuotationLine, SalesOrder, SalesOrderItem, SalesOrderLog
from warehouse.models import (
    Cost, CostDetail, CostQueue, InOut, InOutLine, StockMovement, WarehouseGoods,
)
from workflow.models import (
    ApprovalFlow, ApprovalPolicy, ApprovalRecord,
)

P = 'M3RE2E-'
YEAR = 2037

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
flows = ApprovalFlow.objects.filter(name__startswith=P)
flow_ids = list(flows.values_list('id', flat=True))

Fact.objects.filter(doc_type='invoice', doc_id__in=invoice_ids).delete()
Fact.objects.filter(doc_type='payment', doc_id__in=payment_ids).delete()
Fact.objects.filter(doc_type='inout', doc_id__in=inout_ids).delete()
InvoicePaySchedule.objects.filter(invoice_id__in=invoice_ids).delete()
PaymentAllocate.objects.filter(
    Q(payment_id__in=payment_ids) | Q(receivable__partner__name__startswith=P)
    | Q(payable__partner__name__startswith=P)
).delete()
Payment.objects.filter(id__in=payment_ids).delete()
Receivable.objects.filter(partner__name__startswith=P).delete()
Payable.objects.filter(partner__name__startswith=P).delete()
ApprovalRecord.objects.filter(flow_id__in=flow_ids).delete()
ApprovalPolicy.objects.filter(name__startswith=P).delete()
ApprovalFlow.objects.filter(id__in=flow_ids).delete()
InvoiceLine.objects.filter(invoice_id__in=invoice_ids).delete()
Invoice.objects.filter(id__in=invoice_ids).delete()
SalesOrderLog.objects.filter(order__partner__name__startswith=P).delete()
SalesOrderItem.objects.filter(order__partner__name__startswith=P).delete()
SalesOrder.objects.filter(partner__name__startswith=P).delete()
QuotationLine.objects.filter(quotation__partner__name__startswith=P).delete()
Quotation.objects.filter(partner__name__startswith=P).delete()
InOutLine.objects.filter(inout_id__in=inout_ids).delete()
InOut.objects.filter(id__in=inout_ids).delete()
CostDetail.objects.filter(cost__sku_id__in=sku_ids).delete()
CostQueue.objects.filter(cost__sku_id__in=sku_ids).delete()
Cost.objects.filter(sku_id__in=sku_ids).delete()
StockMovement.objects.filter(sku_id__in=sku_ids).delete()
WarehouseGoods.objects.filter(sku_id__in=sku_ids).delete()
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
    Quotation.objects.filter(partner__name__startswith=P).count(),
    SalesOrder.objects.filter(partner__name__startswith=P).count(),
    ApprovalRecord.objects.filter(flow__name__startswith=P).count(),
    ApprovalPolicy.objects.filter(name__startswith=P).count(),
    ApprovalFlow.objects.filter(name__startswith=P).count(),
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

echo "== 0. 预清理（隔离年度 2037） =="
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

echo "== 2. 菜单与权限键 =="
req "我的菜单树" 200 "$OUT/menu.json" "${C[@]}" "$BASE/api/roles/menus/mine/"
ast_eq "菜单路由 /sales/returns" "YES" "$(mcheck route /sales/returns)"
ast_eq "销售退货权限键" "YES" "$(mcheck keys sales:return:view sales:return:create)"

echo "== 3. 生成 2037 年度期间 =="
req "生成 2037 期间" 201 "$OUT/p2037.json" -X POST "$BASE/api/accounting/periods/ensure-year/" "${C[@]}" -d '{"year":2037}'
ast_eq "2037 新建 12 期" 12 "$(jget "$OUT/p2037.json" "['created']")"
req "2037 期间幂等" 200 "$OUT/p2037b.json" -X POST "$BASE/api/accounting/periods/ensure-year/" "${C[@]}" -d '{"year":2037}'
ast_eq "2037 重复生成 0" 0 "$(jget "$OUT/p2037b.json" "['created']")"

echo "== 4. 夹具（客户/商品/仓库/审批流） =="
STAMP=$(date +%s)
BODY=$(printf '{"type":"customer","name":"M3RE2E-客户-%s","credit_days":30}' "$STAMP")
req "创建客户" 201 "$OUT/customer.json" -X POST "$BASE/api/partners/create/" "${C[@]}" -d "$BODY"
CUST=$(jget "$OUT/customer.json" "['id']")
BODY=$(printf '{"title":"M3RE2E-商品-%s","summary":"m3 return e2e","content":"<p>e2e</p>","status":"published","material_type":"finished","has_specs":false,"price":"100.00","categories":[],"tags":[]}' "$STAMP")
req "创建商品" 201 "$OUT/product.json" -X POST "$BASE/api/products/create/" "${C[@]}" -d "$BODY"
PID=$(jget "$OUT/product.json" "['id']")
SKU=$(jget "$OUT/product.json" "['skus'][0]['id']")
req "仓库列表" 200 "$OUT/wh.json" "${C[@]}" "$BASE/api/warehouse/list/"
WHID=$(jget "$OUT/wh.json" "['results'][0]['id']")
req "币种列表" 200 "$OUT/cur.json" "${C[@]}" "$BASE/api/common/currencies/"
CNY=$(jexp "$OUT/cur.json" "[c['id'] for c in d['results'] if c['code']=='CNY'][0]")
if [ -z "$CUST" ] || [ -z "$SKU" ] || [ -z "$WHID" ] || [ -z "$CNY" ]; then
  bad "夹具 id 齐全" "customer/sku/warehouse/cny" "CUST=$CUST SKU=$SKU WH=$WHID CNY=$CNY"
else
  ok "夹具就绪" "CUST=$CUST SKU=$SKU WH=$WHID CNY=$CNY"
fi
BODY=$(printf '{"name":"M3RE2E-审批流-%s","description":"e2e","is_active":true,"nodes":[{"name":"M3RE2E-主管","node_type":"user","user_id":%s,"timeout_days":7}]}' "$STAMP" "$ADMIN_ID")
req "创建审批流（指定用户节点）" 201 "$OUT/flow.json" -X POST "$BASE/api/workflow/flows/create/" "${C[@]}" -d "$BODY"
FLOW=$(jget "$OUT/flow.json" "['id']")
ast_eq "审批流 1 节点" 1 "$(jget "$OUT/flow.json" "['node_count']")"

echo "== 5. 审批策略（报价金额 / 订单折扣） =="
BODY=$(printf '{"name":"M3RE2E-报价策略-%s","doc_type":"quotation","condition":{"amount_gte":500},"flow":%s,"priority":10,"is_active":true}' "$STAMP" "$FLOW")
req "报价策略（金额≥500）" 201 "$OUT/pol_qt.json" -X POST "$BASE/api/workflow/approval-policies/create/" "${C[@]}" -d "$BODY"
BODY=$(printf '{"name":"M3RE2E-订单策略-%s","doc_type":"sales_order","condition":{"discount_gte":5},"flow":%s,"priority":10,"is_active":true}' "$STAMP" "$FLOW")
req "订单策略（折扣≥5%%）" 201 "$OUT/pol_so.json" -X POST "$BASE/api/workflow/approval-policies/create/" "${C[@]}" -d "$BODY"

echo "== 6. 报价发出 → 202 待审 → 通过 → sent =="
BODY=$(printf '{"partner_id":%s,"doc_date":"2037-03-10","valid_until":"2037-04-10","currency_id":%s,"warehouse_id":%s,"lines":[{"sku_id":%s,"quantity":"10","unit_price":"100","discount_percent":"5","tax_rate":"0"}]}' "$CUST" "$CNY" "$WHID" "$SKU")
req "创建报价单（10×100 九折五）" 201 "$OUT/qt.json" -X POST "$BASE/api/sales/quotations/create/" "${C[@]}" -d "$BODY"
QT=$(jget "$OUT/qt.json" "['id']")
ast_eq "报价合计 950" "950.00" "$(jget "$OUT/qt.json" "['total_amount']")"
req "报价发出命中审批" 202 "$OUT/qt_send.json" -X PUT "$BASE/api/sales/quotations/$QT/send/" "${C[@]}"
ast_eq "发出后保持草稿" "draft" "$(jget "$OUT/qt_send.json" "['quotation']['status']")"
ast_eq "返回待审批标记" "True" "$(jget "$OUT/qt_send.json" "['approval_required']")"
APPR=$(jget "$OUT/qt_send.json" "['approval']['id']")
ast_eq "审批单状态 pending" "pending" "$(jget "$OUT/qt_send.json" "['approval']['status']")"
req "审批通过报价" 200 "$OUT/qt_appr.json" -X POST "$BASE/api/workflow/approvals/$APPR/approve/" "${C[@]}" -d '{"comment":"e2e ok"}'
ast_eq "审批单已通过" "approved" "$(jget "$OUT/qt_appr.json" "['status']")"
req "审批后报价详情" 200 "$OUT/qt_after.json" "${C[@]}" "$BASE/api/sales/quotations/$QT/"
ast_eq "报价自动发出 sent" "sent" "$(jget "$OUT/qt_after.json" "['status']")"

echo "== 7. 转单 → 订单确认 202（折扣命中）→ confirmed =="
req "报价接受" 200 "$OUT/qt_ok.json" -X PUT "$BASE/api/sales/quotations/$QT/accept/" "${C[@]}"
BODY=$(printf '{"warehouse_id":%s,"order_date":"2037-03-11"}' "$WHID")
req "报价转销售订单" 201 "$OUT/so.json" -X POST "$BASE/api/sales/quotations/$QT/convert/" "${C[@]}" -d "$BODY"
SO=$(jget "$OUT/so.json" "['id']")
SO_ITEM=$(jget "$OUT/so.json" "['items'][0]['id']")
ast_eq "订单合计 950" "950.00" "$(jget "$OUT/so.json" "['total_amount']")"
req "订单确认命中审批" 202 "$OUT/so_c.json" -X PUT "$BASE/api/sales/orders/$SO/confirm/" "${C[@]}"
ast_eq "确认后保持草稿" "draft" "$(jget "$OUT/so_c.json" "['order']['status']")"
APPR2=$(jget "$OUT/so_c.json" "['approval']['id']")
req "审批通过订单" 200 "$OUT/so_appr.json" -X POST "$BASE/api/workflow/approvals/$APPR2/approve/" "${C[@]}" -d '{}'
req "审批后订单详情" 200 "$OUT/so_after.json" "${C[@]}" "$BASE/api/sales/orders/$SO/"
ast_eq "订单自动确认 confirmed" "confirmed" "$(jget "$OUT/so_after.json" "['status']")"

echo "== 8. 库存 10 → 出库 2 → 开票 190 → 应收 → 收款 =="
BODY=$(printf '{"sku_id":%s,"warehouse_id":%s,"change_quantity":10,"remark":"M3RE2E-期初"}' "$SKU" "$WHID")
req "期初库存 +10" 200 "$OUT/stock0.json" -X POST "$BASE/api/warehouse/goods/adjust/" "${C[@]}" -d "$BODY"
ast_eq "期初库存 10" 10 "$(jget "$OUT/stock0.json" "['quantity']")"
BODY=$(printf '{"warehouse_id":%s,"doc_date":"2037-03-12","items":[{"item_id":%s,"quantity":"2"}]}' "$WHID" "$SO_ITEM")
req "出库 2" 200 "$OUT/so_d.json" -X POST "$BASE/api/sales/orders/$SO/deliver/" "${C[@]}" -d "$BODY"
req "出库后商品库存" 200 "$OUT/stock1.json" "${C[@]}" "$BASE/api/products/$PID/"
ast_eq "库存 8" 8 "$(jget "$OUT/stock1.json" "['stock']")"
BODY=$(printf '{"doc_date":"2037-03-12","items":[{"item_id":%s,"quantity":"2"}]}' "$SO_ITEM")
req "销售开票 2" 201 "$OUT/so_i.json" -X POST "$BASE/api/sales/orders/$SO/invoice/" "${C[@]}" -d "$BODY"
SI=$(jget "$OUT/so_i.json" "['invoice']['id']")
ast_eq "发票合计 190" "190.00" "$(jget "$OUT/so_i.json" "['invoice']['total_amount']")"
req "发票详情（可退数量）" 200 "$OUT/si.json" "${C[@]}" "$BASE/api/sales/invoices/$SI/"
ILINE=$(jget "$OUT/si.json" "['lines'][0]['id']")
ast_eq "开票行可退 2" "2.0000" "$(jget "$OUT/si.json" "['lines'][0]['returnable_quantity']")"
req "应收列表" 200 "$OUT/ar.json" "${C[@]}" "$BASE/api/finance/receivables/?partner_id=$CUST"
ast_eq "应收 190" "190.00" "$(jget "$OUT/ar.json" "['results'][0]['amount']")"
AR=$(jget "$OUT/ar.json" "['results'][0]['id']")
BODY=$(printf '{"direction":"receive","partner":%s,"amount":"190.00","method":"bank","doc_date":"2037-03-13","reference":"M3RE2E-RCV","allocations":[{"receivable":%s,"amount":"190.00"}]}' "$CUST" "$AR")
req "收款核销应收 190" 201 "$OUT/rcv.json" -X POST "$BASE/api/finance/payments/" "${C[@]}" -d "$BODY"
ast_eq "收款核销 190" "190.00" "$(jget "$OUT/rcv.json" "['allocated_amount']")"
req "应收详情" 200 "$OUT/ar_done.json" "${C[@]}" "$BASE/api/finance/receivables/$AR/"
ast_eq "应收已收清" "paid" "$(jget "$OUT/ar_done.json" "['status']")"

echo "== 9. 部分退货 1 → 红字 95 + 入库 + 退款应付 95 =="
BODY=$(printf '{"lines":[{"line_id":%s,"quantity":"1"}],"warehouse_id":%s,"doc_date":"2037-03-14","return_stock":true,"complete":true,"note":"M3RE2E-退货1"}' "$ILINE" "$WHID")
req "发起销售退货 1" 201 "$OUT/ret1.json" -X POST "$BASE/api/sales/invoices/$SI/return/" "${C[@]}" -d "$BODY"
RED1=$(jget "$OUT/ret1.json" "['id']")
ast_eq "红字发票金额 95" "95.00" "$(jget "$OUT/ret1.json" "['total_amount']")"
ast_eq "红字标记" "True" "$(jget "$OUT/ret1.json" "['is_return']")"
ast_eq "原发票号回填" "$(jget "$OUT/si.json" "['doc_no']")" "$(jget "$OUT/ret1.json" "['return_of_doc_no']")"
ast_eq "已收清不冲减应收" "0.00" "$(jget "$OUT/ret1.json" "['return_ar_adjusted']")"
ast_has "生成退款应付 AP" "AP" "$(jget "$OUT/ret1.json" "['refund_payable_code']")"
req "退货入库后商品库存" 200 "$OUT/stock2.json" "${C[@]}" "$BASE/api/products/$PID/"
ast_eq "库存 9（8+1）" 9 "$(jget "$OUT/stock2.json" "['stock']")"
req "退款应付列表" 200 "$OUT/ap1.json" "${C[@]}" "$BASE/api/finance/payables/?partner_id=$CUST"
ast_eq "退款应付 95" "95.00" "$(jexp "$OUT/ap1.json" "('%.2f' % sum(float(x['amount']) for x in d['results']))")"

echo "== 10. 再退 1 → 应付 190；越界与冲销守卫 =="
BODY=$(printf '{"lines":[{"line_id":%s,"quantity":"1"}],"warehouse_id":%s,"doc_date":"2037-03-15","return_stock":true,"complete":true,"note":"M3RE2E-退货2"}' "$ILINE" "$WHID")
req "再退 1" 201 "$OUT/ret2.json" -X POST "$BASE/api/sales/invoices/$SI/return/" "${C[@]}" -d "$BODY"
req "退款应付合计 190" 200 "$OUT/ap2.json" "${C[@]}" "$BASE/api/finance/payables/?partner_id=$CUST"
ast_eq "退款应付 190" "190.00" "$(jexp "$OUT/ap2.json" "('%.2f' % sum(float(x['amount']) for x in d['results']))")"
req "库存回到 10" 200 "$OUT/stock3.json" "${C[@]}" "$BASE/api/products/$PID/"
ast_eq "库存 10（9+1）" 10 "$(jget "$OUT/stock3.json" "['stock']")"
BODY=$(printf '{"lines":[{"line_id":%s,"quantity":"1"}],"warehouse_id":%s,"return_stock":false}' "$ILINE" "$WHID")
req "超退被拒" 400 "$OUT/ret_over.json" -X POST "$BASE/api/sales/invoices/$SI/return/" "${C[@]}" -d "$BODY"
HEAD=$(jget "$OUT/ret_over.json" "['error']")
ast_has "超退提示累计退货" "退货" "$HEAD"
BODY=$(printf '{"lines":[{"line_id":%s,"quantity":"1"}]}' "$(jget "$OUT/ret1.json" "['lines'][0]['id']")")
req "红字发票不能再退" 400 "$OUT/ret_red.json" -X POST "$BASE/api/sales/invoices/$RED1/return/" "${C[@]}" -d "$BODY"
req "原发票有退货禁止冲销" 400 "$OUT/si_rev.json" -X POST "$BASE/api/accounting/invoices/$SI/action/" "${C[@]}" -d '{"action":"reverse"}'
ast_eq "冲销守卫错误码" "invoice_has_returns" "$(jget "$OUT/si_rev.json" "['code']")"

echo "== 11. 列表筛选与终清理 =="
req "可退销售发票列表" 200 "$OUT/list_ok.json" "${C[@]}" "$BASE/api/sales/invoices/?is_return=false&doc_status=CO"
ast_eq "可退列表 1 张" 1 "$(jget "$OUT/list_ok.json" "['count']")"
req "红字退货列表" 200 "$OUT/list_red.json" "${C[@]}" "$BASE/api/sales/invoices/?is_return=true"
ast_eq "红字列表 2 张" 2 "$(jget "$OUT/list_red.json" "['count']")"
CLEANOUT=$(cleanup_prefix); echo "  $CLEANOUT"
ast_eq "终清理残留 0" "LEFTOVER=0/0/0/0/0/0/0/0/0/0/0/0/0/0" "$CLEANOUT"
SEQRESTORED=$(seq_restore); echo "  $SEQRESTORED"
ast_has "取号序列还原" "SEQRESTORED=" "$SEQRESTORED"

echo
echo "================ M3 销售退货 + 审批补强 E2E 结果 ================"
echo "PASS=$PASS FAIL=$FAIL"
