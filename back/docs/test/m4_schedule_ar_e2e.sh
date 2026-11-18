#!/bin/bash
# M4 补强验收 E2E：销售分期开票计划 + 商城 B2C 交付转应收
#
# 覆盖 16 组场景（登录/CSRF 仅计一次）：
#   0  预清理（M4SC- 前缀 + 隔离年度 2038）+ 取号序列快照
#   1  登录租户 #1 与 CSRF
#   2  菜单下发：/sales/invoice-schedules 与 sales:schedule:* 权限键
#   3  生成 2038 年度期间
#   4  夹具：客户/两件商品（A 10×100、B 5×200）/仓库/CNY + 期初库存
#   5  按比例三期 30/30/40：建计划 201、台账 3 期、比例合计>100 被拒
#   6  确认订单 → 部分出库（A3/B3）→ 里程碑超量被拒
#   7  到期批量开票（2038-01-20）：仅第 1 期到期，出票 30%=600，余 2 期留待
#   7b 基准日推进到 2038-02-20：第 2 期到期但交付不足 → 转待交付并写明缺口
#   8  补出库（A6/B3）→ 第 2 期复活开票 600；重复开票被拒；应收合计 1200
#   9  第 3 期取消 → skipped；replace 维护保留已开票历史行、seq 接续
#  10  里程碑单：按行 3 件开票 300 → 数量不足转待交付 → 台账状态筛选
#  11  商城 B2C：C 端下单支付 → 交付生成应收（金额=实付、已收清）
#  12  B2C 不重复过账：交付前后 mall_order 凭证各 1 张、收款分录不增
#  13  B2C 整单退款 → 应收删除；归集往来单位「商城买家」唯一
#  14  终清理残留 0 + 取号序列还原
#
# 用法（密码只从环境变量读取，不写入仓库）：
#   export T1_PWD=...            # 租户 #1 admin（后台/财务口径断言用）
#   export M4SC_PWD=...          # 本脚本自建的 C 端测试买家密码
#   bash back/docs/test/m4_schedule_ar_e2e.sh
#
# 前置：后端运行于 127.0.0.1:8020（BASE 可覆盖），与 manage.py 同库，且 DEBUG=True
#       （商城支付走 confirm 式模拟支付）。
# 隔离：建议使用临时实例（不触碰本机 8020 开发库/进程）：
#   cp back/db.sqlite3 /tmp/m4_schedule_ar_e2e.sqlite3
#   SQLITE_DB_NAME=/tmp/m4_schedule_ar_e2e.sqlite3 PYTEST_VERSION=1 \
#     back/.venv/bin/python back/manage.py runserver 127.0.0.1:8121
#   export SQLITE_DB_NAME=/tmp/m4_schedule_ar_e2e.sqlite3 PYTEST_VERSION=1
#   BASE=http://127.0.0.1:8121 bash back/docs/test/m4_schedule_ar_e2e.sh
#   使用隔离年度 2038 与「M4SC-」前缀自建自清；归集往来单位「商城买家」为共享主数据，
#   只清理挂在其名下的本次测试应收，不删该单位本身。
# 兼容：macOS 自带 bash 3.2——请求体先写入变量，命令替换内不嵌套转义引号。

set -u

BASE=${BASE:-http://127.0.0.1:8020}
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
BACK_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
PY="$BACK_DIR/.venv/bin/python"
OUT=${OUT:-/tmp/m4_schedule_ar_e2e_out}
rm -rf "$OUT" && mkdir -p "$OUT"

: "${T1_PWD:?请先 export T1_PWD（租户 #1 admin 密码）}"
: "${M4SC_PWD:?请先 export M4SC_PWD（本脚本自建 C 端买家的密码）}"
T1_USER=${T1_USER:-admin}
C_USER=m4sc_user

H='Host: localhost'
J='Content-Type: application/json'
PASS=0; FAIL=0
ok(){ PASS=$((PASS+1)); echo "  [PASS] $1 = $2"; }
bad(){ FAIL=$((FAIL+1)); echo "  [FAIL] $1: 期望 $2，实际 $3"; }
ast_eq(){ if [ "$2" = "$3" ]; then ok "$1" "$3"; else bad "$1" "$2" "$3"; fi; }
ast_ne(){ if [ "$2" != "$3" ]; then ok "$1" "$3"; else bad "$1" "!= $2" "$3"; fi; }
ast_has(){ case "$3" in *"$2"*) ok "$1" "$3";; *) bad "$1" "包含 $2" "$3";; esac; }
jget(){ "$PY" -c "import json;d=json.load(open('$1'));print(d$2)" 2>/dev/null || true; }
jexp(){ "$PY" -c "import json;d=json.load(open('$1'));print($2)" 2>/dev/null || true; }
req(){
  local name=$1 expected=$2 file=$3; shift 3
  local code
  code=$(curl -s -o "$file" -w '%{http_code}' "$@")
  ast_eq "$name" "$expected" "$code"
}

