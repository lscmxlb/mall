#!/bin/bash
# M4-1 生产增强验收 E2E：独立需求 / 销售预测 / 资源排程 / MRP 净需求 / DocProduction 过账
#
# 覆盖 9 组场景（登录/CSRF 仅计一次）：
#   0  预清理（M4E2E- 前缀）+ 取号序列快照
#   1  登录租户 #1 与 CSRF
#   2  菜单下发：四条计划路由与 production:demand|forecast|mrp|resource:* 权限键
#   3  夹具（shell）：成品/原料/外购 SKU、启用 BOM、期初库存、年度期间
#   4  独立需求：D20 取号 DM、明细缺省日期、重复 SKU 400、生效/关闭/删除守卫
#   5  销售预测：FC 取号、期间校验、生效/关闭
#   6  生产单：创建 → 确认 → 资源占用（冲突 400/负荷/取消排程/删除守卫）
#   7  生产单：领料 → 工费 → 完工自动结单 → 成本汇总 → 自动过账 / 手动幂等
#   8  MRP：毛需求（需求+预测）− 在库 → 生产/采购建议；GET/POST 一致
#   9  终清理残留 0 + 取号序列还原
#
# 用法（密码只从环境变量读取，不写入仓库）：
#   export T1_PWD=...
#   bash back/docs/test/m4_planning_e2e.sh
#
# 前置：后端运行于 127.0.0.1:8020（BASE 可覆盖），与 manage.py 同库。
# 隔离：建议使用临时实例（不触碰本机 8020 开发库/进程）：
#   cp back/db.sqlite3 /tmp/m4_planning_e2e.sqlite3
#   SQLITE_DB_NAME=/tmp/m4_planning_e2e.sqlite3 PYTEST_VERSION=1 \
#     back/.venv/bin/python back/manage.py runserver 127.0.0.1:8121
#   export SQLITE_DB_NAME=/tmp/m4_planning_e2e.sqlite3 PYTEST_VERSION=1
#   BASE=http://127.0.0.1:8121 bash back/docs/test/m4_planning_e2e.sh
#   使用 “M4E2E-” 前缀自建自清，中途失败可重跑。
# 兼容：macOS 自带 bash 3.2——请求体先写入变量，命令替换内不嵌套转义引号。

set -u

BASE=${BASE:-http://127.0.0.1:8020}
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
BACK_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
PY="$BACK_DIR/.venv/bin/python"
OUT=${OUT:-/tmp/m4_planning_e2e_out}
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
from accounting.models import Fact
from products.models import Product, Sku
from production.models import (
    Bom, Demand, DemandLine, Forecast, ForecastLine, ProductionOrder,
    Resource, ResourceAssignment,
)
from warehouse.models import Cost, StockMovement, WarehouseGoods

P = 'M4E2E-'
product_ids = list(Product.objects.filter(title__startswith=P).values_list('id', flat=True))
sku_ids = list(Sku.objects.filter(product_id__in=product_ids).values_list('id', flat=True))
order_ids = list(
    ProductionOrder.objects.filter(sku_id__in=sku_ids).values_list('id', flat=True)
)

Fact.objects.filter(doc_type='production', doc_id__in=order_ids).delete()
ResourceAssignment.objects.filter(order_id__in=order_ids).delete()
ProductionOrder.objects.filter(pk__in=order_ids).delete()
Demand.objects.filter(note__startswith=P).delete()
Forecast.objects.filter(note__startswith=P).delete()
Resource.objects.filter(name__startswith=P).delete()
StockMovement.objects.filter(sku_id__in=sku_ids).delete()
Cost.objects.filter(sku_id__in=sku_ids).delete()
WarehouseGoods.objects.filter(sku_id__in=sku_ids).delete()
Bom.objects.filter(sku_id__in=sku_ids).delete()
Sku.objects.filter(id__in=sku_ids).delete()
Product.objects.filter(id__in=product_ids).delete()
print('CLEANED products=%d skus=%d orders=%d' % (
    len(product_ids), len(sku_ids), len(order_ids)))
PYEOF
)"
}

