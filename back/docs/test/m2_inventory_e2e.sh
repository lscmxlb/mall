#!/bin/bash
# M2 库存单据验收 E2E（Spec §6.3，M2-8）
#
# 覆盖 20 组场景（登录/CSRF 仅计一次）：
#   0  预清理（M2E2E- 前缀 + 隔离年度 2035，可重复执行）+ 取号序列快照
#   1  登录租户 #1 与 CSRF
#   2  菜单下发（库存单据/盘点/调拨/库位批次/成本估值/补货）与权限键
#   3  生成 2035 年度期间（幂等）
#   4  夹具（往来单位/商品/SKU/两仓+默认库位/批次/属性集/序列号商品）
#   5  采购入库 10@10 → 完成：库存 10、Cost 100、Fact 借 1405 / 贷 220202
#   6  第二笔采购入库 10@20 → 移动平均 15、库存金额 300
#   7  销售出库 4 → 库存 16/240、Fact 借 6301 / 贷 1405 60
#   8  客户退货 2 → 库存 18/270、Fact 借 1405 / 贷 6301 30
#   9  供应商退货 1 → 库存 17/255、Fact 借 220202 / 贷 1405 15
#  10  调拨 A→B 3 → A 14/B 3、两仓同值 45、调拨 Fact 借贷各 45
#  11  盘点 A 实盘 12 → 盘亏 2、库存 12/180、Fact 借 1901 / 贷 1405 30
#  12  批次正反向追溯：批次流水含 8 条、来源单据反查、出库单正查批次
#  13  序列号：入库自动取号、出库指定、缺失序列号拒绝、序列号追溯
#  14  补货规则与净需求：现库存 12、补货点 20、上限 50 → 建议 38
#  15  FIFO 多层：10@10 + 10@20 出 15 → 单位成本 13.33、余 5@20/100
#  16  零成本入库：金额 0 不生成 Fact、posted 标记 + note
#  17  负库存拦截（商品开关默认关闭）：出库超量 400「库存不足」
#  18  估值报表与 Cost 聚合/Fact 1405 净额三方一致（325）
#  19  终清理（残留核验全 0）+ 取号序列还原
#
# 用法（密码只从环境变量读取，不写入仓库）：
#   export T1_PWD=...   # 租户 #1 管理员 admin
#   bash back/docs/test/m2_inventory_e2e.sh
#
# 前置：后端运行于 127.0.0.1:8020（BASE 可覆盖）。
# 隔离：脚本要求后端与 manage.py 指向同一库；建议使用临时实例：
#   SQLITE_DB_NAME=/tmp/m2_e2e.sqlite3 PYTEST_VERSION=1 \
#     .venv/bin/python manage.py runserver 127.0.0.1:8121
#   # manage.py 辅助断言也必须指向同一库（export 后整个脚本生效）
#   export SQLITE_DB_NAME=/tmp/m2_e2e.sqlite3 PYTEST_VERSION=1
#   BASE=http://127.0.0.1:8121 bash back/docs/test/m2_inventory_e2e.sh
#   使用隔离年度 2035 与 “M2E2E-” 前缀自建自清，中途失败可重跑。
# 兼容：macOS 自带 bash 3.2——请求体先写入变量，命令替换内不嵌套转义引号。

set -u