dbsh(){
  "$PY" "$BACK_DIR/manage.py" shell -c "$1" 2>&1 | grep '^DB' | tail -1 || true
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

# 清理：先删 B2C/B2B 单据，再统一删商品与 SKU（Sku.product、OrderItem.sku 均为 PROTECT，
# 且 B2C 商品与 B2B 商品前缀重叠，必须等单据清完才能删）
cleanup_all(){
  "$PY" "$BACK_DIR/manage.py" shell -c "$(cat <<'PYEOF'
from django.db.models import Q
from accounting.models import Fact, Invoice, InvoiceLine, Period
from finance.models import Payable, Receivable
from orders.models import Order, Payment as OrderPayment, Refund
from partners.models import BusinessPartner
from products.models import Product, Sku
from sales.models import InvoiceSchedule, SalesOrder, SalesOrderItem, SalesOrderLog
from warehouse.models import (
    Cost, CostDetail, CostQueue, InOut, InOutLine, StockMovement, WarehouseGoods,
)

P = 'M4SC-'
YEAR = 2038

# --- 1. B2C 商城链（应收随订单 CASCADE，仍显式删以免订单之外的残留）---
mall_ids = list(Order.objects.filter(user__username='m4sc_user').values_list('id', flat=True))
Refund.objects.filter(order_id__in=mall_ids).delete()
OrderPayment.objects.filter(order_id__in=mall_ids).delete()
Fact.objects.filter(doc_type='mall_order', doc_id__in=mall_ids).delete()
Receivable.objects.filter(mall_order__user__username='m4sc_user').delete()
Order.objects.filter(user__username='m4sc_user').delete()

# --- 2. B2B 销售链（凭证 → 往来 → 计划 → 发票 → 订单 → 出入库）---
partner_ids = list(BusinessPartner.objects.filter(name__startswith=P).values_list('id', flat=True))
order_ids = list(SalesOrder.objects.filter(
    Q(partner__name__startswith=P) | Q(order_date__year=YEAR)).values_list('id', flat=True))
invoice_ids = list(Invoice.objects.filter(
    Q(partner__name__startswith=P) | Q(doc_date__year=YEAR)).values_list('id', flat=True))
inout_ids = list(InOut.objects.filter(
    Q(partner__name__startswith=P) | Q(description__contains=P)
    | Q(doc_date__year=YEAR)).values_list('id', flat=True))

Fact.objects.filter(doc_type='invoice', doc_id__in=invoice_ids).delete()
Fact.objects.filter(doc_type='inout', doc_id__in=inout_ids).delete()
Receivable.objects.filter(
    Q(partner_id__in=partner_ids) | Q(sales_invoice_id__in=invoice_ids)).delete()
Payable.objects.filter(partner_id__in=partner_ids).delete()
InvoiceSchedule.objects.filter(order_id__in=order_ids).delete()
InvoiceLine.objects.filter(invoice_id__in=invoice_ids).delete()
Invoice.objects.filter(id__in=invoice_ids).delete()
SalesOrderLog.objects.filter(order_id__in=order_ids).delete()
SalesOrderItem.objects.filter(order_id__in=order_ids).delete()
SalesOrder.objects.filter(id__in=order_ids).delete()
InOutLine.objects.filter(inout_id__in=inout_ids).delete()
InOut.objects.filter(id__in=inout_ids).delete()

# --- 3. 商品与库存（B2B 标题前缀 + B2C 编码前缀/短 slug 双条件）---
sku_ids = list(Sku.objects.filter(
    Q(code__startswith='M4SC') | Q(product__title__startswith=P)).values_list('id', flat=True))
CostDetail.objects.filter(cost__sku_id__in=sku_ids).delete()
CostQueue.objects.filter(cost__sku_id__in=sku_ids).delete()
Cost.objects.filter(sku_id__in=sku_ids).delete()
StockMovement.objects.filter(sku_id__in=sku_ids).delete()
WarehouseGoods.objects.filter(sku_id__in=sku_ids).delete()
Sku.objects.filter(id__in=sku_ids).delete()
Product.objects.filter(Q(title__startswith=P) | Q(slug__startswith='m4sc-')).delete()
BusinessPartner.objects.filter(id__in=partner_ids).delete()
Period.objects.filter(year=YEAR).delete()
# 注意：不删 m4sc_user —— User 级联会打到控制平面的 console_controloperationlog
# （本机 sqlite 单库无此表），且账号可复用。

left = (
    InvoiceSchedule.objects.filter(order__partner__name__startswith=P).count(),
    SalesOrder.objects.filter(Q(partner__name__startswith=P) | Q(order_date__year=YEAR)).count(),
    Invoice.objects.filter(Q(partner__name__startswith=P) | Q(doc_date__year=YEAR)).count(),
    Receivable.objects.filter(partner__name__startswith=P).count(),
    Receivable.objects.filter(mall_order__isnull=False).count(),
    Order.objects.filter(user__username='m4sc_user').count(),
    Product.objects.filter(Q(title__startswith=P) | Q(slug__startswith='m4sc-')).count(),
    Sku.objects.filter(Q(code__startswith='M4SC') | Q(product__title__startswith=P)).count(),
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

echo "== 0. 预清理（隔离年度 2038 + M4SC 前缀） =="
CLEANOUT=$(cleanup_all); echo "  $CLEANOUT"
seq_capture
ast_eq "取号快照" "True" "$([ -s "$OUT/seq_before.json" ] && echo True || echo False)"

echo "== 1. 登录租户 #1 与 CSRF =="
BODY=$(printf '{"username":"%s","password":"%s"}' "$T1_USER" "$T1_PWD")
req "租户登录" 200 "$OUT/login.json" -X POST "$BASE/api/auth/login/" -H "$H" -H "$J" -c "$OUT/cookie.txt" -d "$BODY"
CSRF=$(awk '$6=="csrftoken"{print $7}' "$OUT/cookie.txt")
[ -n "$CSRF" ] && ok "CSRF token 提取" "ok" || bad "CSRF token 提取" "非空" "空"
C=( -H "$H" -b "$OUT/cookie.txt" -H "$J" -H "X-CSRFToken: $CSRF" )

echo "== 2. 菜单与权限键 =="
req "我的菜单树" 200 "$OUT/menu.json" "${C[@]}" "$BASE/api/roles/menus/mine/"
ast_eq "菜单路由 /sales/invoice-schedules" "YES" "$(mcheck route /sales/invoice-schedules)"
ast_eq "开票计划权限键" "YES" "$(mcheck keys sales:schedule:view sales:schedule:manage sales:schedule:generate)"

echo "== 3. 生成 2038 年度期间 =="
req "生成 2038 期间" 201 "$OUT/p2038.json" -X POST "$BASE/api/accounting/periods/ensure-year/" "${C[@]}" -d '{"year":2038}'
ast_eq "2038 新建 12 期" 12 "$(jget "$OUT/p2038.json" "['created']")"

echo "== 4. 夹具（客户/两件商品/仓库/CNY + 期初库存） =="
STAMP=$(date +%s)
BODY=$(printf '{"type":"customer","name":"M4SC-客户-%s","credit_days":30}' "$STAMP")
req "创建客户" 201 "$OUT/customer.json" -X POST "$BASE/api/partners/create/" "${C[@]}" -d "$BODY"
CUST=$(jget "$OUT/customer.json" "['id']")
BODY=$(printf '{"title":"M4SC-甲商品-%s","summary":"schedule e2e","content":"<p>e2e</p>","status":"published","material_type":"finished","has_specs":false,"price":"100.00","categories":[],"tags":[]}' "$STAMP")
req "创建甲商品" 201 "$OUT/pa.json" -X POST "$BASE/api/products/create/" "${C[@]}" -d "$BODY"
SKU_A=$(jget "$OUT/pa.json" "['skus'][0]['id']")
BODY=$(printf '{"title":"M4SC-乙商品-%s","summary":"schedule e2e","content":"<p>e2e</p>","status":"published","material_type":"finished","has_specs":false,"price":"200.00","categories":[],"tags":[]}' "$STAMP")
req "创建乙商品" 201 "$OUT/pb.json" -X POST "$BASE/api/products/create/" "${C[@]}" -d "$BODY"
SKU_B=$(jget "$OUT/pb.json" "['skus'][0]['id']")
req "仓库列表" 200 "$OUT/wh.json" "${C[@]}" "$BASE/api/warehouse/list/"
WHID=$(jget "$OUT/wh.json" "['results'][0]['id']")
req "币种列表" 200 "$OUT/cur.json" "${C[@]}" "$BASE/api/common/currencies/"
CNY=$(jexp "$OUT/cur.json" "[c['id'] for c in d['results'] if c['code']=='CNY'][0]")
if [ -z "$CUST" ] || [ -z "$SKU_A" ] || [ -z "$SKU_B" ] || [ -z "$WHID" ] || [ -z "$CNY" ]; then
  bad "夹具 id 齐全" "customer/skuA/skuB/warehouse/cny" "CUST=$CUST A=$SKU_A B=$SKU_B WH=$WHID CNY=$CNY"
else
  ok "夹具就绪" "CUST=$CUST A=$SKU_A B=$SKU_B WH=$WHID CNY=$CNY"
fi
for S in "$SKU_A" "$SKU_B"; do
  BODY=$(printf '{"sku_id":%s,"warehouse_id":%s,"change_quantity":20,"remark":"M4SC-期初"}' "$S" "$WHID")
  req "期初库存 +20" 200 "$OUT/stock_$S.json" -X POST "$BASE/api/warehouse/goods/adjust/" "${C[@]}" -d "$BODY"
done

echo "== 5. 按比例三期 30/30/40 =="
BODY=$(printf '{"partner_id":%s,"order_date":"2038-01-05","delivery_date":"2038-02-05","currency_id":%s,"warehouse_id":%s,"lines":[{"sku_id":%s,"quantity":"10","unit_price":"100","discount_percent":"0","tax_rate":"0"},{"sku_id":%s,"quantity":"5","unit_price":"200","discount_percent":"0","tax_rate":"0"}]}' "$CUST" "$CNY" "$WHID" "$SKU_A" "$SKU_B")
req "创建销售订单（1000+1000）" 201 "$OUT/so.json" -X POST "$BASE/api/sales/orders/create/" "${C[@]}" -d "$BODY"
SO=$(jget "$OUT/so.json" "['id']")
ITEM_A=$(jget "$OUT/so.json" "['items'][0]['id']")
ITEM_B=$(jget "$OUT/so.json" "['items'][1]['id']")
ast_eq "订单合计 2000" "2000.00" "$(jget "$OUT/so.json" "['total_amount']")"

BODY='{"replace":true,"rows":[{"planned_date":"2038-01-20","title":"预付款30%","percent":"30"},{"planned_date":"2038-02-20","title":"发货款30%","percent":"30"},{"planned_date":"2038-03-20","title":"验收款40%","percent":"40"}]}'
req "维护三期比例计划" 201 "$OUT/sch_set.json" -X POST "$BASE/api/sales/orders/$SO/invoice-schedule/set/" "${C[@]}" -d "$BODY"
ast_eq "返回 3 期" 3 "$("$PY" -c "import json;print(len(json.load(open('$OUT/sch_set.json'))['results']))" 2>/dev/null)"
ast_eq "第 1 期 seq" "1" "$(jget "$OUT/sch_set.json" "['results'][0]['seq']")"
ast_eq "第 1 期依据" "percent" "$(jget "$OUT/sch_set.json" "['results'][0]['basis']")"
req "订单计划概览" 200 "$OUT/sch_get.json" "${C[@]}" "$BASE/api/sales/orders/$SO/invoice-schedule/"
ast_eq "概览 3 期" 3 "$("$PY" -c "import json;print(len(json.load(open('$OUT/sch_get.json'))['results']))" 2>/dev/null)"
ast_eq "比例合计 100" "100.0000" "$(jexp "$OUT/sch_get.json" "('%.4f' % sum(float(r['percent']) for r in d['results']))")"
BODY='{"rows":[{"planned_date":"2038-01-20","percent":"60"},{"planned_date":"2038-02-20","percent":"60"}]}'
req "比例合计超 100 被拒" 400 "$OUT/sch_over.json" -X POST "$BASE/api/sales/orders/$SO/invoice-schedule/set/" "${C[@]}" -d "$BODY"
ast_has "超量提示 120%" "120" "$(jget "$OUT/sch_over.json" "['error']")"

echo "== 6. 确认订单 → 部分出库（A3/B3）→ 里程碑超量守卫 =="
req "确认订单" 200 "$OUT/so_c.json" -X PUT "$BASE/api/sales/orders/$SO/confirm/" "${C[@]}"
ast_eq "订单已确认" "confirmed" "$(jget "$OUT/so_c.json" "['status']")"
BODY=$(printf '{"warehouse_id":%s,"doc_date":"2038-01-10","items":[{"item_id":%s,"quantity":"3"},{"item_id":%s,"quantity":"3"}]}' "$WHID" "$ITEM_A" "$ITEM_B")
req "出库 A3/B3" 200 "$OUT/so_d1.json" -X POST "$BASE/api/sales/orders/$SO/deliver/" "${C[@]}" -d "$BODY"
req "出库后状态" 200 "$OUT/so_p1.json" "${C[@]}" "$BASE/api/sales/orders/$SO/"
ast_eq "部分出库" "partial_delivered" "$(jget "$OUT/so_p1.json" "['status']")"
BODY=$(printf '{"rows":[{"planned_date":"2038-01-25","line_plan":[{"item_id":%s,"quantity":"99"}]}]}' "$ITEM_A")
req "里程碑超量被拒" 400 "$OUT/sch_bad.json" -X POST "$BASE/api/sales/orders/$SO/invoice-schedule/set/" "${C[@]}" -d "$BODY"
ast_has "超量提示订单数量" "10" "$(jget "$OUT/sch_bad.json" "['error']")"

echo "== 7. 到期批量开票：2038-01-20 只有第 1 期到期 =="
BODY='{"as_of":"2038-01-20"}'
req "到期批量开票" 200 "$OUT/due1.json" -X POST "$BASE/api/sales/invoice-schedules/generate-due/" "${C[@]}" -d "$BODY"
ast_eq "本轮出票 1 张" 1 "$(jget "$OUT/due1.json" "['generated']")"
ast_eq "无待交付阻塞" 0 "$(jget "$OUT/due1.json" "['blocked']")"
ast_eq "其他失败 0 期" 0 "$(jget "$OUT/due1.json" "['failed']")"
ast_eq "未到期待开 2 期" 2 "$(jget "$OUT/due1.json" "['pending']")"
ast_has "发票号取号 SI" "SI" "$(jexp "$OUT/due1.json" "d['invoices'][0]")"
req "计划台账（本单）" 200 "$OUT/led1.json" "${C[@]}" "$BASE/api/sales/invoice-schedules/?order=$SO"
ast_eq "台账 3 期" 3 "$(jget "$OUT/led1.json" "['count']")"
ast_eq "第 1 期已开票" "invoiced" "$(jget "$OUT/led1.json" "['results'][0]['status']")"
ast_eq "第 2 期仍计划中" "planned" "$(jget "$OUT/led1.json" "['results'][1]['status']")"
ast_eq "第 3 期计划中" "planned" "$(jget "$OUT/led1.json" "['results'][2]['status']")"
req "应收列表（客户）" 200 "$OUT/ar1.json" "${C[@]}" "$BASE/api/finance/receivables/?partner_id=$CUST"
ast_eq "首期应收 600" "600.00" "$(jexp "$OUT/ar1.json" "('%.2f' % sum(float(x['amount']) for x in d['results']))")"

echo "== 7b. 基准日推进到 2038-02-20：第 2 期到期但交付不足 → 转待交付 =="
BODY='{"as_of":"2038-02-20"}'
req "第二次到期开票" 200 "$OUT/due2.json" -X POST "$BASE/api/sales/invoice-schedules/generate-due/" "${C[@]}" -d "$BODY"
ast_eq "本轮出票 0 张" 0 "$(jget "$OUT/due2.json" "['generated']")"
ast_eq "待交付阻塞 1 期" 1 "$(jget "$OUT/due2.json" "['blocked']")"
ast_eq "未到期待开 1 期" 1 "$(jget "$OUT/due2.json" "['pending']")"
ast_has "阻塞原因含待交付" "待交付" "$(jexp "$OUT/due2.json" "';'.join(d['messages'])")"
req "台账筛待交付" 200 "$OUT/led_b.json" "${C[@]}" "$BASE/api/sales/invoice-schedules/?order=$SO&status=blocked"
ast_eq "待交付 1 期" 1 "$(jget "$OUT/led_b.json" "['count']")"
ast_eq "阻塞行是第 2 期" "2" "$(jget "$OUT/led_b.json" "['results'][0]['seq']")"
ast_has "行备注写明缺口" "已出库未开票仅" "$(jget "$OUT/led_b.json" "['results'][0]['note']")"
ast_has "备注带待交付前缀" "待交付：" "$(jget "$OUT/led_b.json" "['results'][0]['note']")"

echo "== 8. 补出库后第 2 期复活开票；重复开票守卫 =="
BODY=$(printf '{"warehouse_id":%s,"doc_date":"2038-02-10","items":[{"item_id":%s,"quantity":"3"}]}' "$WHID" "$ITEM_A")
req "补出库 A3" 200 "$OUT/so_d2.json" -X POST "$BASE/api/sales/orders/$SO/deliver/" "${C[@]}" -d "$BODY"
ROW2=$(jget "$OUT/led1.json" "['results'][1]['id']")
BODY='{"doc_date":"2038-02-20"}'
req "第 2 期复活开票" 201 "$OUT/gen2.json" -X POST "$BASE/api/sales/invoice-schedules/$ROW2/generate/" "${C[@]}" -d "$BODY"
ast_eq "第 2 期金额 600" "600.00" "$(jget "$OUT/gen2.json" "['total_amount']")"
req "复活后台账备注清空" 200 "$OUT/led_r.json" "${C[@]}" "$BASE/api/sales/invoice-schedules/?order=$SO&status=invoiced"
ast_eq "已开票 2 期" 2 "$(jget "$OUT/led_r.json" "['count']")"
ast_eq "缺口备注已清" "" "$(jexp "$OUT/led_r.json" "[r['note'] for r in d['results'] if r['seq']==2][0]")"
ast_eq "比例行无里程碑展示" "" "$(jexp "$OUT/led_r.json" "[r['line_plan_display'] for r in d['results'] if r['seq']==2][0]")"
req "重复开票被拒" 400 "$OUT/gen2b.json" -X POST "$BASE/api/sales/invoice-schedules/$ROW2/generate/" "${C[@]}" -d "$BODY"
ast_has "重复开票提示" "不能重复开票" "$(jget "$OUT/gen2b.json" "['error']")"
req "客户应收合计" 200 "$OUT/ar2.json" "${C[@]}" "$BASE/api/finance/receivables/?partner_id=$CUST"
ast_eq "两期应收 1200" "1200.00" "$(jexp "$OUT/ar2.json" "('%.2f' % sum(float(x['amount']) for x in d['results']))")"

echo "== 9. 第 3 期取消 + replace 保留历史行 =="
ROW3=$(jget "$OUT/led1.json" "['results'][2]['id']")
BODY='{"reason":"合同变更，尾款另行约定"}'
req "取消第 3 期" 200 "$OUT/skip3.json" -X POST "$BASE/api/sales/invoice-schedules/$ROW3/skip/" "${C[@]}" -d "$BODY"
ast_eq "第 3 期已取消" "skipped" "$(jget "$OUT/skip3.json" "['status']")"
req "已取消不可开票" 400 "$OUT/skip3b.json" -X POST "$BASE/api/sales/invoice-schedules/$ROW3/generate/" "${C[@]}" -d '{"doc_date":"2038-03-20"}'
BODY='{"replace":true,"rows":[{"planned_date":"2038-04-20","title":"质保金10%","percent":"10"}]}'
req "replace 重建计划" 201 "$OUT/sch_re.json" -X POST "$BASE/api/sales/orders/$SO/invoice-schedule/set/" "${C[@]}" -d "$BODY"
ast_eq "只新建 1 期" 1 "$("$PY" -c "import json;print(len(json.load(open('$OUT/sch_re.json'))['results']))" 2>/dev/null)"
ast_eq "新行 seq 接续为 4" "4" "$(jget "$OUT/sch_re.json" "['results'][0]['seq']")"
req "台账仅看未完成" 200 "$OUT/led2.json" "${C[@]}" "$BASE/api/sales/invoice-schedules/?order=$SO&open=1"
ast_eq "未完成仅 1 期" 1 "$(jget "$OUT/led2.json" "['count']")"
req "台账按状态筛已开票" 200 "$OUT/led3.json" "${C[@]}" "$BASE/api/sales/invoice-schedules/?order=$SO&status=invoiced"
ast_eq "已开票 2 期" 2 "$(jget "$OUT/led3.json" "['count']")"

echo "== 10. 里程碑单：按行 3 件开票 300 → 数量不足转待交付 =="
BODY=$(printf '{"partner_id":%s,"order_date":"2038-05-05","currency_id":%s,"warehouse_id":%s,"lines":[{"sku_id":%s,"quantity":"8","unit_price":"100","discount_percent":"0","tax_rate":"0"}]}' "$CUST" "$CNY" "$WHID" "$SKU_A")
req "创建里程碑订单（8×100）" 201 "$OUT/so2.json" -X POST "$BASE/api/sales/orders/create/" "${C[@]}" -d "$BODY"
SO2=$(jget "$OUT/so2.json" "['id']")
ITEM2=$(jget "$OUT/so2.json" "['items'][0]['id']")
req "确认里程碑订单" 200 "$OUT/so2_c.json" -X PUT "$BASE/api/sales/orders/$SO2/confirm/" "${C[@]}"
BODY=$(printf '{"warehouse_id":%s,"doc_date":"2038-05-12","items":[{"item_id":%s,"quantity":"3"}]}' "$WHID" "$ITEM2")
req "里程碑单出库 3" 200 "$OUT/so2_d.json" -X POST "$BASE/api/sales/orders/$SO2/deliver/" "${C[@]}" -d "$BODY"
BODY=$(printf '{"rows":[{"planned_date":"2038-05-20","title":"首期里程碑","line_plan":[{"item_id":%s,"quantity":"3"}]},{"planned_date":"2038-06-20","title":"二期里程碑","line_plan":[{"item_id":%s,"quantity":"6"}]}]}' "$ITEM2" "$ITEM2")
req "维护里程碑计划" 201 "$OUT/sch_ms.json" -X POST "$BASE/api/sales/orders/$SO2/invoice-schedule/set/" "${C[@]}" -d "$BODY"
ast_eq "里程碑依据" "milestone" "$(jget "$OUT/sch_ms.json" "['results'][0]['basis']")"
ast_eq "里程碑留痕数量 3" "3.0000" "$(jget "$OUT/sch_ms.json" "['results'][0]['line_plan'][0]['quantity']")"
MS1=$(jget "$OUT/sch_ms.json" "['results'][0]['id']")
MS2=$(jget "$OUT/sch_ms.json" "['results'][1]['id']")
req "里程碑首期开票" 201 "$OUT/ms1.json" -X POST "$BASE/api/sales/invoice-schedules/$MS1/generate/" "${C[@]}" -d '{"doc_date":"2038-05-20"}'
ast_eq "首期里程碑 300" "300.00" "$(jget "$OUT/ms1.json" "['total_amount']")"
req "里程碑二期数量不足" 400 "$OUT/ms2.json" -X POST "$BASE/api/sales/invoice-schedules/$MS2/generate/" "${C[@]}" -d '{"doc_date":"2038-06-20"}'
ast_has "不足提示待交付" "待交付" "$(jget "$OUT/ms2.json" "['error']")"
req "二期已转待交付" 200 "$OUT/led4.json" "${C[@]}" "$BASE/api/sales/invoice-schedules/?order=$SO2"
ast_eq "二期状态 blocked" "blocked" "$(jexp "$OUT/led4.json" "[r['status'] for r in d['results'] if r['seq']==2][0]")"
ast_has "台账里程碑有商品名" "M4SC-甲商品" "$(jexp "$OUT/led4.json" "[r['line_plan_display'] for r in d['results'] if r['seq']==2][0]")"
ast_has "台账里程碑含数量 6" "×6" "$(jexp "$OUT/led4.json" "[r['line_plan_display'] for r in d['results'] if r['seq']==2][0]")"
ast_has "待交付行备注带前缀" "待交付：" "$(jexp "$OUT/led4.json" "[r['note'] for r in d['results'] if r['seq']==2][0]")"
req "订单概览同样带名称" 200 "$OUT/sum_ms.json" "${C[@]}" "$BASE/api/sales/orders/$SO2/invoice-schedule/"
ast_has "概览里程碑有商品名" "M4SC-甲商品" "$(jexp "$OUT/sum_ms.json" "';'.join(r['line_plan_display'] for r in d['results'])")"

echo "== 11. 商城 B2C：下单支付 → 交付生成应收 =="
FIXLINE=$("$PY" "$BACK_DIR/manage.py" shell -c "
import os
from decimal import Decimal
from django.contrib.auth import get_user_model
from products.models import Product, Sku
from warehouse.models import Warehouse
from warehouse.services import record_movement

wh = Warehouse.objects.filter(is_active=True).order_by('-is_default', 'id').first()
p = Product.objects.create(title='M4SC-商城商品', slug='m4sc-mall-goods', status='published',
                           summary='B2C 应收 e2e', content='<p>M4SC</p>', has_specs=False,
                           material_type='finished')
s = Sku.objects.create(product=p, code='M4SC-M-S1', price=Decimal('88.00'), is_active=True)
record_movement(s, wh, 'adjust', quantity=10, remark='M4SC B2C 期初')
U = get_user_model()
u, _ = U.objects.get_or_create(username='m4sc_user')
u.set_password(os.environ['M4SC_PWD']); u.save()
print('FIXLINE MP=%d MSKU=%d' % (p.id, s.id))
" 2>&1 | grep '^FIXLINE ' | tail -1)
eval "${FIXLINE#FIXLINE }"
echo "  B2C 夹具: MP=$MP MSKU=$MSKU"
BODY=$(printf '{"username":"%s","password":"%s"}' "$C_USER" "$M4SC_PWD")
req "C 端买家登录" 200 "$OUT/c_login.json" -X POST "$BASE/api/auth/login/" -H "$H" -H "$J" -d "$BODY"
TOKEN=$(jget "$OUT/c_login.json" "['token']")
UAUTH=( -H "$H" -H "Authorization: Token $TOKEN" -H "$J" )
BODY=$(printf '{"order_type":"product","payment_method":"wechat","receiver":{"name":"M4SC 张三","phone":"13900000001","province":"广东省","city":"深圳市","district":"南山区","detail":"测试路 9 号"},"items":[{"product_id":%s,"sku_id":%s,"quantity":2}]}' "$MP" "$MSKU")
req "C 端下单" 201 "$OUT/mo.json" -X POST "$BASE/api/orders/create/" "${UAUTH[@]}" -d "$BODY"
MO=$(jget "$OUT/mo.json" "['id']")
MONO=$(jget "$OUT/mo.json" "['order_number']")
ast_eq "商城实付 176" "176.00" "$(jget "$OUT/mo.json" "['final_amount']")"
req "发起支付" 200 "$OUT/mo_pay.json" -X POST "$BASE/api/orders/$MO/pay/" "${UAUTH[@]}" -d '{"payment_method":"wechat"}'
req "确认支付" 200 "$OUT/mo_pay2.json" -X POST "$BASE/api/orders/$MO/pay/confirm/" "${UAUTH[@]}" -d '{}'
ast_eq "支付后已确认" "confirmed" "$(jget "$OUT/mo_pay2.json" "['status']")"
FACTS_BEFORE=$(dbsh "
from decimal import Decimal
from accounting.models import Fact
fact = Fact.objects.filter(doc_type='mall_order', doc_id=$MO).first()
dr = [Decimal(str(l.amount_acct_dr)) for l in fact.lines.filter(amount_acct_dr__gt=0)] if fact else []
cr = [Decimal(str(l.amount_acct_cr)) for l in fact.lines.filter(amount_acct_cr__gt=0)] if fact else []
print('DB facts=%d dr176=%d balanced=%s' % (
    Fact.objects.filter(doc_type='mall_order', doc_id=$MO).count(),
    dr.count(Decimal('176.00')), sum(dr) == sum(cr)))
")
ast_eq "支付时凭证 1 张/收款借方 1 次/平衡" "DB facts=1 dr176=1 balanced=True" "$FACTS_BEFORE"
req "未交付不生成应收" 200 "$OUT/mo_ar0.json" "${C[@]}" "$BASE/api/finance/receivables/?mall_order=$MO"
ast_eq "交付前应收 0 条" 0 "$(jget "$OUT/mo_ar0.json" "['count']")"
BODY='{"status":"delivered","reason":"E2E 签收"}'
req "订单交付" 200 "$OUT/mo_deliver.json" -X PUT "$BASE/api/orders/$MO/transition/" "${C[@]}" -d "$BODY"
req "交付后应收" 200 "$OUT/mo_ar.json" "${C[@]}" "$BASE/api/finance/receivables/?mall_order=$MO"
ast_eq "交付生成 1 条应收" 1 "$(jget "$OUT/mo_ar.json" "['count']")"
ast_eq "B2C 应收金额 176" "176.00" "$(jget "$OUT/mo_ar.json" "['results'][0]['amount']")"
ast_eq "B2C 已收金额 176" "176.00" "$(jget "$OUT/mo_ar.json" "['results'][0]['received_amount']")"
ast_eq "B2C 应收已收清" "paid" "$(jget "$OUT/mo_ar.json" "['results'][0]['status']")"
ast_eq "归集往来单位" "商城买家" "$(jget "$OUT/mo_ar.json" "['results'][0]['partner_name']")"
ast_eq "应收回写商城单号" "$MONO" "$(jget "$OUT/mo_ar.json" "['results'][0]['mall_order_number']")"

echo "== 12. B2C 不重复过账（应收只是台账） =="
req "重复交付流转被拒" 400 "$OUT/mo_deliver2.json" -X PUT "$BASE/api/orders/$MO/transition/" "${C[@]}" -d '{"status":"delivered","reason":"E2E 重复交付"}'
FACTS_AFTER=$(dbsh "
from accounting.models import Fact, Invoice
from finance.models import Receivable
ar = Receivable.objects.filter(mall_order_id=$MO).first()
print('DB facts=%d extra_invoice=%d ar_no_invoice=%s' % (
    Fact.objects.filter(doc_type='mall_order', doc_id=$MO).count(),
    Invoice.objects.filter(partner__name='商城买家').count(),
    ar is not None and ar.sales_invoice_id is None))
")
ast_eq "凭证仍 1 张/无发票/应收不挂票" "DB facts=1 extra_invoice=0 ar_no_invoice=True" "$FACTS_AFTER"

echo "== 13. B2C 整单退款 → 应收删除 =="
BODY='{"status":"refunded","reason":"E2E 整单退款"}'
req "订单退款流转" 200 "$OUT/mo_refund.json" -X PUT "$BASE/api/orders/$MO/transition/" "${C[@]}" -d "$BODY"
req "退款后应收" 200 "$OUT/mo_ar2.json" "${C[@]}" "$BASE/api/finance/receivables/?mall_order=$MO"
ast_eq "退款后应收 0 条" 0 "$(jget "$OUT/mo_ar2.json" "['count']")"
AGG=$(dbsh "
from partners.models import BusinessPartner
print('DB agg=%d' % BusinessPartner.objects.filter(name='商城买家').count())
")
ast_eq "归集往来单位唯一" "DB agg=1" "$AGG"

echo "== 14. 终清理与取号还原 =="
CLEANOUT=$(cleanup_all); echo "  $CLEANOUT"
ast_eq "终清理残留 0" "LEFTOVER=0/0/0/0/0/0/0/0/0/0" "$CLEANOUT"
SEQRESTORED=$(seq_restore); echo "  $SEQRESTORED"
ast_has "取号序列还原" "SEQRESTORED=" "$SEQRESTORED"

echo
echo "============ M4 分期开票计划 + B2C 交付转应收 E2E 结果 ============"
echo "PASS=$PASS FAIL=$FAIL"