seq_capture(){
  "$PY" "$BACK_DIR/manage.py" shell -c "
import json
from core.models import NumberRule
biz = ['bom', 'production_order', 'demand', 'forecast', 'resource']
data = {r.biz_type: r.seq for r in NumberRule.objects.filter(biz_type__in=biz)}
json.dump(data, open('$OUT/seq_before.json', 'w'))
print('SEQC=%d' % len(data))
" 2>&1 | grep SEQC | tail -1
}

seq_restore(){
  "$PY" "$BACK_DIR/manage.py" shell -c "
import json
from core.models import NumberRule
data = json.load(open('$OUT/seq_before.json'))
for biz, seq in data.items():
    NumberRule.objects.filter(biz_type=biz).update(seq=seq)
print('SEQRESTORED=%d' % len(data))
" 2>&1 | grep SEQRESTORED | tail -1
}

echo "== 0. 预清理（M4E2E- 前缀） =="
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

echo "== 2. 菜单与权限键 =="
req "我的菜单树" 200 "$OUT/menu.json" "${C[@]}" "$BASE/api/roles/menus/mine/"
ast_eq "菜单路由 /production/demands" "YES" "$(mcheck route /production/demands)"
ast_eq "菜单路由 /production/forecasts" "YES" "$(mcheck route /production/forecasts)"
ast_eq "菜单路由 /production/mrp" "YES" "$(mcheck route /production/mrp)"
ast_eq "菜单路由 /production/resources" "YES" "$(mcheck route /production/resources)"
ast_eq "计划权限键" "YES" "$(mcheck keys production:demand:view production:demand:create production:demand:status production:forecast:view production:forecast:create production:mrp:view production:mrp:run production:resource:view production:resource:assign production:order:post)"