BASE=${BASE:-http://127.0.0.1:8020}
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
BACK_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
PY="$BACK_DIR/.venv/bin/python"
OUT=${OUT:-/tmp/m2_inventory_e2e_out}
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
# Fact 行金额断言：fact_sum <file> <account_code> <1=借/2=贷>
fact_sum(){ "$PY" -c "import json;d=json.load(open('$1'));print('%.2f' % sum(float(x[$3]) for x in d['lines'] if x[0]=='$2'))" 2>/dev/null || true; }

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

# 读取某单据的过账 Fact：fact_to <doc_type> <doc_id> <file>
fact_to(){
  M2_DT="$1" M2_DID="$2" "$PY" "$BACK_DIR/manage.py" shell -c "
import json, os
from accounting.models import Fact
f = Fact.objects.filter(doc_type=os.environ['M2_DT'], doc_id=int(os.environ['M2_DID'])).order_by('-id').first()
if f is None:
    print('FACTJSON=null')
else:
    rows = [(l.account.code, str(l.amount_acct_dr), str(l.amount_acct_cr)) for l in f.lines.select_related('account')]
    print('FACTJSON=' + json.dumps({'doc_no': f.doc_no, 'lines': rows}))
" 2>/dev/null | grep '^FACTJSON=' | sed 's/^FACTJSON=//' > "$3"
}

cleanup_prefix(){
  "$PY" "$BACK_DIR/manage.py" shell -c "
from accounting.models import Fact, Period
from partners.models import BusinessPartner
from products.models import Product
from warehouse.models import (
    AttributeSet, AttributeSetInstance, Cost, CostDetail, CostQueue, InOut, Inventory,
    Lot, Movement, Replenish, ReplenishSuggestion, StockMovement, Warehouse, WarehouseGoods,
)
P = 'M2E2E-'
inouts = InOut.objects.filter(description__startswith=P)
inventories = Inventory.objects.filter(description__startswith=P)
movements = Movement.objects.filter(description__startswith=P)
Fact.objects.filter(doc_type='inout', doc_id__in=list(inouts.values_list('id', flat=True))).delete()
Fact.objects.filter(doc_type='inventory', doc_id__in=list(inventories.values_list('id', flat=True))).delete()
Fact.objects.filter(doc_type='movement', doc_id__in=list(movements.values_list('id', flat=True))).delete()
inouts.delete(); inventories.delete(); movements.delete()
skus = Product.objects.filter(title__startswith=P).values_list('skus__id', flat=True)
CostDetail.objects.filter(cost__sku_id__in=skus).delete()
CostQueue.objects.filter(cost__sku_id__in=skus).delete()
Cost.objects.filter(sku_id__in=skus).delete()
StockMovement.objects.filter(sku__product__title__startswith=P).delete()
ReplenishSuggestion.objects.filter(sku__product__title__startswith=P).delete()
Replenish.objects.filter(sku__product__title__startswith=P).delete()
Lot.objects.filter(sku__product__title__startswith=P).delete()
AttributeSetInstance.objects.filter(sku__product__title__startswith=P).delete()
AttributeSet.objects.filter(code__startswith=P).delete()
WarehouseGoods.objects.filter(warehouse__code__startswith=P).delete()
Sku_ids = list(skus)
Warehouse.objects.filter(code__startswith=P).delete()
Product.objects.filter(title__startswith=P).delete()
BusinessPartner.objects.filter(name__startswith=P).delete()
Period.objects.filter(year=2035).delete()
left = (
    InOut.objects.filter(description__startswith=P).count(),
    Inventory.objects.filter(description__startswith=P).count(),
    Movement.objects.filter(description__startswith=P).count(),
    Cost.objects.filter(sku_id__in=Sku_ids).count(),
    StockMovement.objects.filter(sku_id__in=Sku_ids).count(),
    Product.objects.filter(title__startswith=P).count(),
    BusinessPartner.objects.filter(name__startswith=P).count(),
    Warehouse.objects.filter(code__startswith=P).count(),
    Period.objects.filter(year=2035).count(),
)
print('LEFTOVER=' + '/'.join(str(n) for n in left))
" 2>&1 | grep LEFTOVER | tail -1
}

seq_capture(){
  "$PY" "$BACK_DIR/manage.py" shell -c "
import json
from core.models import NumberRule
types = ['partner', 'sku', 'inout', 'inventory', 'movement', 'inout_confirm', 'movement_confirm']
print('SEQJSON=' + json.dumps({t: n for t, n in NumberRule.objects.filter(biz_type__in=types).values_list('biz_type', 'seq')}))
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

# Cost 主档读取：cost_to <warehouse_id> <sku_id> <file>
cost_to(){
  M2_WH="$1" M2_SKU="$2" "$PY" "$BACK_DIR/manage.py" shell -c "
import json, os
from warehouse.models import Cost
c = Cost.objects.filter(warehouse_id=int(os.environ['M2_WH']), sku_id=int(os.environ['M2_SKU'])).first()
print('COSTJSON=' + json.dumps(None if c is None else {
    'quantity': str(c.quantity), 'total_value': str(c.total_value),
    'unit_cost': str(c.unit_cost), 'method': c.method,
}))
" 2>/dev/null | grep '^COSTJSON=' | sed 's/^COSTJSON=//' > "$3"
}

echo "== 0. 预清理（隔离年度 2035） =="
CLEANOUT=$(cleanup_prefix); echo "  $CLEANOUT"
seq_capture
ast_eq "取号快照" "True" "$([ -s "$OUT/seq_before.json" ] && echo True || echo False)"

echo "== 1. 登录租户 #1 与 CSRF =="
BODY=$(printf '{"username":"%s","password":"%s"}' "$T1_USER" "$T1_PWD")
req "租户登录" 200 "$OUT/login.json" -X POST "$BASE/api/auth/login/" -H "$H" -H "$J" -c "$OUT/cookie.txt" -d "$BODY"
CSRF=$(awk '$6=="csrftoken"{print $7}' "$OUT/cookie.txt")
[ -n "$CSRF" ] && ok "CSRF token 提取" "ok" || bad "CSRF token 提取" "非空" "空"
C=( -H "$H" -b "$OUT/cookie.txt" -H "$J" -H "X-CSRFToken: $CSRF" )

echo "== 2. 菜单下发与权限键 =="
req "我的菜单树" 200 "$OUT/menu.json" "${C[@]}" "$BASE/api/roles/menus/mine/"
ast_eq "菜单含库存单据" "YES" "$(mcheck route /warehouse/inouts)"
ast_eq "菜单含库存盘点" "YES" "$(mcheck route /warehouse/inventories)"
ast_eq "菜单含库存调拨" "YES" "$(mcheck route /warehouse/movements)"
ast_eq "菜单含库位与批次" "YES" "$(mcheck route /warehouse/masterdata)"
ast_eq "菜单含成本估值" "YES" "$(mcheck route /warehouse/costing)"
ast_eq "菜单含补货建议" "YES" "$(mcheck route /warehouse/replenish)"
ast_eq "库存权限键" "YES" "$(mcheck keys warehouse:inout:view warehouse:inout:create warehouse:inout:complete warehouse:inventory:view warehouse:inventory:create warehouse:movement:view warehouse:movement:create warehouse:masterdata:view warehouse:masterdata:manage warehouse:cost:view warehouse:replenish:view warehouse:replenish:run)"

echo "== 3. 生成 2035 年度期间 =="
req "生成 2035 期间" 201 "$OUT/p2035.json" -X POST "$BASE/api/accounting/periods/ensure-year/" "${C[@]}" -d '{"year":2035}'
ast_eq "2035 新建 12 期" 12 "$(jget "$OUT/p2035.json" "['created']")"
req "2035 期间幂等" 200 "$OUT/p2035b.json" -X POST "$BASE/api/accounting/periods/ensure-year/" "${C[@]}" -d '{"year":2035}'
ast_eq "2035 重复生成 0" 0 "$(jget "$OUT/p2035b.json" "['created']")"

echo "== 4. 夹具 =="
STAMP=$(date +%s)
BODY=$(printf '{"type":"supplier","name":"M2E2E-供应商-%s"}' "$STAMP")
req "创建供应商" 201 "$OUT/supplier.json" -X POST "$BASE/api/partners/create/" "${C[@]}" -d "$BODY"
SUP=$(jget "$OUT/supplier.json" "['id']")
BODY=$(printf '{"type":"customer","name":"M2E2E-客户-%s"}' "$STAMP")
req "创建客户" 201 "$OUT/customer.json" -X POST "$BASE/api/partners/create/" "${C[@]}" -d "$BODY"
CUST=$(jget "$OUT/customer.json" "['id']")

BODY=$(printf '{"title":"M2E2E-批次商品-%s","summary":"m2 e2e","content":"<p>e2e</p>","status":"published","material_type":"raw","has_specs":false,"price":"10.00","categories":[],"tags":[]}' "$STAMP")
req "创建批次商品" 201 "$OUT/product_a.json" -X POST "$BASE/api/products/create/" "${C[@]}" -d "$BODY"
PA=$(jget "$OUT/product_a.json" "['id']")
SKU_A=$(jget "$OUT/product_a.json" "['skus'][0]['id']")
BODY=$(printf '{"title":"M2E2E-FIFO商品-%s","summary":"m2 e2e","content":"<p>e2e</p>","status":"published","material_type":"raw","has_specs":false,"price":"10.00","categories":[],"tags":[]}' "$STAMP")
req "创建 FIFO 商品" 201 "$OUT/product_b.json" -X POST "$BASE/api/products/create/" "${C[@]}" -d "$BODY"
SKU_B=$(jget "$OUT/product_b.json" "['skus'][0]['id']")
BODY=$(printf '{"title":"M2E2E-序列商品-%s","summary":"m2 e2e","content":"<p>e2e</p>","status":"published","material_type":"raw","has_specs":false,"price":"10.00","categories":[],"tags":[]}' "$STAMP")
req "创建序列商品" 201 "$OUT/product_c.json" -X POST "$BASE/api/products/create/" "${C[@]}" -d "$BODY"
SKU_C=$(jget "$OUT/product_c.json" "['skus'][0]['id']")
BODY=$(printf '{"title":"M2E2E-零成本商品-%s","summary":"m2 e2e","content":"<p>e2e</p>","status":"published","material_type":"raw","has_specs":false,"price":"10.00","categories":[],"tags":[]}' "$STAMP")
req "创建零成本商品" 201 "$OUT/product_d.json" -X POST "$BASE/api/products/create/" "${C[@]}" -d "$BODY"
SKU_D=$(jget "$OUT/product_d.json" "['skus'][0]['id']")

# 商品开关（批次/序列）走模型层，接口未暴露：与后端同库直接设置
PA_FLAG=$(M2_PID="$PA" "$PY" "$BACK_DIR/manage.py" shell -c "
import os
from products.models import Product
Product.objects.filter(pk=int(os.environ['M2_PID'])).update(track_lot=True)
print('FLAGS=%s' % Product.objects.get(pk=int(os.environ['M2_PID'])).track_lot)
" 2>&1 | grep FLAGS | tail -1)
ast_eq "批次商品启用批次管理" "FLAGS=True" "$PA_FLAG"
PC_FLAG=$(M2_PID=$(jget "$OUT/product_c.json" "['id']") "$PY" "$BACK_DIR/manage.py" shell -c "
import os
from products.models import Product
Product.objects.filter(pk=int(os.environ['M2_PID'])).update(track_serial=True)
print('FLAGS=%s' % Product.objects.get(pk=int(os.environ['M2_PID'])).track_serial)
" 2>&1 | grep FLAGS | tail -1)
ast_eq "序列商品启用序列号管理" "FLAGS=True" "$PC_FLAG"

BODY=$(printf '{"name":"M2E2E-仓A-%s","code":"M2E2E-WHA-%s","type":"self","contact":"e2e","phone":"13800000000","province":"上海市","city":"上海市","district":"浦东新区","address":"e2e A"}' "$STAMP" "$STAMP")
req "创建仓库 A" 201 "$OUT/wh_a.json" -X POST "$BASE/api/warehouse/create/" "${C[@]}" -d "$BODY"
WH_A=$(jget "$OUT/wh_a.json" "['id']")
BODY=$(printf '{"name":"M2E2E-仓B-%s","code":"M2E2E-WHB-%s","type":"self","contact":"e2e","phone":"13800000000","province":"上海市","city":"上海市","district":"浦东新区","address":"e2e B"}' "$STAMP" "$STAMP")
req "创建仓库 B" 201 "$OUT/wh_b.json" -X POST "$BASE/api/warehouse/create/" "${C[@]}" -d "$BODY"
WH_B=$(jget "$OUT/wh_b.json" "['id']")
req "仓库 A 默认库位" 200 "$OUT/loc_a.json" "${C[@]}" "$BASE/api/warehouse/locators/?warehouse_id=$WH_A"
LOC_A=$(jget "$OUT/loc_a.json" "['results'][0]['id']")
req "仓库 B 默认库位" 200 "$OUT/loc_b.json" "${C[@]}" "$BASE/api/warehouse/locators/?warehouse_id=$WH_B"
LOC_B=$(jget "$OUT/loc_b.json" "['results'][0]['id']")
ast_eq "仓库 A 默认库位编码" "DEFAULT" "$(jget "$OUT/loc_a.json" "['results'][0]['code']")"

BODY=$(printf '{"sku_id":%s,"code":"M2E2E-LOT-%s","status":"active","note":"e2e"}' "$SKU_A" "$STAMP")
req "创建批次" 201 "$OUT/lot.json" -X POST "$BASE/api/warehouse/lots/" "${C[@]}" -d "$BODY"
LOT=$(jget "$OUT/lot.json" "['id']")
BODY=$(printf '{"code":"M2E2E-AS-%s","name":"M2E2E-属性集","attributes":["批号","生产日期"],"is_active":true}' "$STAMP")
req "创建属性集" 201 "$OUT/aset.json" -X POST "$BASE/api/warehouse/attribute-sets/" "${C[@]}" -d "$BODY"
ASET=$(jget "$OUT/aset.json" "['id']")
BODY=$(printf '{"sku_id":%s,"attribute_set_id":%s,"code":"M2E2E-ASI-%s","attributes":{"批号":"L1"},"description":"e2e"}' "$SKU_A" "$ASET" "$STAMP")
req "创建属性集实例" 201 "$OUT/asi.json" -X POST "$BASE/api/warehouse/attribute-instances/" "${C[@]}" -d "$BODY"
ASI=$(jget "$OUT/asi.json" "['id']")
ast_eq "属性集实例归属 SKU" "$SKU_A" "$(jget "$OUT/asi.json" "['sku']")"

if [ -z "$SUP" ] || [ -z "$CUST" ] || [ -z "$SKU_A" ] || [ -z "$SKU_B" ] || [ -z "$SKU_C" ] || [ -z "$SKU_D" ] || [ -z "$WH_A" ] || [ -z "$WH_B" ] || [ -z "$LOC_A" ] || [ -z "$LOT" ]; then
  bad "夹具 id 齐全" "partner/sku/warehouse/locator/lot" "SUP=$SUP CUST=$CUST SKUA=$SKU_A WH=$WH_A LOC=$LOC_A LOT=$LOT"
else
  ok "夹具就绪" "SUP=$SUP WH_A=$WH_A WH_B=$WH_B SKU_A=$SKU_A LOT=$LOT"
fi

# 同库校验：manage.py 辅助断言必须与 API 服务指向同一数据库（临时实例需 export SQLITE_DB_NAME）
SAME_DB=$(M2_WH="$WH_A" "$PY" "$BACK_DIR/manage.py" shell -c "
import os
from warehouse.models import Warehouse
print('SAME=%s' % Warehouse.objects.filter(pk=int(os.environ['M2_WH'])).exists())
" 2>/dev/null | grep '^SAME=' | tail -1)
ast_eq "manage.py 与 API 同库" "SAME=True" "$SAME_DB"

# 便捷封装：创建并完成出入库单
make_inout(){
  local name=$1 io=$2 wh=$3 partner=$4 cost=$5 serial=$6 lot=$7 outfile=$8
  local body code costf
  costf=""
  [ -n "$cost" ] && costf=$(printf ',"unit_cost":%s' "$cost")
  if [ -n "$lot" ]; then
    body=$(printf '{"io_type":"%s","warehouse_id":%s,"partner_id":%s,"doc_date":"2035-01-05","description":"M2E2E-%s","lines":[{"sku_id":%s,"quantity":%s%s,"lot_id":%s}]}' "$io" "$wh" "$partner" "$name" "$SKU_X" "$QTY" "$costf" "$lot")
  else
    body=$(printf '{"io_type":"%s","warehouse_id":%s,"partner_id":%s,"doc_date":"2035-01-05","description":"M2E2E-%s","lines":[{"sku_id":%s,"quantity":%s%s,"serial_no":"%s"}]}' "$io" "$wh" "$partner" "$name" "$SKU_X" "$QTY" "$costf" "$serial")
  fi
  code=$(curl -s -o "$outfile" -w '%{http_code}' -X POST "$BASE/api/warehouse/inouts/create/" "${C[@]}" -d "$body")
  if [ "$code" != "201" ]; then echo "CREATE_FAILED:$code"; return 1; fi
  local id
  id=$(jget "$outfile" "['id']")
  code=$(curl -s -o "$OUT/${name}_done.json" -w '%{http_code}' -X POST "$BASE/api/warehouse/inouts/$id/complete/" "${C[@]}")
  echo "$code:$id"
}

echo "== 5. 采购入库 10@10（批次） =="
SKU_X=$SKU_A; QTY=10
R=$(make_inout "RECV-1" "purchase_receipt" "$WH_A" "$SUP" 10 "" "$LOT" "$OUT/recv1.json")
ast_eq "采购入库完成" "200:" "$(echo "$R" | cut -d: -f1):"
RECV1=$(echo "$R" | cut -d: -f2)
ast_eq "采购入库状态已过账" "Y" "$(jget "$OUT/RECV-1_done.json" "['posted']")"
cost_to "$WH_A" "$SKU_A" "$OUT/cost1.json"
ast_eq "库存数量 10" "10.0000" "$(jget "$OUT/cost1.json" "['quantity']")"
ast_eq "库存金额 100" "100.00" "$(jget "$OUT/cost1.json" "['total_value']")"
ast_eq "移动平均单位成本 10" "10.0000" "$(jget "$OUT/cost1.json" "['unit_cost']")"
fact_to inout "$RECV1" "$OUT/fact_recv1.json"
ast_eq "入库 Fact 借方 1405 合计" "100.00" "$(fact_sum "$OUT/fact_recv1.json" 1405 1)"
ast_eq "入库 Fact 贷方 220202 合计" "100.00" "$(fact_sum "$OUT/fact_recv1.json" 220202 2)"

echo "== 6. 第二笔采购入库 10@20 =="
QTY=10
R=$(make_inout "RECV-2" "purchase_receipt" "$WH_A" "$SUP" 20 "" "$LOT" "$OUT/recv2.json")
ast_eq "第二笔入库完成" "200:" "$(echo "$R" | cut -d: -f1):"
cost_to "$WH_A" "$SKU_A" "$OUT/cost2.json"
ast_eq "库存数量 20" "20.0000" "$(jget "$OUT/cost2.json" "['quantity']")"
ast_eq "库存金额 300" "300.00" "$(jget "$OUT/cost2.json" "['total_value']")"
ast_eq "移动平均单位成本 15" "15.0000" "$(jget "$OUT/cost2.json" "['unit_cost']")"

echo "== 7. 销售出库 4 =="
QTY=4
R=$(make_inout "ISSUE-1" "sales_issue" "$WH_A" "$CUST" "" "" "$LOT" "$OUT/issue1.json")
ast_eq "销售出库完成" "200:" "$(echo "$R" | cut -d: -f1):"
ISSUE1=$(echo "$R" | cut -d: -f2)
cost_to "$WH_A" "$SKU_A" "$OUT/cost3.json"
ast_eq "出库后数量 16" "16.0000" "$(jget "$OUT/cost3.json" "['quantity']")"
ast_eq "出库后金额 240" "240.00" "$(jget "$OUT/cost3.json" "['total_value']")"
fact_to inout "$ISSUE1" "$OUT/fact_issue1.json"
ast_eq "出库 Fact 借 6301" "60.00" "$(fact_sum "$OUT/fact_issue1.json" 6301 1)"
ast_eq "出库 Fact 贷 1405" "60.00" "$(fact_sum "$OUT/fact_issue1.json" 1405 2)"

echo "== 8. 客户退货 2 =="
QTY=2
R=$(make_inout "RET-CUST" "customer_return" "$WH_A" "$CUST" "" "" "$LOT" "$OUT/retcust.json")
ast_eq "客户退货完成" "200:" "$(echo "$R" | cut -d: -f1):"
RETC=$(echo "$R" | cut -d: -f2)
cost_to "$WH_A" "$SKU_A" "$OUT/cost4.json"
ast_eq "客户退货后数量 18" "18.0000" "$(jget "$OUT/cost4.json" "['quantity']")"
ast_eq "客户退货后金额 270" "270.00" "$(jget "$OUT/cost4.json" "['total_value']")"
fact_to inout "$RETC" "$OUT/fact_retcust.json"
ast_eq "客户退货 Fact 借 1405" "30.00" "$(fact_sum "$OUT/fact_retcust.json" 1405 1)"
ast_eq "客户退货 Fact 贷 6301" "30.00" "$(fact_sum "$OUT/fact_retcust.json" 6301 2)"

echo "== 9. 供应商退货 1 =="
QTY=1
R=$(make_inout "RET-SUP" "supplier_return" "$WH_A" "$SUP" "" "" "$LOT" "$OUT/retsup.json")
ast_eq "供应商退货完成" "200:" "$(echo "$R" | cut -d: -f1):"
RETS=$(echo "$R" | cut -d: -f2)
cost_to "$WH_A" "$SKU_A" "$OUT/cost5.json"
ast_eq "供应商退货后数量 17" "17.0000" "$(jget "$OUT/cost5.json" "['quantity']")"
ast_eq "供应商退货后金额 255" "255.00" "$(jget "$OUT/cost5.json" "['total_value']")"
fact_to inout "$RETS" "$OUT/fact_retsup.json"
ast_eq "供应商退货 Fact 借 220202" "15.00" "$(fact_sum "$OUT/fact_retsup.json" 220202 1)"
ast_eq "供应商退货 Fact 贷 1405" "15.00" "$(fact_sum "$OUT/fact_retsup.json" 1405 2)"

echo "== 10. 调拨 A→B 3 =="
BODY=$(printf '{"from_warehouse_id":%s,"to_warehouse_id":%s,"doc_date":"2035-01-06","description":"M2E2E-TRANSFER","lines":[{"sku_id":%s,"quantity":3,"from_locator_id":%s,"to_locator_id":%s,"lot_id":%s}]}' "$WH_A" "$WH_B" "$SKU_A" "$LOC_A" "$LOC_B" "$LOT")
req "创建调拨单" 201 "$OUT/mov.json" -X POST "$BASE/api/warehouse/movements/docs/create/" "${C[@]}" -d "$BODY"
MOV=$(jget "$OUT/mov.json" "['id']")
req "完成调拨单" 200 "$OUT/mov_done.json" -X POST "$BASE/api/warehouse/movements/docs/$MOV/complete/" "${C[@]}"
ast_eq "调拨完成状态" "CO" "$(jget "$OUT/mov_done.json" "['doc_status']")"
cost_to "$WH_A" "$SKU_A" "$OUT/cost6a.json"
cost_to "$WH_B" "$SKU_A" "$OUT/cost6b.json"
ast_eq "调拨后 A 数量 14" "14.0000" "$(jget "$OUT/cost6a.json" "['quantity']")"
ast_eq "调拨后 B 数量 3" "3.0000" "$(jget "$OUT/cost6b.json" "['quantity']")"
ast_eq "调拨后 B 金额 45" "45.00" "$(jget "$OUT/cost6b.json" "['total_value']")"
fact_to movement "$MOV" "$OUT/fact_mov.json"
ast_eq "调拨 Fact 借方 1405" "45.00" "$(fact_sum "$OUT/fact_mov.json" 1405 1)"
ast_eq "调拨 Fact 贷方 1405" "45.00" "$(fact_sum "$OUT/fact_mov.json" 1405 2)"

echo "== 11. 盘点 A 实盘 12 =="
BODY=$(printf '{"warehouse_id":%s,"doc_date":"2035-01-07","description":"M2E2E-INV","lines":[{"sku_id":%s,"quantity":12,"counted_quantity":12,"locator_id":%s,"lot_id":%s}]}' "$WH_A" "$SKU_A" "$LOC_A" "$LOT")
req "创建盘点单" 201 "$OUT/inventory.json" -X POST "$BASE/api/warehouse/inventories/create/" "${C[@]}" -d "$BODY"
INV=$(jget "$OUT/inventory.json" "['id']")
ast_eq "盘点冻结账面 14" "14" "$(jget "$OUT/inventory.json" "['lines'][0]['book_quantity']")"
req "完成盘点单" 200 "$OUT/inventory_done.json" -X POST "$BASE/api/warehouse/inventories/$INV/complete/" "${C[@]}"
ast_eq "盘点差异已过账 -2" "-2" "$(jget "$OUT/inventory_done.json" "['lines'][0]['applied_quantity']")"
cost_to "$WH_A" "$SKU_A" "$OUT/cost7.json"
ast_eq "盘点后 A 数量 12" "12.0000" "$(jget "$OUT/cost7.json" "['quantity']")"
ast_eq "盘点后 A 金额 180" "180.00" "$(jget "$OUT/cost7.json" "['total_value']")"
fact_to inventory "$INV" "$OUT/fact_inv.json"
ast_eq "盘亏 Fact 借 1901" "30.00" "$(fact_sum "$OUT/fact_inv.json" 1901 1)"
ast_eq "盘亏 Fact 贷 1405" "30.00" "$(fact_sum "$OUT/fact_inv.json" 1405 2)"

echo "== 12. 批次正反向追溯 =="
req "批次追溯" 200 "$OUT/trace_lot.json" "${C[@]}" "$BASE/api/warehouse/trace/lot/$LOT/"
ast_eq "批次流水 8 条" 8 "$(jexp "$OUT/trace_lot.json" "len(d['movements'])")"
ast_eq "批次来源单据含采购入库" "YES" "$(jexp "$OUT/trace_lot.json" "'YES' if '$(jget "$OUT/recv1.json" "['doc_no']")' in d['biz_refs'] else 'NO'")"
ast_eq "批次来源单据含销售出库" "YES" "$(jexp "$OUT/trace_lot.json" "'YES' if '$(jget "$OUT/issue1.json" "['doc_no']")' in d['biz_refs'] else 'NO'")"
ISSUE1_NO=$(jget "$OUT/issue1.json" "['doc_no']")
req "单据追溯（销售出库）" 200 "$OUT/trace_doc.json" "${C[@]}" "$BASE/api/warehouse/trace/document/?doc_no=$ISSUE1_NO"
ast_eq "出库单正查批次 L1" "YES" "$(jexp "$OUT/trace_doc.json" "'YES' if any(l['id']==$LOT for l in d['lots']) else 'NO'")"
ast_eq "出库单流水 1 条" 1 "$(jexp "$OUT/trace_doc.json" "len(d['movements'])")"

echo "== 13. 序列号自动取号 / 指定出库 / 追溯 =="
SKU_X=$SKU_C; QTY=2
R=$(make_inout "RECV-SN" "purchase_receipt" "$WH_A" "$SUP" 0 "" "" "$OUT/recv_sn.json")
ast_eq "序列商品入库完成" "200:" "$(echo "$R" | cut -d: -f1):"
RECV_SN=$(echo "$R" | cut -d: -f2)
SERIALS=$(jget "$OUT/RECV-SN_done.json" "['lines'][0]['serial_no']")
ast_has "入库自动取号" "SN" "$SERIALS"
SER1=$(echo "$SERIALS" | cut -d, -f1)
BODY=$(printf '{"io_type":"sales_issue","warehouse_id":%s,"doc_date":"2035-01-08","description":"M2E2E-SN-NO-SERIAL","lines":[{"sku_id":%s,"quantity":1}]}' "$WH_A" "$SKU_C")
req "创建缺序列号出库单" 201 "$OUT/sn_bad.json" -X POST "$BASE/api/warehouse/inouts/create/" "${C[@]}" -d "$BODY"
SNBAD=$(jget "$OUT/sn_bad.json" "['id']")
req "缺序列号完成被拒" 400 "$OUT/sn_bad_done.json" -X POST "$BASE/api/warehouse/inouts/$SNBAD/complete/" "${C[@]}"
ast_has "缺序列号错误信息" "序列号" "$(jget "$OUT/sn_bad_done.json" "['error']")"
BODY=$(printf '{"io_type":"sales_issue","warehouse_id":%s,"doc_date":"2035-01-08","description":"M2E2E-SN-ISSUE","lines":[{"sku_id":%s,"quantity":2,"serial_no":"%s"}]}' "$WH_A" "$SKU_C" "$SERIALS")
req "创建指定序列号出库单" 201 "$OUT/sn_issue.json" -X POST "$BASE/api/warehouse/inouts/create/" "${C[@]}" -d "$BODY"
SNISSUE=$(jget "$OUT/sn_issue.json" "['id']")
req "完成指定序列号出库" 200 "$OUT/sn_issue_done.json" -X POST "$BASE/api/warehouse/inouts/$SNISSUE/complete/" "${C[@]}"
req "序列号追溯" 200 "$OUT/trace_sn.json" "${C[@]}" "$BASE/api/warehouse/trace/serial/?serial_no=$SER1"
ast_eq "序列号流水 2 条" 2 "$(jexp "$OUT/trace_sn.json" "len(d['movements'])")"
ast_eq "序列号追溯含出入库类型" "purchase_in,sale_out" "$(jexp "$OUT/trace_sn.json" "','.join(sorted({m['biz_type'] for m in d['movements']}))")"

echo "== 14. 补货规则与净需求 =="
BODY=$(printf '{"warehouse_id":%s,"sku_id":%s,"min_qty":10,"max_qty":50,"safety_qty":0,"reorder_point":20,"is_active":true}' "$WH_A" "$SKU_A")
req "保存补货规则" 201 "$OUT/replenish_rule.json" -X POST "$BASE/api/warehouse/replenish/" "${C[@]}" -d "$BODY"
BODY=$(printf '{"warehouse_id":%s}' "$WH_A")
req "运行补货计算" 200 "$OUT/replenish_run.json" -X POST "$BASE/api/warehouse/replenish/run/" "${C[@]}" -d "$BODY"
ast_eq "生成补货建议 1 条" 1 "$(jget "$OUT/replenish_run.json" "['count']")"
ast_eq "建议现库存 12" 12 "$(jget "$OUT/replenish_run.json" "['results'][0]['on_hand']")"
ast_eq "建议补货 38" 38 "$(jget "$OUT/replenish_run.json" "['results'][0]['suggested_qty']")"
req "补货建议列表" 200 "$OUT/replenish_list.json" "${C[@]}" "$BASE/api/warehouse/replenish-suggestions/?warehouse_id=$WH_A&status=open"
ast_eq "待处理建议 1 条" 1 "$(jget "$OUT/replenish_list.json" "['count']")"

echo "== 15. FIFO 多层成本 =="
FLAG=$(M2_METHOD=fifo "$PY" "$BACK_DIR/manage.py" shell -c "
import os
from finance.models import AccountingProfile
p = AccountingProfile.objects.first()
p.costing_method = os.environ['M2_METHOD']; p.save(update_fields=['costing_method'])
print('METHOD=%s' % p.costing_method)
" 2>&1 | grep METHOD | tail -1)
ast_eq "切换 FIFO 计价" "METHOD=fifo" "$FLAG"
SKU_X=$SKU_B; QTY=10
R=$(make_inout "FIFO-1" "purchase_receipt" "$WH_B" "$SUP" 10 "" "" "$OUT/fifo1.json")
ast_eq "FIFO 首批入库" "200:" "$(echo "$R" | cut -d: -f1):"
QTY=10
R=$(make_inout "FIFO-2" "purchase_receipt" "$WH_B" "$SUP" 20 "" "" "$OUT/fifo2.json")
ast_eq "FIFO 次批入库" "200:" "$(echo "$R" | cut -d: -f1):"
QTY=15
R=$(make_inout "FIFO-OUT" "sales_issue" "$WH_B" "$CUST" "" "" "" "$OUT/fifo_out.json")
ast_eq "FIFO 出库完成" "200:" "$(echo "$R" | cut -d: -f1):"
FIFO_OUT=$(echo "$R" | cut -d: -f2)
cost_to "$WH_B" "$SKU_B" "$OUT/cost_fifo.json"
ast_eq "FIFO 余量 5" "5.0000" "$(jget "$OUT/cost_fifo.json" "['quantity']")"
ast_eq "FIFO 余额 100" "100.00" "$(jget "$OUT/cost_fifo.json" "['total_value']")"
ast_eq "FIFO 剩余层单价 20" "20.0000" "$(jget "$OUT/cost_fifo.json" "['unit_cost']")"
fact_to inout "$FIFO_OUT" "$OUT/fact_fifo_out.json"
ast_eq "FIFO 出库成本 200（10@10+5@20）" "200.00" "$(fact_sum "$OUT/fact_fifo_out.json" 6301 1)"
BODY=$(printf '{"warehouse_id":%s,"sku_id":%s}' "$WH_B" "$SKU_B")
req "FIFO 成本流水" 200 "$OUT/cost_details.json" "${C[@]}" "$BASE/api/warehouse/cost-details/?warehouse_id=$WH_B&sku_id=$SKU_B"
ast_eq "FIFO 出库明细单位成本 13.3333" "13.3333" "$(jexp "$OUT/cost_details.json" "[str(round(float(r['unit_cost']),4)) for r in d['results'] if r['direction']=='out'][0]")"

echo "== 16. 零成本入库 =="
SKU_X=$SKU_D; QTY=5
R=$(make_inout "ZERO" "purchase_receipt" "$WH_B" "$SUP" 0 "" "" "$OUT/zero.json")
ast_eq "零成本入库完成" "200:" "$(echo "$R" | cut -d: -f1):"
ZERO=$(echo "$R" | cut -d: -f2)
ast_eq "零成本仍标记已过账" "Y" "$(jget "$OUT/ZERO_done.json" "['posted']")"
fact_to inout "$ZERO" "$OUT/fact_zero.json"
ast_eq "零成本不生成 Fact" "null" "$(cat "$OUT/fact_zero.json" 2>/dev/null | tr -d '\n')"
cost_to "$WH_B" "$SKU_D" "$OUT/cost_zero.json"
ast_eq "零成本库存数量 5" "5.0000" "$(jget "$OUT/cost_zero.json" "['quantity']")"
ast_eq "零成本库存金额 0" "0.00" "$(jget "$OUT/cost_zero.json" "['total_value']")"

echo "== 17. 负库存拦截（开关默认关闭） =="
SKU_X=$SKU_A; QTY=100
R=$(make_inout "NEG" "sales_issue" "$WH_A" "$CUST" "" "" "$LOT" "$OUT/neg.json")
NEG_ID=$(echo "$R" | cut -d: -f2)
ast_eq "超量出库被拒" 400 "$(echo "$R" | cut -d: -f1)"
ast_has "负库存错误信息" "库存不足" "$(jget "$OUT/NEG_done.json" "['error']")"
BODY=$(printf '{"io_type":"sales_issue","warehouse_id":%s,"doc_date":"2035-01-09","description":"M2E2E-CLOSE-NEG","lines":[{"sku_id":%s,"quantity":1,"lot_id":%s}]}' "$WH_A" "$SKU_A" "$LOT")
req "草稿超量出库单留待清理" 201 "$OUT/neg_draft.json" -X POST "$BASE/api/warehouse/inouts/create/" "${C[@]}" -d "$BODY"

echo "== 18. 估值与 Cost / Fact 三方一致 =="
# 估值报表按测试仓库过滤（隔离库可能含其他仓库存量）
req "库存估值报表 A" 200 "$OUT/valuation_a.json" "${C[@]}" "$BASE/api/warehouse/valuation/?warehouse_id=$WH_A"
req "库存估值报表 B" 200 "$OUT/valuation_b.json" "${C[@]}" "$BASE/api/warehouse/valuation/?warehouse_id=$WH_B"
VAL_A=$(jexp "$OUT/valuation_a.json" "round(float(d['total_value']),2)")
VAL_B=$(jexp "$OUT/valuation_b.json" "round(float(d['total_value']),2)")
ast_eq "估值合计 325" "325.0" "$(python3 -c "print(round($VAL_A+$VAL_B,2))" 2>/dev/null)"
VALUATION_SUM=$(python3 -c "
import json
rows = json.load(open('$OUT/valuation_a.json'))['rows'] + json.load(open('$OUT/valuation_b.json'))['rows']
print(round(sum(float(r['total_value']) for r in rows), 2))
" 2>/dev/null)
ast_eq "估值行合计与表头一致" "325.0" "$VALUATION_SUM"
FACT_NET=$(M2_YEAR=2035 "$PY" "$BACK_DIR/manage.py" shell -c "
import os
from accounting.models import FactLine
from django.db.models import Sum
year = int(os.environ['M2_YEAR'])
debit = FactLine.objects.filter(account__code='1405', fact__period__year=year).aggregate(v=Sum('amount_acct_dr'))['v'] or 0
credit = FactLine.objects.filter(account__code='1405', fact__period__year=year).aggregate(v=Sum('amount_acct_cr'))['v'] or 0
print('FACTNET=%.2f' % (debit - credit))
" 2>&1 | grep FACTNET | tail -1 | sed 's/FACTNET=//')
ast_eq "Fact 1405 净额与估值一致 325" "325.00" "$FACT_NET"
COST_SUM=$(M2_WH_A="$WH_A" M2_WH_B="$WH_B" "$PY" "$BACK_DIR/manage.py" shell -c "
import os
from warehouse.models import Cost
from django.db.models import Sum
ids = [int(os.environ['M2_WH_A']), int(os.environ['M2_WH_B'])]
print('COSTSUM=%.2f' % (Cost.objects.filter(warehouse_id__in=ids).aggregate(v=Sum('total_value'))['v'] or 0))
" 2>&1 | grep COSTSUM | tail -1 | sed 's/COSTSUM=//')
ast_eq "Cost 聚合合计 325" "325.00" "$COST_SUM"

echo "== 19. 终清理与残留核验 =="
CLEANOUT=$(cleanup_prefix); echo "  $CLEANOUT"
seq_restore
M2_METHOD=moving_average "$PY" "$BACK_DIR/manage.py" shell -c "
import os
from finance.models import AccountingProfile
p = AccountingProfile.objects.first()
if p is not None:
    p.costing_method = 'moving_average'; p.save(update_fields=['costing_method'])
print('METHOD=moving_average')
" 2>/dev/null | grep METHOD | tail -1 || true
ast_eq "残留核验全 0" "LEFTOVER=0/0/0/0/0/0/0/0/0" "$CLEANOUT"

echo
echo "RESULT: PASS=$PASS FAIL=$FAIL"
[ "$FAIL" -eq 0 ]