echo "== 3. 夹具（商品/SKU/BOM/期初库存/期间） =="
FIX=$("$PY" "$BACK_DIR/manage.py" shell -c "
from decimal import Decimal
from accounting.services import default_schema, ensure_year_periods
from accounting.models import SchemaDefaultAccount
from products.models import Product, Sku
from production import services
from warehouse.models import Warehouse
from warehouse.services import record_movement
from django.utils import timezone

P = 'M4E2E-'
fg_p = Product.objects.create(title=P + '成品', material_type='finished')
fg = Sku.objects.create(product=fg_p, price=Decimal('30'))
raw_p = Product.objects.create(title=P + '原料', material_type='raw')
raw = Sku.objects.create(product=raw_p, price=Decimal('10'), cost=Decimal('5'))
buy_p = Product.objects.create(title=P + '外购件', material_type='raw')
buy = Sku.objects.create(product=buy_p, price=Decimal('10'), cost=Decimal('8'))
bom = services.create_bom(sku=fg, items=[
    {'sku': raw, 'quantity': Decimal('2'), 'loss_rate': Decimal('0')},
])
services.activate_bom(bom)
wh = Warehouse.objects.filter(is_active=True).order_by('-is_default', 'id').first()
record_movement(sku=raw, warehouse=wh, biz_type='opening', quantity=100,
                unit_cost=Decimal('5'), remark='M4E2E 原料备料')
record_movement(sku=buy, warehouse=wh, biz_type='opening', quantity=3,
                unit_cost=Decimal('8'), remark='M4E2E 外购备货')
ensure_year_periods(timezone.localdate().year)
try:
    schema = default_schema()
    keys = set(SchemaDefaultAccount.objects.filter(schema=schema).values_list('key', flat=True))
    ready = {'production_wip', 'inventory', 'labor_cost'} <= keys
except Exception:
    ready = False
print('FIXTURE FG=%d RAW=%d BUY=%d BOM=%d W=%d POSTING=%s' % (
    fg.id, raw.id, buy.id, bom.id, wh.id, 'ready' if ready else 'missing'))
" 2>&1 | grep FIXTURE | tail -1)
echo "  $FIX"
SKU_F=$(echo "$FIX" | sed -n 's/.*FIXTURE FG=\([0-9]*\).*/\1/p')
SKU_R=$(echo "$FIX" | sed -n 's/.*RAW=\([0-9]*\).*/\1/p')
SKU_B=$(echo "$FIX" | sed -n 's/.*BUY=\([0-9]*\).*/\1/p')
BOM_ID=$(echo "$FIX" | sed -n 's/.*BOM=\([0-9]*\).*/\1/p')
WID=$(echo "$FIX" | sed -n 's/.*W=\([0-9]*\).*/\1/p')
POSTING=$(echo "$FIX" | sed -n 's/.*POSTING=\([a-z]*\).*/\1/p')
if [ -n "$SKU_F" ] && [ -n "$SKU_R" ] && [ -n "$SKU_B" ] && [ -n "$WID" ]; then
  ok "夹具就绪" "FG=$SKU_F RAW=$SKU_R BUY=$SKU_B BOM=$BOM_ID W=$WID POSTING=$POSTING"
else
  bad "夹具" "fg/raw/buy/warehouse" "$FIX"
fi

TODAY=$(date +%Y-%m-%d)
D1=$(date -v+3d +%Y-%m-%d 2>/dev/null || date -d '+3 day' +%Y-%m-%d)
D2=$(date -v+5d +%Y-%m-%d 2>/dev/null || date -d '+5 day' +%Y-%m-%d)
MONTH_START=$(date +%Y-%m-01)
MONTH_END=$(date -v+1m -v-1d +%Y-%m-%d 2>/dev/null || date -d "$(date +%Y-%m-01) +1 month -1 day" +%Y-%m-%d)

echo "== 4. 独立需求（DM） =="
BODY=$(printf '{"demand_date":"%s","warehouse_id":%s,"note":"M4E2E-需求","lines":[{"sku_id":%s,"quantity":5,"required_date":"%s"},{"sku_id":%s,"quantity":3}]}' "$TODAY" "$WID" "$SKU_F" "$D1" "$SKU_B")
req "创建独立需求" 201 "$OUT/demand.json" -X POST "$BASE/api/production/demands/create/" "${C[@]}" -d "$BODY"
DEMAND=$(jget "$OUT/demand.json" "['id']")
ast_eq "DM 单号前缀" "DM" "$(jget "$OUT/demand.json" "['code'][:2]")"
ast_eq "需求状态草稿" "draft" "$(jget "$OUT/demand.json" "['status']")"
ast_eq "需求明细 2 行" 2 "$(jexp "$OUT/demand.json" "len(d['lines'])")"
ast_eq "缺省需求日期取单头" "$TODAY" "$(jexp "$OUT/demand.json" "[l['required_date'] for l in d['lines'] if l['sku']==$SKU_B][0]")"
req "重复 SKU 400" 400 "$OUT/demand_dup.json" -X POST "$BASE/api/production/demands/create/" "${C[@]}" -d "$(printf '{"note":"M4E2E-重复","lines":[{"sku_id":%s,"quantity":1},{"sku_id":%s,"quantity":2}]}' "$SKU_F" "$SKU_F")"
BODY=$(printf '{"note":"M4E2E-改","lines":[{"sku_id":%s,"quantity":8,"required_date":"%s"}]}' "$SKU_F" "$D1")
req "编辑草稿需求" 200 "$OUT/demand_upd.json" -X PUT "$BASE/api/production/demands/$DEMAND/update/" "${C[@]}" -d "$BODY"
ast_eq "编辑后明细 1 行 8" 8 "$(jexp "$OUT/demand_upd.json" "d['lines'][0]['quantity']")"
req "需求生效" 200 "$OUT/demand_act.json" -X POST "$BASE/api/production/demands/$DEMAND/activate/" "${C[@]}"
ast_eq "需求已生效" "active" "$(jget "$OUT/demand_act.json" "['status']")"
req "生效后编辑 400" 400 "$OUT/demand_upd2.json" -X PUT "$BASE/api/production/demands/$DEMAND/update/" "${C[@]}" -d '{"note":"x"}'
req "生效后删除 400" 400 "$OUT/demand_del2.json" -X DELETE "$BASE/api/production/demands/$DEMAND/delete/" "${C[@]}"
req "需求列表 status=active" 200 "$OUT/demand_list.json" "${C[@]}" "$BASE/api/production/demands/?status=active&q=M4E2E"
ast_eq "列表含本单" "True" "$(jexp "$OUT/demand_list.json" "str($DEMAND) in [str(r['id']) for r in d['results']]")"

echo "== 5. 销售预测（FC） =="
BODY=$(printf '{"period_start":"%s","period_end":"%s","note":"M4E2E-预测","lines":[{"sku_id":%s,"quantity":7},{"sku_id":%s,"quantity":7}]}' "$MONTH_START" "$MONTH_END" "$SKU_F" "$SKU_B")
req "创建销售预测" 201 "$OUT/forecast.json" -X POST "$BASE/api/production/forecasts/create/" "${C[@]}" -d "$BODY"
FORECAST=$(jget "$OUT/forecast.json" "['id']")
ast_eq "FC 单号前缀" "FC" "$(jget "$OUT/forecast.json" "['code'][:2]")"
ast_eq "预测状态草稿" "draft" "$(jget "$OUT/forecast.json" "['status']")"
ast_eq "预测明细 2 行" 2 "$(jexp "$OUT/forecast.json" "len(d['lines'])")"
req "期间倒置 400" 400 "$OUT/forecast_bad.json" -X POST "$BASE/api/production/forecasts/create/" "${C[@]}" -d "$(printf '{"period_start":"%s","period_end":"%s","note":"M4E2E-倒置","lines":[{"sku_id":%s,"quantity":1}]}' "$MONTH_END" "$MONTH_START" "$SKU_F")"
req "预测生效" 200 "$OUT/forecast_act.json" -X POST "$BASE/api/production/forecasts/$FORECAST/activate/" "${C[@]}"
ast_eq "预测已生效" "active" "$(jget "$OUT/forecast_act.json" "['status']")"
req "预测关闭" 200 "$OUT/forecast_close.json" -X POST "$BASE/api/production/forecasts/$FORECAST/close/" "${C[@]}"
ast_eq "预测已关闭" "closed" "$(jget "$OUT/forecast_close.json" "['status']")"
req "关闭后删除 400" 400 "$OUT/forecast_del2.json" -X DELETE "$BASE/api/production/forecasts/$FORECAST/delete/" "${C[@]}"
# 重新建一份生效预测供 MRP 使用
BODY=$(printf '{"period_start":"%s","period_end":"%s","note":"M4E2E-预测","lines":[{"sku_id":%s,"quantity":7},{"sku_id":%s,"quantity":7}]}' "$MONTH_START" "$MONTH_END" "$SKU_F" "$SKU_B")
req "重建生效预测" 201 "$OUT/forecast2.json" -X POST "$BASE/api/production/forecasts/create/" "${C[@]}" -d "$BODY"
FORECAST2=$(jget "$OUT/forecast2.json" "['id']")
req "预测2 生效" 200 "$OUT/forecast2_act.json" -X POST "$BASE/api/production/forecasts/$FORECAST2/activate/" "${C[@]}"

echo "== 6. 生产单 + 资源排程 =="
BODY=$(printf '{"sku_id":%s,"quantity":2,"warehouse_id":%s}' "$SKU_F" "$WID")
req "创建生产单" 201 "$OUT/order.json" -X POST "$BASE/api/production/orders/create/" "${C[@]}" -d "$BODY"
ORDER=$(jget "$OUT/order.json" "['id']")
req "确认生产单" 200 "$OUT/order_conf.json" -X POST "$BASE/api/production/orders/$ORDER/confirm/" "${C[@]}"
ast_eq "已确认" "confirmed" "$(jget "$OUT/order_conf.json" "['status']")"
LINE=$(jexp "$OUT/order_conf.json" "d['lines'][0]['id']")
REQ_QTY=$(jexp "$OUT/order_conf.json" "d['lines'][0]['required_quantity']")
ast_eq "领料需求 4" 4 "$REQ_QTY"

BODY=$(printf '{"name":"M4E2E-产线","daily_capacity":"8","resource_type":"machine","warehouse_id":%s}' "$WID")
req "创建资源" 201 "$OUT/resource.json" -X POST "$BASE/api/production/resources/create/" "${C[@]}" -d "$BODY"
RES=$(jget "$OUT/resource.json" "['id']")
ast_eq "RS 编码前缀" "RS" "$(jget "$OUT/resource.json" "['code'][:2]")"
BODY=$(printf '{"order_id":%s,"start_date":"%s","end_date":"%s","hours_per_day":"6"}' "$ORDER" "$D1" "$D2")
req "排程 6h/日" 201 "$OUT/assign.json" -X POST "$BASE/api/production/resources/$RES/assign/" "${C[@]}" -d "$BODY"
ASSIGN=$(jget "$OUT/assign.json" "['id']")
BODY=$(printf '{"sku_id":%s,"quantity":1,"warehouse_id":%s}' "$SKU_F" "$WID")
req "创建冲突对照单" 201 "$OUT/order2.json" -X POST "$BASE/api/production/orders/create/" "${C[@]}" -d "$BODY"
ORDER2=$(jget "$OUT/order2.json" "['id']")
BODY=$(printf '{"order_id":%s,"start_date":"%s","end_date":"%s","hours_per_day":"3"}' "$ORDER2" "$D1" "$D2")
req "超产能冲突 400" 400 "$OUT/assign_bad.json" -X POST "$BASE/api/production/resources/$RES/assign/" "${C[@]}" -d "$BODY"
ast_has "冲突提示" "资源冲突" "$(jget "$OUT/assign_bad.json" "['error']")"
req "负荷视图" 200 "$OUT/schedule.json" "${C[@]}" "$BASE/api/production/resources/$RES/schedule/"
ast_eq "负荷 3 天" 3 "$(jexp "$OUT/schedule.json" "len(d['daily_loads'])")"
ast_eq "首日占用 6.00" "6.00" "$(jexp "$OUT/schedule.json" "d['daily_loads'][0]['used']")"
req "资源有待排程删除 400" 400 "$OUT/res_del2.json" -X DELETE "$BASE/api/production/resources/$RES/delete/" "${C[@]}"
req "取消排程" 200 "$OUT/unassign.json" -X DELETE "$BASE/api/production/assignments/$ASSIGN/delete/" "${C[@]}"
BODY=$(printf '{"order_id":%s,"start_date":"%s","end_date":"%s","hours_per_day":"3"}' "$ORDER2" "$D1" "$D2")
req "冲突解除后重排" 201 "$OUT/assign2.json" -X POST "$BASE/api/production/resources/$RES/assign/" "${C[@]}" -d "$BODY"
ASSIGN2=$(jget "$OUT/assign2.json" "['id']")
req "再次取消排程" 200 "$OUT/unassign2.json" -X DELETE "$BASE/api/production/assignments/$ASSIGN2/delete/" "${C[@]}"
req "无排程后删除资源" 200 "$OUT/res_del.json" -X DELETE "$BASE/api/production/resources/$RES/delete/" "${C[@]}"

echo "== 7. 领料/工费/完工/成本/过账 =="
BODY=$(printf '{"items":[{"line_id":%s,"quantity":%s}]}' "$LINE" "$REQ_QTY")
req "领料 4" 200 "$OUT/issue.json" -X POST "$BASE/api/production/orders/$ORDER/issue/" "${C[@]}" -d "$BODY"
req "录入工费 20" 201 "$OUT/cost.json" -X POST "$BASE/api/production/orders/$ORDER/costs/add/" "${C[@]}" -d '{"cost_type":"labor","amount":"20","remark":"M4E2E 工费"}'
req "产出 2（完工）" 200 "$OUT/produce.json" -X POST "$BASE/api/production/orders/$ORDER/produce/" "${C[@]}" -d '{"quantity":2}'
ast_eq "自动结单" "completed" "$(jget "$OUT/produce.json" "['status']")"
req "成本汇总" 200 "$OUT/costs.json" "${C[@]}" "$BASE/api/production/orders/$ORDER/costs/"
ast_eq "材料成本 20" "20.00" "$(jget "$OUT/costs.json" "['material_cost']")"
ast_eq "工费 20" "20.00" "$(jget "$OUT/costs.json" "['labor_cost']")"
ast_eq "总成本 40" "40.00" "$(jget "$OUT/costs.json" "['total_cost']")"
ast_eq "单位成本 20" "20.00" "$(jget "$OUT/costs.json" "['unit_cost']")"
req "生产单详情" 200 "$OUT/order_detail.json" "${C[@]}" "$BASE/api/production/orders/$ORDER/"
POSTED=$(jget "$OUT/order_detail.json" "['posted']")
if [ "$POSTING" = "ready" ]; then
  ast_eq "完工自动过账" "Y" "$POSTED"
else
  ast_eq "会计未就绪留痕" "E" "$POSTED"
fi
if [ "$POSTING" = "ready" ]; then
  req "手动过账（幂等）" 200 "$OUT/post.json" -X POST "$BASE/api/production/orders/$ORDER/post/" "${C[@]}"
  ast_eq "手动过账后已过账" "Y" "$(jget "$OUT/post.json" "['posted']")"
else
  req "会计未就绪手动过账 400" 400 "$OUT/post.json" -X POST "$BASE/api/production/orders/$ORDER/post/" "${C[@]}"
fi
req "完工后加费用 400" 400 "$OUT/cost_bad.json" -X POST "$BASE/api/production/orders/$ORDER/costs/add/" "${C[@]}" -d '{"cost_type":"labor","amount":"1"}'

echo "== 8. MRP 净需求 =="
req "MRP 只读" 200 "$OUT/mrp.json" "${C[@]}" "$BASE/api/production/mrp/?warehouse_id=$WID&horizon_days=30"
ast_eq "成品净需求 6（需求 8 消化预测 7，在库 2）" 6 "$(jexp "$OUT/mrp.json" "[r['net_qty'] for r in d['rows'] if r['sku_id']==$SKU_F][0]")"
ast_eq "成品建议生产" "produce" "$(jexp "$OUT/mrp.json" "[r['action'] for r in d['rows'] if r['sku_id']==$SKU_F][0]")"
ast_eq "成品毛需求 8（预测被需求消化）" 8 "$(jexp "$OUT/mrp.json" "[r['gross_qty'] for r in d['rows'] if r['sku_id']==$SKU_F][0]")"
ast_eq "外购件净需求 4（7 毛−3 在库）" 4 "$(jexp "$OUT/mrp.json" "[r['net_qty'] for r in d['rows'] if r['sku_id']==$SKU_B][0]")"
ast_eq "外购件建议采购" "purchase" "$(jexp "$OUT/mrp.json" "[r['action'] for r in d['rows'] if r['sku_id']==$SKU_B][0]")"
req "MRP 运行 POST" 200 "$OUT/mrp_run.json" -X POST "$BASE/api/production/mrp/run/" "${C[@]}" -d "$(printf '{"warehouse_id":%s,"horizon_days":30}' "$WID")"
ast_eq "POST 与 GET 行数一致" "$(jexp "$OUT/mrp.json" "len(d['rows'])")" "$(jexp "$OUT/mrp_run.json" "len(d['rows'])")"
req "展望天数非法 400" 400 "$OUT/mrp_bad.json" "${C[@]}" "$BASE/api/production/mrp/?warehouse_id=$WID&horizon_days=0"

echo "== 9. 终清理与取号还原 =="
req "清理前取消对照单" 200 "$OUT/order2_cancel.json" -X POST "$BASE/api/production/orders/$ORDER2/cancel/" "${C[@]}"
CLEANOUT=$(cleanup_prefix); echo "  $CLEANOUT"
ast_eq "残留产品 0" 0 "$("$PY" "$BACK_DIR/manage.py" shell -c "from products.models import Product;print(Product.objects.filter(title__startswith='M4E2E-').count())" 2>/dev/null | tail -1)"
ast_eq "残留生产单 0" 0 "$("$PY" "$BACK_DIR/manage.py" shell -c "from production.models import ProductionOrder;print(ProductionOrder.objects.filter(sku__product__title__startswith='M4E2E-').count())" 2>/dev/null | tail -1)"
ast_eq "残留需求/预测/资源 0" "0 0 0" "$("$PY" "$BACK_DIR/manage.py" shell -c "from production.models import Demand, Forecast, Resource;print(Demand.objects.filter(note__startswith='M4E2E-').count(), Forecast.objects.filter(note__startswith='M4E2E-').count(), Resource.objects.filter(name__startswith='M4E2E-').count())" 2>/dev/null | tail -1)"
SEQR=$(seq_restore); echo "  $SEQR"

echo
echo "========== 结果：PASS=$PASS FAIL=$FAIL =========="
[ "$FAIL" -eq 0 ] || exit 1
