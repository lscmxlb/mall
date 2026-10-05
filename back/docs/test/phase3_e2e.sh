#!/bin/bash
# Phase 3 全链路回归 E2E（P3-1 BOM → P3-2 生产单 → P3-3 成本归集 → P3-4 审批接入 → P3-5 生产前端 API 与菜单种子）
#
# 覆盖 47 组场景（合并自 P3-1~P3-5 各阶段脚本，登录/CSRF 仅计一次，共 342 断言）：
#   0  预清理（P3E2E- 前缀，可重复执行）
#   1  登录租户 #1 与 CSRF
#   [P3-1 BOM 多层模型与展开] 2-14：夹具 → 建单版本自增/编号 → 筛选与详情（含损耗单耗）→ 编辑替换 →
#        未启用展开单叶子 → 启用与重复启用 400 → 子件 BOM 多层展开（S=20/R=11/R2=60）→ 新版本启用旧版归档 →
#        循环/数量 0/缺参/启用中删除 400 → 草稿建删与筛选 → 匿名 401
#   [P3-2 生产单核心] 15-25：夹具（期初库存）→ MO 取号/默认仓库/BOM 带出 → 创建校验 → 草稿编辑与筛选 →
#        确认（领料行 ceil 20/11 + 半成品自动子单）→ 子单闭环（领 R2×60 → 产出 S×20 自动结单）→
#        主单分批领料（非本单/空明细/超领 400）→ 分批产出（废品登记/超产 400/达标自动结单/结单守卫）→
#        日志与流水核验 → 取消连带子单与删除边界 → 全局筛选与匿名 401
#   [P3-3 成本归集] 26-31：夹具（成本价 0/0/2/3.33 + 期初）→ 初始成本 0 → 子单闭环 199.80+100.20=300（unit 15.00）→
#        主单闭环 322+178=500（unit 50.00、运行快照 125.00）→ 落库核验（流水回填 + sku.cost 卷积）→
#        边界与封账（完工/取消封账、跨单删除 404、类型与金额 400）→ 匿名 401
#   [P3-4 审批接入] 32-40：免审基线 → API 建流程/策略 → 命中 202 保持草稿待审批 → 通过回调落态 →
#        驳回重提复用 → quantity_gte 条件与非法条件 400 → 取消/删除终止审批 → 全自动节点直通 → 匿名 401
#   [P3-5 生产前端 API 与菜单种子] 41-45：菜单下发（目录/排序/16 权限键）→ 夹具 → BOM 页面 API →
#        生产单页面 API（建单/确认子单/子单闭环/主单闭环/成本闭环 322.00/封账）→ 筛选/日志/匿名 401
#  46  终清理（残留核验，全模型 0）
#
# 用法（密码只从环境变量读取，不写入仓库）：
#   export T1_PWD=...   # 租户 #1 管理员 admin
#   bash back/docs/test/phase3_e2e.sh
#
# 前置：后端运行于 127.0.0.1:8020。
# 说明：脚本对租户 #1（localhost）执行；开始与结尾清理 “P3E2E-” 前缀测试数据，
#       中途失败可重跑（重跑自动清掉上次残留）；连续两次运行结果一致（幂等）。
# 兼容：macOS 自带 bash 3.2——请求体先写入变量，命令替换内不嵌套转义引号。

set -u

BASE=${BASE:-http://127.0.0.1:8020}
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
BACK_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
PY="$BACK_DIR/.venv/bin/python"
OUT=${OUT:-/tmp/phase3_e2e_out}
rm -rf "$OUT" && mkdir -p "$OUT" "$OUT/p31" "$OUT/p32" "$OUT/p33" "$OUT/p34" "$OUT/p35"

: "${T1_PWD:?请先 export T1_PWD（租户 #1 admin 密码）}"
T1_USER=${T1_USER:-admin}

H='Host: localhost'
J='Content-Type: application/json'
PASS=0; FAIL=0
ok(){ PASS=$((PASS+1)); echo "  [PASS] $1 = $2"; }
bad(){ FAIL=$((FAIL+1)); echo "  [FAIL] $1: 期望 $2，实际 $3"; }
ast_eq(){ if [ "$2" = "$3" ]; then ok "$1" "$3"; else bad "$1" "$2" "$3"; fi; }
ast_ge(){ if [ "${3:-0}" -ge "$2" ] 2>/dev/null; then ok "$1" "$3"; else bad "$1" ">=$2" "${3:-空}"; fi; }
ast_has(){ case "$3" in *"$2"*) ok "$1" "$3";; *) bad "$1" "包含 $2" "$3";; esac; }
jget(){ "$PY" -c "import json;d=json.load(open('$1'));print(d$2)" 2>/dev/null || true; }
jexp(){ "$PY" -c "import json;d=json.load(open('$1'));print($2)" 2>/dev/null || true; }

req(){
  local name=$1 expected=$2 file=$3; shift 3
  local code
  code=$(curl -s -o "$file" -w '%{http_code}' "$@")
  ast_eq "$name" "$expected" "$code"
}

# 菜单树断言：mcheck route /path | dirchild 目录名 子路由... | sort 菜单名 | keys 权限键...
mcheck(){
  "$PY" - "$OUT/p35/menu.json" "$@" <<'PYEOF' 2>/dev/null || true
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
elif mode == 'dirchild':
    name, want = sys.argv[3], sys.argv[4:]
    found = [n for n in nodes if n['menu_name'] == name and not n['route_path']]
    child_routes = {c['route_path'] for n in found for c in (n.get('children') or [])}
    miss = [r for r in want if r not in child_routes]
    print('YES' if not miss else 'NO:missing=' + ','.join(miss))
elif mode == 'sort':
    found = [int(n['sort_order']) for n in nodes if n['menu_name'] == sys.argv[3]]
    print(found[0] if found else 'NONE')
elif mode == 'keys':
    miss = [k for k in sys.argv[3:] if k not in keys]
    print('YES' if not miss else 'NO:missing=' + ','.join(miss))
PYEOF
}

cleanup_prefix(){
  "$PY" "$BACK_DIR/manage.py" shell -c "
from production.models import ProductionOrder, Bom
from products.models import Product, Sku
from workflow.models import ApprovalFlow, ApprovalPolicy, ApprovalRecord
P = 'P3E2E-'
ProductionOrder.objects.filter(sku__product__title__startswith=P).delete()
ProductionOrder.objects.filter(parent_order__sku__product__title__startswith=P).delete()
Bom.objects.filter(sku__product__title__startswith=P).delete()
ApprovalRecord.objects.filter(flow__name__startswith=P).delete()
ApprovalPolicy.objects.filter(name__startswith=P).delete()
ApprovalFlow.objects.filter(name__startswith=P).delete()
Sku.objects.filter(product__title__startswith=P).delete()
Product.objects.filter(title__startswith=P).delete()
print('LEFTOVER=%d/%d/%d/%d/%d/%d/%d/%d' % (
    ProductionOrder.objects.filter(sku__product__title__startswith=P).count(),
    ProductionOrder.objects.filter(parent_order__sku__product__title__startswith=P).count(),
    Bom.objects.filter(sku__product__title__startswith=P).count(),
    ApprovalRecord.objects.filter(flow__name__startswith=P).count(),
    ApprovalPolicy.objects.filter(name__startswith=P).count(),
    ApprovalFlow.objects.filter(name__startswith=P).count(),
    Sku.objects.filter(product__title__startswith=P).count(),
    Product.objects.filter(title__startswith=P).count()))
" 2>&1 | grep LEFTOVER | tail -1
}

echo "== 0. 预清理 =="
CLEANOUT=$(cleanup_prefix); echo "  $CLEANOUT"

echo "== 1. 登录租户 #1 与 CSRF =="
BODY=$(printf '{"username":"%s","password":"%s"}' "$T1_USER" "$T1_PWD")
req "租户登录" 200 "$OUT/login.json" -X POST "$BASE/api/auth/login/" -H "$H" -H "$J" -c "$OUT/cookie.txt" -d "$BODY"
CSRF=$(awk '$6=="csrftoken"{print $7}' "$OUT/cookie.txt")
[ -n "$CSRF" ] && ok "CSRF token 提取" "ok" || bad "CSRF token 提取" "非空" "空"
C=( -H "$H" -b "$OUT/cookie.txt" -H "$J" -H "X-CSRFToken: $CSRF" )

# ============================================================
# [P3-1] BOM 多层模型与展开服务
# ============================================================
O1="$OUT/p31"
echo "== 2. [P3-1] 夹具（F/S/R/R2） =="
FIX=$("$PY" "$BACK_DIR/manage.py" shell -c "
from decimal import Decimal
from products.models import Product, Sku
ids = {}
for tag, mtype in (('F', 'finished'), ('S', 'semi'), ('R', 'raw'), ('R2', 'raw')):
    p = Product.objects.create(title='P3E2E-BOM-' + tag, material_type=mtype)
    s = Sku.objects.create(product=p, price=Decimal('10'))
    ids[tag] = s.id
print('A_FIXTURE F=%d S=%d R=%d R2=%d' % (ids['F'], ids['S'], ids['R'], ids['R2']))
" 2>&1 | grep FIXTURE | tail -1)
echo "  $FIX"
SKU_F=$(echo "$FIX" | sed -n 's/.*FIXTURE F=\([0-9]*\).*/\1/p')
SKU_S=$(echo "$FIX" | sed -n 's/.* S=\([0-9]*\) R=.*/\1/p')
SKU_R=$(echo "$FIX" | sed -n 's/.* R=\([0-9]*\) R2=.*/\1/p')
SKU_R2=$(echo "$FIX" | sed -n 's/.*R2=\([0-9]*\).*/\1/p')
if [ -n "$SKU_F" ] && [ -n "$SKU_S" ] && [ -n "$SKU_R" ] && [ -n "$SKU_R2" ]; then
  ok "夹具就绪" "F=$SKU_F S=$SKU_S R=$SKU_R R2=$SKU_R2"
else
  bad "夹具" "四个 SKU id" "$FIX"
fi

echo "== 3. [P3-1] 创建 BOM v1（F: S x2 + R x1 损耗10%） =="
BODY=$(printf '{"sku_id":%s,"remark":"P3E2E-v1","items":[{"sku_id":%s,"quantity":"2","loss_rate":"0"},{"sku_id":%s,"quantity":"1","loss_rate":"10"}]}' "$SKU_F" "$SKU_S" "$SKU_R")
req "创建 F BOM v1" 201 "$O1/bom_f1.json" -X POST "$BASE/api/production/boms/create/" "${C[@]}" -d "$BODY"
BOM_F1=$(jget "$O1/bom_f1.json" "['id']")
CODE_F1=$(jget "$O1/bom_f1.json" "['code']")
echo "$CODE_F1" | grep -Eq '^BOM[0-9]{4}$' && ok "BOM 编号格式" "$CODE_F1" || bad "BOM 编号格式" "BOM####" "$CODE_F1"
ast_eq "F v1 版本号" 1 "$(jget "$O1/bom_f1.json" "['version']")"
ast_eq "F v1 状态" draft "$(jget "$O1/bom_f1.json" "['status']")"
ast_eq "F v1 子件数" 2 "$(jexp "$O1/bom_f1.json" "len(d['items'])")"

echo "== 4. [P3-1] 同 SKU 再建（版本自增 2） =="
BODY=$(printf '{"sku_id":%s,"items":[{"sku_id":%s,"quantity":"1","loss_rate":"0"}]}' "$SKU_F" "$SKU_S")
req "创建 F BOM v2" 201 "$O1/bom_f2.json" -X POST "$BASE/api/production/boms/create/" "${C[@]}" -d "$BODY"
BOM_F2=$(jget "$O1/bom_f2.json" "['id']")
ast_eq "F v2 版本号" 2 "$(jget "$O1/bom_f2.json" "['version']")"

echo "== 5. [P3-1] 列表筛选与详情 =="
req "列表按 sku_id" 200 "$O1/list_sku.json" "$BASE/api/production/boms/?sku_id=$SKU_F" "${C[@]}"
ast_eq "F 列表 count" 2 "$(jget "$O1/list_sku.json" "['count']")"
req "列表按 status=draft" 200 "$O1/list_draft.json" "$BASE/api/production/boms/?sku_id=$SKU_F&status=draft" "${C[@]}"
ast_eq "草稿 count" 2 "$(jget "$O1/list_draft.json" "['count']")"
req "详情 v1" 200 "$O1/detail_f1.json" "$BASE/api/production/boms/$BOM_F1/" "${C[@]}"
ast_eq "详情子件含损耗单耗" "1.1000" "$(jexp "$O1/detail_f1.json" "[i for i in d['items'] if i['sku']==$SKU_R][0]['effective_quantity']")"

echo "== 6. [P3-1] 编辑 v2（整体替换 + 备注） =="
BODY=$(printf '{"remark":"P3E2E-updated","items":[{"sku_id":%s,"quantity":"1","loss_rate":"0"}]}' "$SKU_S")
req "编辑 v2" 200 "$O1/upd_f2.json" -X PUT "$BASE/api/production/boms/$BOM_F2/update/" "${C[@]}" -d "$BODY"
ast_eq "编辑后备注" "P3E2E-updated" "$(jget "$O1/upd_f2.json" "['remark']")"
ast_eq "编辑后子件数" 1 "$(jexp "$O1/upd_f2.json" "len(d['items'])")"

echo "== 7. [P3-1] 展开预览（未启用 = 单叶子） =="
req "未启用展开" 200 "$O1/req_before.json" "$BASE/api/production/boms/requirements/?sku_id=$SKU_F&quantity=10" "${C[@]}"
ast_eq "未启用根节点叶子" False "$(jget "$O1/req_before.json" "['tree']['has_bom']")"
ast_eq "未启用外购汇总=自身" "$SKU_F" "$(jget "$O1/req_before.json" "['leaves'][0]['sku_id']")"

echo "== 8. [P3-1] 启用 v1 / 重复启用拒绝 =="
req "启用 v1" 200 "$O1/act_f1.json" -X POST "$BASE/api/production/boms/$BOM_F1/activate/" "${C[@]}"
ast_eq "v1 状态" active "$(jget "$O1/act_f1.json" "['status']")"
req "重复启用 400" 400 "$O1/act_f1_again.json" -X POST "$BASE/api/production/boms/$BOM_F1/activate/" "${C[@]}"

echo "== 9. [P3-1] 子件 BOM（S: R2 x3）启用 =="
BODY=$(printf '{"sku_id":%s,"items":[{"sku_id":%s,"quantity":"3","loss_rate":"0"}]}' "$SKU_S" "$SKU_R2")
req "创建 S BOM" 201 "$O1/bom_s.json" -X POST "$BASE/api/production/boms/create/" "${C[@]}" -d "$BODY"
BOM_S=$(jget "$O1/bom_s.json" "['id']")
req "启用 S BOM" 200 "$O1/act_s.json" -X POST "$BASE/api/production/boms/$BOM_S/activate/" "${C[@]}"

echo "== 10. [P3-1] 多层展开（F×10 → S=20, R=11(含损耗), R2=60） =="
req "需求展开" 200 "$O1/req.json" "$BASE/api/production/boms/requirements/?sku_id=$SKU_F&quantity=10" "${C[@]}"
ast_eq "根数量" "10.0000" "$(jget "$O1/req.json" "['tree']['quantity']")"
ast_eq "S 需求" "20.0000" "$(jexp "$O1/req.json" "[c for c in d['tree']['children'] if c['sku_id']==$SKU_S][0]['quantity']")"
ast_eq "R 需求(含10%损耗)" "11.0000" "$(jexp "$O1/req.json" "[c for c in d['tree']['children'] if c['sku_id']==$SKU_R][0]['quantity']")"
ast_eq "R2 需求" "60.0000" "$(jexp "$O1/req.json" "[c for c in d['tree']['children'] if c['sku_id']==$SKU_S][0]['children'][0]['quantity']")"
ast_eq "外购件汇总条数" 2 "$(jexp "$O1/req.json" "len(d['leaves'])")"
ast_eq "外购件 R2 合计" "60.0000" "$(jexp "$O1/req.json" "[e for e in d['leaves'] if e['sku_id']==$SKU_R2][0]['quantity']")"

echo "== 11. [P3-1] 新版本启用 → 旧版本归档 =="
req "启用 v2" 200 "$O1/act_f2.json" -X POST "$BASE/api/production/boms/$BOM_F2/activate/" "${C[@]}"
req "v1 详情" 200 "$O1/detail_f1b.json" "$BASE/api/production/boms/$BOM_F1/" "${C[@]}"
ast_eq "v1 已归档" archived "$(jget "$O1/detail_f1b.json" "['status']")"
req "归档版再启用 400" 400 "$O1/act_f1b.json" -X POST "$BASE/api/production/boms/$BOM_F1/activate/" "${C[@]}"
req "展开按 v2（S=10）" 200 "$O1/req_v2.json" "$BASE/api/production/boms/requirements/?sku_id=$SKU_F&quantity=10" "${C[@]}"
ast_eq "S 需求=10" "10.0000" "$(jexp "$O1/req_v2.json" "[c for c in d['tree']['children'] if c['sku_id']==$SKU_S][0]['quantity']")"

echo "== 12. [P3-1] 循环与边界 =="
BODY=$(printf '{"sku_id":%s,"items":[{"sku_id":%s,"quantity":"1","loss_rate":"0"}]}' "$SKU_R2" "$SKU_S")
req "循环引用 400" 400 "$O1/cycle.json" -X POST "$BASE/api/production/boms/create/" "${C[@]}" -d "$BODY"
"$PY" -c "import json;print(json.load(open('$O1/cycle.json'))['error'])" | grep -q 循环 && ok "循环提示语" "含「循环」" || bad "循环提示语" "含「循环」" "$(cat "$O1/cycle.json")"
req "数量 0 展开 400" 400 "$O1/req_zero.json" "$BASE/api/production/boms/requirements/?sku_id=$SKU_F&quantity=0" "${C[@]}"
req "缺参 400" 400 "$O1/req_miss.json" "$BASE/api/production/boms/requirements/" "${C[@]}"
req "启用中删除 400" 400 "$O1/del_active.json" -X POST "$BASE/api/production/boms/$BOM_F2/delete/" "${C[@]}"

echo "== 13. [P3-1] 草稿删除与筛选 =="
BODY=$(printf '{"sku_id":%s,"items":[{"sku_id":%s,"quantity":"1","loss_rate":"0"}]}' "$SKU_F" "$SKU_R")
req "创建 v3 草稿" 201 "$O1/bom_f3.json" -X POST "$BASE/api/production/boms/create/" "${C[@]}" -d "$BODY"
BOM_F3=$(jget "$O1/bom_f3.json" "['id']")
req "删除 v3" 200 "$O1/del_f3.json" -X POST "$BASE/api/production/boms/$BOM_F3/delete/" "${C[@]}"
req "v3 详情 404" 404 "$O1/detail_f3.json" "$BASE/api/production/boms/$BOM_F3/" "${C[@]}"
req "q 搜索 BOM" 200 "$O1/list_q.json" "$BASE/api/production/boms/?q=$CODE_F1" "${C[@]}"
ast_eq "q 命中 1" 1 "$(jget "$O1/list_q.json" "['count']")"
req "status=active" 200 "$O1/list_active.json" "$BASE/api/production/boms/?status=active" "${C[@]}"
ast_ge "启用期数>=2" 2 "$(jget "$O1/list_active.json" "['count']")"

echo "== 14. [P3-1] 匿名 401 =="
req "匿名列表 401" 401 "$O1/anon.json" "$BASE/api/production/boms/" -H "$H"
req "匿名展开 401" 401 "$O1/anon2.json" "$BASE/api/production/boms/requirements/?sku_id=$SKU_F&quantity=1" -H "$H"

# ============================================================
# [P3-2] 生产单核心（状态机/分批/子单）
# ============================================================
O2="$OUT/p32"
echo "== 15. [P3-2] 夹具（含期初库存） =="
FIX=$("$PY" "$BACK_DIR/manage.py" shell -c "
from decimal import Decimal
from products.models import Product, Sku
from production import services
from warehouse.models import Warehouse
from warehouse.services import record_movement
skus = {}
for tag, mtype in (('F', 'finished'), ('S', 'semi'), ('R', 'raw'), ('R2', 'raw')):
    p = Product.objects.create(title='P3E2E-MO-' + tag, material_type=mtype)
    skus[tag] = Sku.objects.create(product=p, price=Decimal('10'))
bom_f = services.create_bom(sku=skus['F'], items=[
    {'sku': skus['S'], 'quantity': Decimal('2'), 'loss_rate': Decimal('0')},
    {'sku': skus['R'], 'quantity': Decimal('1'), 'loss_rate': Decimal('10')},
])
bom_s = services.create_bom(sku=skus['S'], items=[
    {'sku': skus['R2'], 'quantity': Decimal('3'), 'loss_rate': Decimal('0')},
])
services.activate_bom(bom_f)
services.activate_bom(bom_s)
wh = Warehouse.objects.filter(is_active=True).order_by('-is_default', 'id').first()
record_movement(sku=skus['R'], warehouse=wh, biz_type='opening', quantity=1000)
record_movement(sku=skus['R2'], warehouse=wh, biz_type='opening', quantity=1000)
print('B_FIXTURE F=%d S=%d R=%d R2=%d W=%d' % (skus['F'].id, skus['S'].id, skus['R'].id, skus['R2'].id, wh.id))
" 2>&1 | grep FIXTURE | tail -1)
echo "  $FIX"
SKU_F=$(echo "$FIX" | sed -n 's/.*FIXTURE F=\([0-9]*\).*/\1/p')
SKU_S=$(echo "$FIX" | sed -n 's/.* S=\([0-9]*\) R=.*/\1/p')
SKU_R=$(echo "$FIX" | sed -n 's/.* R=\([0-9]*\) R2=.*/\1/p')
SKU_R2=$(echo "$FIX" | sed -n 's/.*R2=\([0-9]*\).*/\1/p')
WID=$(echo "$FIX" | sed -n 's/.*W=\([0-9]*\).*/\1/p')
if [ -n "$SKU_F" ] && [ -n "$SKU_S" ] && [ -n "$SKU_R" ] && [ -n "$SKU_R2" ]; then
  ok "夹具就绪" "F=$SKU_F S=$SKU_S R=$SKU_R R2=$SKU_R2 W=$WID"
else
  bad "夹具" "四个 SKU id" "$FIX"
fi

echo "== 16. [P3-2] 创建生产单（F x10，默认取启用 BOM） =="
BODY=$(printf '{"sku_id":%s,"quantity":10,"note":"P3E2E"}' "$SKU_F")
req "创建主单" 201 "$O2/mo1.json" -X POST "$BASE/api/production/orders/create/" "${C[@]}" -d "$BODY"
MO1=$(jget "$O2/mo1.json" "['id']")
CODE1=$(jget "$O2/mo1.json" "['code']")
echo "$CODE1" | grep -Eq '^MO[0-9]{12}$' && ok "生产单号格式" "$CODE1" || bad "生产单号格式" "MO+12位" "$CODE1"
ast_eq "主单状态 draft" draft "$(jget "$O2/mo1.json" "['status']")"
ast_eq "主单数量" 10 "$(jget "$O2/mo1.json" "['quantity']")"
ast_eq "默认仓库" "$WID" "$(jget "$O2/mo1.json" "['warehouse']")"
ast_eq "BOM 自动带出" "$(jget "$O2/mo1.json" "['bom_code']" | grep -c .)" 1

echo "== 17. [P3-2] 创建校验（缺参/无 BOM/数量 0） =="
req "缺 quantity 400" 400 "$O2/mo_bad1.json" -X POST "$BASE/api/production/orders/create/" "${C[@]}" -d "$(printf '{"sku_id":%s}' "$SKU_F")"
req "数量 0 400" 400 "$O2/mo_bad2.json" -X POST "$BASE/api/production/orders/create/" "${C[@]}" -d "$(printf '{"sku_id":%s,"quantity":0}' "$SKU_F")"
req "R2 无 BOM 400" 400 "$O2/mo_bad3.json" -X POST "$BASE/api/production/orders/create/" "${C[@]}" -d "$(printf '{"sku_id":%s,"quantity":1}' "$SKU_R2")"
"$PY" -c "import json;print(json.load(open('$O2/mo_bad3.json'))['error'])" | grep -q 没有启用版本 && ok "无 BOM 提示语" "含「没有启用版本」" || bad "无 BOM 提示语" "含「没有启用版本」" "$(cat "$O2/mo_bad3.json")"

echo "== 18. [P3-2] 草稿编辑与列表筛选 =="
req "编辑数量=20" 200 "$O2/mo1_upd.json" -X PUT "$BASE/api/production/orders/$MO1/update/" "${C[@]}" -d '{"quantity":20}'
ast_eq "编辑后数量" 20 "$(jget "$O2/mo1_upd.json" "['quantity']")"
req "改回 10" 200 "$O2/mo1_upd2.json" -X PUT "$BASE/api/production/orders/$MO1/update/" "${C[@]}" -d '{"quantity":10}'
req "按 sku_id 列表" 200 "$O2/list_sku.json" "$BASE/api/production/orders/?sku_id=$SKU_F" "${C[@]}"
ast_eq "列表 count" 1 "$(jget "$O2/list_sku.json" "['count']")"
ast_eq "列表含 line_count" 0 "$(jget "$O2/list_sku.json" "['results'][0]['line_count']")"
req "按 status=draft" 200 "$O2/list_draft.json" "$BASE/api/production/orders/?status=draft&sku_id=$SKU_F" "${C[@]}"
ast_eq "草稿 count" 1 "$(jget "$O2/list_draft.json" "['count']")"

echo "== 19. [P3-2] 确认（领料行 + 半成品子单） =="
req "确认主单" 200 "$O2/confirm.json" -X POST "$BASE/api/production/orders/$MO1/confirm/" "${C[@]}"
ast_eq "确认后状态" confirmed "$(jget "$O2/confirm.json" "['status']")"
ast_eq "领料行数" 2 "$(jexp "$O2/confirm.json" "len(d['lines'])")"
ast_eq "S 应领=20" 20 "$(jexp "$O2/confirm.json" "[l for l in d['lines'] if l['sku']==$SKU_S][0]['required_quantity']")"
ast_eq "R 应领=11（含损耗向上取整）" 11 "$(jexp "$O2/confirm.json" "[l for l in d['lines'] if l['sku']==$SKU_R][0]['required_quantity']")"
ast_eq "子单数" 1 "$(jexp "$O2/confirm.json" "len(d['sub_orders'])")"
SUB1=$(jexp "$O2/confirm.json" "d['sub_orders'][0]['id']")
ast_eq "子单状态 draft" draft "$(jexp "$O2/confirm.json" "d['sub_orders'][0]['status']")"
ast_eq "子单数量=20" 20 "$(jexp "$O2/confirm.json" "d['sub_orders'][0]['quantity']")"
req "重复确认 400" 400 "$O2/confirm2.json" -X POST "$BASE/api/production/orders/$MO1/confirm/" "${C[@]}"
req "确认后编辑 400" 400 "$O2/upd_confirmed.json" -X PUT "$BASE/api/production/orders/$MO1/update/" "${C[@]}" -d '{"quantity":5}'
req "子单详情" 200 "$O2/sub1.json" "$BASE/api/production/orders/$SUB1/" "${C[@]}"
ast_eq "子单父单号" "$CODE1" "$(jget "$O2/sub1.json" "['parent_order_code']")"

echo "== 20. [P3-2] 子单闭环（确认→领 R2→产出 S） =="
req "确认子单" 200 "$O2/sub1_conf.json" -X POST "$BASE/api/production/orders/$SUB1/confirm/" "${C[@]}"
SUB_LINE=$(jexp "$O2/sub1_conf.json" "d['lines'][0]['id']")
ast_eq "子单领料行 R2 x60" 60 "$(jexp "$O2/sub1_conf.json" "d['lines'][0]['required_quantity']")"
BODY=$(printf '{"items":[{"line_id":%s,"quantity":60}]}' "$SUB_LINE")
req "子单领料 60" 200 "$O2/sub1_issue.json" -X POST "$BASE/api/production/orders/$SUB1/issue/" "${C[@]}" -d "$BODY"
ast_eq "子单领料后状态" in_progress "$(jget "$O2/sub1_issue.json" "['status']")"
req "子单产出 20" 200 "$O2/sub1_prod.json" -X POST "$BASE/api/production/orders/$SUB1/produce/" "${C[@]}" -d '{"quantity":20}'
ast_eq "子单自动结单" completed "$(jget "$O2/sub1_prod.json" "['status']")"

echo "== 21. [P3-2] 主单分批领料 =="
LINE_S=$(jexp "$O2/confirm.json" "[l['id'] for l in d['lines'] if l['sku']==$SKU_S][0]")
LINE_R=$(jexp "$O2/confirm.json" "[l['id'] for l in d['lines'] if l['sku']==$SKU_R][0]")
req "非本单条目 400" 400 "$O2/issue_bad1.json" -X POST "$BASE/api/production/orders/$MO1/issue/" "${C[@]}" -d '{"items":[{"line_id":999999,"quantity":1}]}'
"$PY" -c "import json;print(json.load(open('$O2/issue_bad1.json'))['error'])" | grep -q 不属于本单 && ok "非本单条目提示语" "含「不属于本单」" || bad "非本单条目提示语" "含「不属于本单」" "$(cat "$O2/issue_bad1.json")"
req "空明细 400" 400 "$O2/issue_bad2.json" -X POST "$BASE/api/production/orders/$MO1/issue/" "${C[@]}" -d '{"items":[]}'
BODY=$(printf '{"items":[{"line_id":%s,"quantity":21}]}' "$LINE_S")
req "超领 21 400" 400 "$O2/issue_bad3.json" -X POST "$BASE/api/production/orders/$MO1/issue/" "${C[@]}" -d "$BODY"
BODY=$(printf '{"items":[{"line_id":%s,"quantity":10}]}' "$LINE_S")
req "领 S x10" 200 "$O2/issue1.json" -X POST "$BASE/api/production/orders/$MO1/issue/" "${C[@]}" -d "$BODY"
ast_eq "首次领料转 in_progress" in_progress "$(jget "$O2/issue1.json" "['status']")"
ast_eq "S 未领=10" 10 "$(jexp "$O2/issue1.json" "[l for l in d['lines'] if l['sku']==$SKU_S][0]['outstanding_quantity']")"
BODY=$(printf '{"items":[{"line_id":%s,"quantity":11}]}' "$LINE_S")
req "剩余超领 11 400" 400 "$O2/issue_bad4.json" -X POST "$BASE/api/production/orders/$MO1/issue/" "${C[@]}" -d "$BODY"
"$PY" -c "import json;print(json.load(open('$O2/issue_bad4.json'))['error'])" | grep -q 超出未领数 && ok "超领提示语" "含「超出未领数」" || bad "超领提示语" "含「超出未领数」" "$(cat "$O2/issue_bad4.json")"
BODY=$(printf '{"items":[{"line_id":%s,"quantity":10},{"line_id":%s,"quantity":11}]}' "$LINE_S" "$LINE_R")
req "领齐 S10+R11" 200 "$O2/issue2.json" -X POST "$BASE/api/production/orders/$MO1/issue/" "${C[@]}" -d "$BODY"
ast_eq "全部领齐未领=0" 0 "$(jexp "$O2/issue2.json" "sum(l['outstanding_quantity'] for l in d['lines'])")"

echo "== 22. [P3-2] 主单分批产出（含废品与自动结单） =="
req "产出 0/0 400" 400 "$O2/prod_bad1.json" -X POST "$BASE/api/production/orders/$MO1/produce/" "${C[@]}" -d '{}'
req "产出 4" 200 "$O2/prod1.json" -X POST "$BASE/api/production/orders/$MO1/produce/" "${C[@]}" -d '{"quantity":4}'
ast_eq "累计产出" 4 "$(jget "$O2/prod1.json" "['produced_quantity']")"
ast_eq "剩余计划" 6 "$(jget "$O2/prod1.json" "['remaining_quantity']")"
req "申报废品 2" 200 "$O2/prod2.json" -X POST "$BASE/api/production/orders/$MO1/produce/" "${C[@]}" -d '{"waste_quantity":2,"remark":"试产废品"}'
ast_eq "废品登记" 2 "$(jget "$O2/prod2.json" "['waste_quantity']")"
ast_eq "废品不占计划" 4 "$(jget "$O2/prod2.json" "['produced_quantity']")"
req "超产 7 400" 400 "$O2/prod_bad2.json" -X POST "$BASE/api/production/orders/$MO1/produce/" "${C[@]}" -d '{"quantity":7}'
"$PY" -c "import json;print(json.load(open('$O2/prod_bad2.json'))['error'])" | grep -q 超出剩余计划量 && ok "超产提示语" "含「超出剩余计划量」" || bad "超产提示语" "含「超出剩余计划量」" "$(cat "$O2/prod_bad2.json")"
req "产出 6 达标" 200 "$O2/prod3.json" -X POST "$BASE/api/production/orders/$MO1/produce/" "${C[@]}" -d '{"quantity":6}'
ast_eq "自动结单" completed "$(jget "$O2/prod3.json" "['status']")"
req "结单后领料 400" 400 "$O2/prod_bad3.json" -X POST "$BASE/api/production/orders/$MO1/issue/" "${C[@]}" -d "$(printf '{"items":[{"line_id":%s,"quantity":1}]}' "$LINE_R")"
req "结单后产出 400" 400 "$O2/prod_bad4.json" -X POST "$BASE/api/production/orders/$MO1/produce/" "${C[@]}" -d '{"quantity":1}'
req "结单后取消 400" 400 "$O2/prod_bad5.json" -X POST "$BASE/api/production/orders/$MO1/cancel/" "${C[@]}" -d '{}'

echo "== 23. [P3-2] 日志与流水 =="
req "日志列表" 200 "$O2/logs.json" "$BASE/api/production/orders/$MO1/logs/" "${C[@]}"
ast_ge "日志条数>=6" 6 "$(jexp "$O2/logs.json" "len(d['results'])")"
ACTIONS=$(jexp "$O2/logs.json" "'|'.join(sorted(set(r['action'] for r in d['results'])))")
echo "$ACTIONS" | grep -q completed && echo "$ACTIONS" | grep -q issued && ok "日志动作齐全" "$ACTIONS" || bad "日志动作齐全" "含 issued/completed" "$ACTIONS"
CODE_SUB1=$(jget "$O2/sub1_conf.json" "['code']")
MOV=$("$PY" "$BACK_DIR/manage.py" shell -c "
from warehouse.models import StockMovement
from production.models import ProductionOrder
o = ProductionOrder.objects.get(code='$CODE1')
s = ProductionOrder.objects.get(code='$CODE_SUB1')
print('MOV issue=%d in=%d sub_in=%d' % (
    StockMovement.objects.filter(biz_type='produce_issue', biz_ref=o.code).count(),
    StockMovement.objects.filter(biz_type='produce_in', biz_ref=o.code).count(),
    StockMovement.objects.filter(biz_type='produce_in', biz_ref=s.code).count()))" 2>&1 | grep -o 'MOV .*')
ast_eq "主单流水 issue=3 in=2 子单 in=1" "MOV issue=3 in=2 sub_in=1" "${MOV:-空}"

echo "== 24. [P3-2] 取消（草稿/确认单连带子单）与删除边界 =="
BODY=$(printf '{"sku_id":%s,"quantity":3}' "$SKU_F")
req "创建草稿单" 201 "$O2/mo2.json" -X POST "$BASE/api/production/orders/create/" "${C[@]}" -d "$BODY"
MO2=$(jget "$O2/mo2.json" "['id']")
req "草稿取消" 200 "$O2/mo2_cancel.json" -X POST "$BASE/api/production/orders/$MO2/cancel/" "${C[@]}" -d '{"reason":"E2E"}'
ast_eq "取消状态" cancelled "$(jget "$O2/mo2_cancel.json" "['status']")"
BODY=$(printf '{"sku_id":%s,"quantity":3}' "$SKU_F")
req "创建确认单" 201 "$O2/mo3.json" -X POST "$BASE/api/production/orders/create/" "${C[@]}" -d "$BODY"
MO3=$(jget "$O2/mo3.json" "['id']")
req "确认（带子单）" 200 "$O2/mo3_conf.json" -X POST "$BASE/api/production/orders/$MO3/confirm/" "${C[@]}"
SUB3=$(jexp "$O2/mo3_conf.json" "d['sub_orders'][0]['id']")
req "父单取消" 200 "$O2/mo3_cancel.json" -X POST "$BASE/api/production/orders/$MO3/cancel/" "${C[@]}" -d '{}'
ast_eq "父单已取消" cancelled "$(jget "$O2/mo3_cancel.json" "['status']")"
ast_eq "子单连带取消" cancelled "$(jexp "$O2/mo3_cancel.json" "d['sub_orders'][0]['status']")"
req "已取消子单确认 400" 400 "$O2/sub3_conf.json" -X POST "$BASE/api/production/orders/$SUB3/confirm/" "${C[@]}"
BODY=$(printf '{"sku_id":%s,"quantity":1}' "$SKU_F")
req "创建待删草稿" 201 "$O2/mo4.json" -X POST "$BASE/api/production/orders/create/" "${C[@]}" -d "$BODY"
MO4=$(jget "$O2/mo4.json" "['id']")
req "草稿删除" 200 "$O2/mo4_del.json" -X POST "$BASE/api/production/orders/$MO4/delete/" "${C[@]}"
req "已删单 404" 404 "$O2/mo4_get.json" "$BASE/api/production/orders/$MO4/" "${C[@]}"
req "非草稿删除 400" 400 "$O2/mo1_del.json" -X POST "$BASE/api/production/orders/$MO1/delete/" "${C[@]}"
req "不存在单 404" 404 "$O2/mo_missing.json" "$BASE/api/production/orders/999999/" "${C[@]}"

echo "== 25. [P3-2] 列表全局筛选与匿名 401 =="
req "q 搜索单号" 200 "$O2/list_q.json" "$BASE/api/production/orders/?q=$CODE1" "${C[@]}"
ast_eq "q 命中 1" 1 "$(jget "$O2/list_q.json" "['count']")"
req "parent_only=1" 200 "$O2/list_parent.json" "$BASE/api/production/orders/?parent_only=1" "${C[@]}"
ast_eq "parent_only 不含子单" 0 "$(jexp "$O2/list_parent.json" "len([r for r in d['results'] if r['parent_order'] is not None])")"
req "status=completed" 200 "$O2/list_done.json" "$BASE/api/production/orders/?status=completed" "${C[@]}"
ast_ge "完工单>=1" 1 "$(jget "$O2/list_done.json" "['count']")"
req "匿名列表 401" 401 "$O2/anon1.json" "$BASE/api/production/orders/" -H "$H"
req "匿名创建 401" 401 "$O2/anon2.json" -X POST "$BASE/api/production/orders/create/" -H "$H" -H "$J" -d "$(printf '{"sku_id":%s,"quantity":1}' "$SKU_F")"

# ============================================================
# [P3-3] 成本归集
# ============================================================
O3="$OUT/p33"
echo "== 26. [P3-3] 夹具（成本价 0/0/2/3.33 + 期初库存） =="
FIX=$("$PY" "$BACK_DIR/manage.py" shell -c "
from decimal import Decimal
from products.models import Product, Sku
from production import services
from warehouse.models import Warehouse
from warehouse.services import record_movement
costs = {'F': '0', 'S': '0', 'R': '2', 'R2': '3.33'}
mtypes = {'F': 'finished', 'S': 'semi', 'R': 'raw', 'R2': 'raw'}
skus = {}
for tag in ('F', 'S', 'R', 'R2'):
    p = Product.objects.create(title='P3E2E-COST-' + tag, material_type=mtypes[tag])
    skus[tag] = Sku.objects.create(product=p, price=Decimal('10'), cost=Decimal(costs[tag]))
bom_f = services.create_bom(sku=skus['F'], items=[
    {'sku': skus['S'], 'quantity': Decimal('2'), 'loss_rate': Decimal('0')},
    {'sku': skus['R'], 'quantity': Decimal('1'), 'loss_rate': Decimal('10')},
])
bom_s = services.create_bom(sku=skus['S'], items=[
    {'sku': skus['R2'], 'quantity': Decimal('3'), 'loss_rate': Decimal('0')},
])
services.activate_bom(bom_f)
services.activate_bom(bom_s)
wh = Warehouse.objects.filter(is_active=True).order_by('-is_default', 'id').first()
record_movement(sku=skus['R'], warehouse=wh, biz_type='opening', quantity=1000)
record_movement(sku=skus['R2'], warehouse=wh, biz_type='opening', quantity=1000)
record_movement(sku=skus['S'], warehouse=wh, biz_type='opening', quantity=100)
print('C_FIXTURE F=%d S=%d R=%d R2=%d' % (skus['F'].id, skus['S'].id, skus['R'].id, skus['R2'].id))
" 2>&1 | grep FIXTURE | tail -1)
echo "  $FIX"
SKU_F=$(echo "$FIX" | sed -n 's/.*FIXTURE F=\([0-9]*\).*/\1/p')
SKU_S=$(echo "$FIX" | sed -n 's/.* S=\([0-9]*\) R=.*/\1/p')
SKU_R=$(echo "$FIX" | sed -n 's/.* R=\([0-9]*\) R2=.*/\1/p')
SKU_R2=$(echo "$FIX" | sed -n 's/.*R2=\([0-9]*\).*/\1/p')
if [ -n "$SKU_F" ] && [ -n "$SKU_S" ] && [ -n "$SKU_R" ] && [ -n "$SKU_R2" ]; then
  ok "夹具就绪" "F=$SKU_F S=$SKU_S R=$SKU_R R2=$SKU_R2"
else
  bad "夹具" "四个 SKU id" "$FIX"
fi

echo "== 27. [P3-3] 主单创建与确认（F x10） =="
BODY=$(printf '{"sku_id":%s,"quantity":10}' "$SKU_F")
req "创建主单" 201 "$O3/mo1.json" -X POST "$BASE/api/production/orders/create/" "${C[@]}" -d "$BODY"
MO=$(jget "$O3/mo1.json" "['id']")
req "确认主单" 200 "$O3/mo1_conf.json" -X POST "$BASE/api/production/orders/$MO/confirm/" "${C[@]}"
SUB=$(jexp "$O3/mo1_conf.json" "d['sub_orders'][0]['id']")
req "主单初始成本为 0" 200 "$O3/cost0.json" "$BASE/api/production/orders/$MO/costs/" "${C[@]}"
ast_eq "初始总成本" "0.00" "$(jget "$O3/cost0.json" "['total_cost']")"
ast_eq "初始单位成本" None "$(jget "$O3/cost0.json" "['unit_cost']")"

echo "== 28. [P3-3] 子单成本闭环（领料 60 → 工费 → 产出 20 → 结算） =="
req "确认子单" 200 "$O3/sub_conf.json" -X POST "$BASE/api/production/orders/$SUB/confirm/" "${C[@]}"
SUB_LINE=$(jexp "$O3/sub_conf.json" "d['lines'][0]['id']")
BODY=$(printf '{"items":[{"line_id":%s,"quantity":60}]}' "$SUB_LINE")
req "子单领料 R2x60" 200 "$O3/sub_issue.json" -X POST "$BASE/api/production/orders/$SUB/issue/" "${C[@]}" -d "$BODY"
req "子单领料后成本" 200 "$O3/sub_cost1.json" "$BASE/api/production/orders/$SUB/costs/" "${C[@]}"
ast_eq "子单材料成本 60x3.33" "199.80" "$(jget "$O3/sub_cost1.json" "['material_cost']")"
ast_eq "材料明细 1 行" 1 "$(jexp "$O3/sub_cost1.json" "len(d['materials'])")"
req "录入工费 100.20" 201 "$O3/sub_cost_add.json" -X POST "$BASE/api/production/orders/$SUB/costs/add/" "${C[@]}" -d '{"cost_type":"labor","amount":"100.20","remark":"装配工"}'
ast_eq "工费行类型" "人工费用" "$(jget "$O3/sub_cost_add.json" "['cost_type_display']")"
ast_eq "工费行录入人" "admin" "$(jget "$O3/sub_cost_add.json" "['username']")"
req "子单产出 20" 200 "$O3/sub_prod.json" -X POST "$BASE/api/production/orders/$SUB/produce/" "${C[@]}" -d '{"quantity":20}'
ast_eq "子单完工" completed "$(jget "$O3/sub_prod.json" "['status']")"
req "子单成本汇总" 200 "$O3/sub_cost2.json" "$BASE/api/production/orders/$SUB/costs/" "${C[@]}"
ast_eq "子单总成本 300" "300.00" "$(jget "$O3/sub_cost2.json" "['total_cost']")"
ast_eq "子单单位成本 15.00" "15.00" "$(jget "$O3/sub_cost2.json" "['unit_cost']")"
ast_eq "子单尾差 0" "0.00" "$(jget "$O3/sub_cost2.json" "['rounding_diff']")"
ast_eq "子单费用行 1" 1 "$(jexp "$O3/sub_cost2.json" "len(d['cost_lines'])")"

echo "== 29. [P3-3] 主单成本闭环（领 S20+R11 → 工费 → 分批产出 → 结算） =="
PARENT_LINE_S=$(jexp "$O3/mo1_conf.json" "[l['id'] for l in d['lines'] if l['sku']==$SKU_S][0]")
PARENT_LINE_R=$(jexp "$O3/mo1_conf.json" "[l['id'] for l in d['lines'] if l['sku']==$SKU_R][0]")
BODY=$(printf '{"items":[{"line_id":%s,"quantity":20},{"line_id":%s,"quantity":11}]}' "$PARENT_LINE_S" "$PARENT_LINE_R")
req "主单领料 S20+R11" 200 "$O3/mo_issue.json" -X POST "$BASE/api/production/orders/$MO/issue/" "${C[@]}" -d "$BODY"
req "录入工费 178" 201 "$O3/mo_cost_add.json" -X POST "$BASE/api/production/orders/$MO/costs/add/" "${C[@]}" -d '{"cost_type":"labor","amount":"178"}'
req "主单产出 4" 200 "$O3/mo_prod1.json" -X POST "$BASE/api/production/orders/$MO/produce/" "${C[@]}" -d '{"quantity":4}'
req "中途成本（运行单价）" 200 "$O3/mo_cost_mid.json" "$BASE/api/production/orders/$MO/costs/" "${C[@]}"
ast_eq "中途总成本 500" "500.00" "$(jget "$O3/mo_cost_mid.json" "['total_cost']")"
ast_eq "中途单位成本 125.00" "125.00" "$(jget "$O3/mo_cost_mid.json" "['unit_cost']")"
req "主单产出 6 达标" 200 "$O3/mo_prod2.json" -X POST "$BASE/api/production/orders/$MO/produce/" "${C[@]}" -d '{"quantity":6}'
ast_eq "主单完工" completed "$(jget "$O3/mo_prod2.json" "['status']")"
req "主单成本汇总" 200 "$O3/mo_cost2.json" "$BASE/api/production/orders/$MO/costs/" "${C[@]}"
ast_eq "主单材料 322" "322.00" "$(jget "$O3/mo_cost2.json" "['material_cost']")"
ast_eq "主单工费 178" "178.00" "$(jget "$O3/mo_cost2.json" "['labor_cost']")"
ast_eq "主单总成本 500" "500.00" "$(jget "$O3/mo_cost2.json" "['total_cost']")"
ast_eq "主单单位成本 50.00" "50.00" "$(jget "$O3/mo_cost2.json" "['unit_cost']")"
ast_eq "主单尾差 0" "0.00" "$(jget "$O3/mo_cost2.json" "['rounding_diff']")"
ast_eq "主单材料明细 2 行" 2 "$(jexp "$O3/mo_cost2.json" "len(d['materials'])")"
ast_eq "S 材料金额 300" "300.00" "$(jexp "$O3/mo_cost2.json" "[r for r in d['materials'] if r['sku_id']==$SKU_S][0]['amount']")"
ast_eq "R 材料金额 22" "22.00" "$(jexp "$O3/mo_cost2.json" "[r for r in d['materials'] if r['sku_id']==$SKU_R][0]['amount']")"

echo "== 30. [P3-3] 落库核验（流水回填 + 卷积） =="
CODE_P=$(jget "$O3/mo1.json" "['code']")
CODE_S=$(jget "$O3/sub_conf.json" "['code']")
DBCHECK=$("$PY" "$BACK_DIR/manage.py" shell -c "
from warehouse.models import StockMovement
from products.models import Sku
from production.models import ProductionOrder
p = ProductionOrder.objects.get(code='$CODE_P')
s = ProductionOrder.objects.get(code='$CODE_S')
p_rows = '|'.join('%d:%s' % (m.quantity, m.unit_cost) for m in StockMovement.objects.filter(biz_type='produce_in', biz_ref=p.code).order_by('id'))
s_rows = '|'.join('%d:%s' % (m.quantity, m.unit_cost) for m in StockMovement.objects.filter(biz_type='produce_in', biz_ref=s.code).order_by('id'))
sku_s = Sku.objects.get(product__title='P3E2E-COST-S').cost
sku_f = Sku.objects.get(product__title='P3E2E-COST-F').cost
print('DBCHECK p=%s s=%s s_cost=%s f_cost=%s' % (p_rows, s_rows, sku_s, sku_f))" 2>&1 | grep -o 'DBCHECK .*')
ast_eq "流水回填与卷积" "DBCHECK p=4:50.00|6:50.00 s=20:15.00 s_cost=15.00 f_cost=50.00" "${DBCHECK:-空}"

echo "== 31. [P3-3] 边界与封账 + 匿名 401 =="
req "完工单录入费用 400" 400 "$O3/bad_add1.json" -X POST "$BASE/api/production/orders/$MO/costs/add/" "${C[@]}" -d '{"cost_type":"labor","amount":"1"}'
"$PY" -c "import json;print(json.load(open('$O3/bad_add1.json'))['error'])" | grep -q 封账 && ok "封账提示语" "含「封账」" || bad "封账提示语" "含「封账」" "$(cat "$O3/bad_add1.json")"
req "金额 0 400" 400 "$O3/bad_add2.json" -X POST "$BASE/api/production/orders/$MO/costs/add/" "${C[@]}" -d '{"cost_type":"labor","amount":"0"}'
req "费用类型非法 400" 400 "$O3/bad_add3.json" -X POST "$BASE/api/production/orders/$MO/costs/add/" "${C[@]}" -d '{"cost_type":"bogus","amount":"1"}'
BODY=$(printf '{"sku_id":%s,"quantity":1}' "$SKU_F")
req "创建草稿单" 201 "$O3/mo_draft.json" -X POST "$BASE/api/production/orders/create/" "${C[@]}" -d "$BODY"
DRAFT=$(jget "$O3/mo_draft.json" "['id']")
req "草稿单录入费用" 201 "$O3/draft_cost.json" -X POST "$BASE/api/production/orders/$DRAFT/costs/add/" "${C[@]}" -d '{"cost_type":"other","amount":"5","remark":"预录"}'
DRAFT_COST=$(jget "$O3/draft_cost.json" "['id']")
req "跨单删除 404" 404 "$O3/bad_del1.json" -X POST "$BASE/api/production/orders/$MO/costs/$DRAFT_COST/delete/" "${C[@]}"
req "草稿单删除费用行" 200 "$O3/draft_cost_del.json" -X POST "$BASE/api/production/orders/$DRAFT/costs/$DRAFT_COST/delete/" "${C[@]}"
req "重复删除 404" 404 "$O3/bad_del2.json" -X POST "$BASE/api/production/orders/$DRAFT/costs/$DRAFT_COST/delete/" "${C[@]}"
BODY=$(printf '{"sku_id":%s,"quantity":1}' "$SKU_F")
req "创建取消单" 201 "$O3/mo_x.json" -X POST "$BASE/api/production/orders/create/" "${C[@]}" -d "$BODY"
MOX=$(jget "$O3/mo_x.json" "['id']")
req "取消单" 200 "$O3/mo_x_cancel.json" -X POST "$BASE/api/production/orders/$MOX/cancel/" "${C[@]}" -d '{}'
req "已取消单录入费用 400" 400 "$O3/bad_add4.json" -X POST "$BASE/api/production/orders/$MOX/costs/add/" "${C[@]}" -d '{"cost_type":"labor","amount":"1"}'
req "不存在单成本 404" 404 "$O3/bad_cost404.json" "$BASE/api/production/orders/999999/costs/" "${C[@]}"
req "匿名成本汇总 401" 401 "$O3/anon1.json" "$BASE/api/production/orders/$MO/costs/" -H "$H"
req "匿名录入费用 401" 401 "$O3/anon2.json" -X POST "$BASE/api/production/orders/$MO/costs/add/" -H "$H" -H "$J" -d '{"cost_type":"labor","amount":"1"}'

# ============================================================
# [P3-4] 审批接入（D19 生产单）
# ============================================================
O4="$OUT/p34"
echo "== 32. [P3-4] 夹具与免审直通基线 =="
FIX=$("$PY" "$BACK_DIR/manage.py" shell -c "
from decimal import Decimal
from django.contrib.auth import get_user_model
from products.models import Product, Sku
from production import services
from warehouse.models import Warehouse
from warehouse.services import record_movement
p_f = Product.objects.create(title='P3E2E-APPR-F', material_type='finished')
sku_f = Sku.objects.create(product=p_f, price=Decimal('50'))
p_r = Product.objects.create(title='P3E2E-APPR-R', material_type='raw')
sku_r = Sku.objects.create(product=p_r, price=Decimal('10'))
bom = services.create_bom(sku=sku_f, items=[{'sku': sku_r, 'quantity': Decimal('2')}])
services.activate_bom(bom)
wh = Warehouse.objects.filter(is_active=True).order_by('-is_default', 'id').first()
record_movement(sku=sku_r, warehouse=wh, biz_type='opening', quantity=1000)
admin_id = get_user_model().objects.filter(is_superuser=True).first().pk
print('D_FIXTURE F=%d R=%d ADMIN=%d' % (sku_f.id, sku_r.id, admin_id))
" 2>&1 | grep FIXTURE | tail -1)
echo "  $FIX"
SKU_F=$(echo "$FIX" | sed -n 's/.*FIXTURE F=\([0-9]*\).*/\1/p')
SKU_R=$(echo "$FIX" | sed -n 's/.* R=\([0-9]*\) ADMIN=.*/\1/p')
ADMIN_ID=$(echo "$FIX" | sed -n 's/.*ADMIN=\([0-9]*\).*/\1/p')
if [ -n "$SKU_F" ] && [ -n "$SKU_R" ] && [ -n "$ADMIN_ID" ]; then
  ok "夹具就绪" "F=$SKU_F R=$SKU_R admin=$ADMIN_ID"
else
  bad "夹具" "F/R/admin id" "$FIX"
fi
BODY=$(printf '{"sku_id":%s,"quantity":10}' "$SKU_F")
req "创建基线单" 201 "$O4/mo0.json" -X POST "$BASE/api/production/orders/create/" "${C[@]}" -d "$BODY"
MO0=$(jget "$O4/mo0.json" "['id']")
req "无策略确认直通" 200 "$O4/mo0_conf.json" -X POST "$BASE/api/production/orders/$MO0/confirm/" "${C[@]}"
ast_eq "基线单落态 confirmed" confirmed "$(jget "$O4/mo0_conf.json" "['status']")"
ast_eq "基线单生成领料行" 1 "$(jexp "$O4/mo0_conf.json" "len(d['lines'])")"

echo "== 33. [P3-4] 建审批流与策略（API） =="
BODY=$(printf '{"name":"P3E2E-APPR-流程","nodes":[{"name":"主管审批","node_type":"user","user_id":%s}]}' "$ADMIN_ID")
req "创建审批流" 201 "$O4/flow.json" -X POST "$BASE/api/workflow/flows/create/" "${C[@]}" -d "$BODY"
FLOW=$(jget "$O4/flow.json" "['id']")
BODY=$(printf '{"name":"P3E2E-APPR-全部生产单","doc_type":"production_order","condition":null,"flow":%s,"priority":10}' "$FLOW")
req "创建审批策略" 201 "$O4/policy.json" -X POST "$BASE/api/workflow/approval-policies/create/" "${C[@]}" -d "$BODY"
POLICY=$(jget "$O4/policy.json" "['id']")
ast_eq "策略单据类型" "生产单" "$(jget "$O4/policy.json" "['doc_type_display']")"
req "策略列表筛选" 200 "$O4/policy_list.json" "$BASE/api/workflow/approval-policies/?doc_type=production_order" "${C[@]}"
ast_eq "策略列表含新策略" 1 "$(jexp "$O4/policy_list.json" "sum(1 for p in d['results'] if p['id']==$POLICY)")"

echo "== 34. [P3-4] 命中策略：确认 202 保持草稿待审批 =="
BODY=$(printf '{"sku_id":%s,"quantity":10}' "$SKU_F")
req "创建受审单" 201 "$O4/mo1.json" -X POST "$BASE/api/production/orders/create/" "${C[@]}" -d "$BODY"
MO1=$(jget "$O4/mo1.json" "['id']")
req "确认进入审批 202" 202 "$O4/mo1_conf.json" -X POST "$BASE/api/production/orders/$MO1/confirm/" "${C[@]}"
ast_eq "确认响应 approval_required" True "$(jget "$O4/mo1_conf.json" "['approval_required']")"
ast_eq "受审单保持草稿" draft "$(jexp "$O4/mo1_conf.json" "d['order']['status']")"
ast_eq "审批单类型" production_order "$(jexp "$O4/mo1_conf.json" "d['approval']['doc_type']")"
ast_eq "审批上下文数量" "10" "$(jexp "$O4/mo1_conf.json" "d['approval']['context']['quantity']")"
REC1=$(jexp "$O4/mo1_conf.json" "d['approval']['id']")
req "重复确认拒绝" 400 "$O4/mo1_conf2.json" -X POST "$BASE/api/production/orders/$MO1/confirm/" "${C[@]}"
ast_has "重复确认提示语" "待审批任务" "$(jget "$O4/mo1_conf2.json" "['error']")"
req "详情含待审批" 200 "$O4/mo1_detail.json" "$BASE/api/production/orders/$MO1/" "${C[@]}"
ast_eq "待审批状态 pending" pending "$(jexp "$O4/mo1_detail.json" "d['pending_approval']['status']")"
req "待审批中领料拒绝" 400 "$O4/mo1_issue.json" -X POST "$BASE/api/production/orders/$MO1/issue/" "${C[@]}" -d '{"items":[]}'
req "审批队列筛选" 200 "$O4/pending_list.json" "$BASE/api/workflow/approvals/?doc_type=production_order&status=pending" "${C[@]}"
ast_eq "队列含受审单" 1 "$(jexp "$O4/pending_list.json" "sum(1 for r in d['results'] if r['id']==$REC1)")"

echo "== 35. [P3-4] 审批通过 → 回调落态 =="
req "审批通过" 200 "$O4/rec1_ok.json" -X POST "$BASE/api/workflow/approvals/$REC1/approve/" "${C[@]}" -d '{"comment":"同意投产"}'
ast_eq "审批单终态" approved "$(jget "$O4/rec1_ok.json" "['status']")"
req "通过后详情" 200 "$O4/mo1_after.json" "$BASE/api/production/orders/$MO1/" "${C[@]}"
ast_eq "通过后落态 confirmed" confirmed "$(jexp "$O4/mo1_after.json" "d['status']")"
ast_eq "通过后生成领料行" 1 "$(jexp "$O4/mo1_after.json" "len(d['lines'])")"
ast_eq "应领数 20" 20 "$(jexp "$O4/mo1_after.json" "d['lines'][0]['required_quantity']")"
ast_eq "通过后无待审批" None "$(jexp "$O4/mo1_after.json" "d['pending_approval']")"
req "日志含审批留痕" 200 "$O4/mo1_logs.json" "$BASE/api/production/orders/$MO1/logs/" "${C[@]}"
ast_eq "日志含 approval_requested" 1 "$(jexp "$O4/mo1_logs.json" "sum(1 for l in d['results'] if l['action']=='approval_requested')")"

echo "== 36. [P3-4] 驳回与重新提交 =="
BODY=$(printf '{"sku_id":%s,"quantity":3}' "$SKU_F")
req "创建第二单" 201 "$O4/mo2.json" -X POST "$BASE/api/production/orders/create/" "${C[@]}" -d "$BODY"
MO2=$(jget "$O4/mo2.json" "['id']")
req "第二单确认 202" 202 "$O4/mo2_conf.json" -X POST "$BASE/api/production/orders/$MO2/confirm/" "${C[@]}"
REC2=$(jexp "$O4/mo2_conf.json" "d['approval']['id']")
req "审批驳回" 200 "$O4/rec2_rej.json" -X POST "$BASE/api/workflow/approvals/$REC2/reject/" "${C[@]}" -d '{"comment":"数量待议"}'
ast_eq "审批单驳回终态" rejected "$(jget "$O4/rec2_rej.json" "['status']")"
req "驳回后详情" 200 "$O4/mo2_detail.json" "$BASE/api/production/orders/$MO2/" "${C[@]}"
ast_eq "驳回保持草稿" draft "$(jexp "$O4/mo2_detail.json" "d['status']")"
ast_eq "驳回后无待审批" None "$(jexp "$O4/mo2_detail.json" "d['pending_approval']")"
req "驳回单重新提交 202" 202 "$O4/mo2_conf2.json" -X POST "$BASE/api/production/orders/$MO2/confirm/" "${C[@]}"
REC2B=$(jexp "$O4/mo2_conf2.json" "d['approval']['id']")
ast_eq "重提复用审批记录" "$REC2" "$REC2B"
req "重提再审批通过" 200 "$O4/rec2_ok.json" -X POST "$BASE/api/workflow/approvals/$REC2/approve/" "${C[@]}"
req "重提后落态" 200 "$O4/mo2_after.json" "$BASE/api/production/orders/$MO2/" "${C[@]}"
ast_eq "重提后 confirmed" confirmed "$(jexp "$O4/mo2_after.json" "d['status']")"

echo "== 37. [P3-4] 条件命中（quantity_gte）与条件校验 =="
req "更新策略条件 50" 200 "$O4/policy_upd.json" -X PUT "$BASE/api/workflow/approval-policies/$POLICY/update/" "${C[@]}" -d '{"condition":{"quantity_gte":50}}'
BODY=$(printf '{"sku_id":%s,"quantity":5}' "$SKU_F")
req "创建低于阈值单" 201 "$O4/mo3.json" -X POST "$BASE/api/production/orders/create/" "${C[@]}" -d "$BODY"
MO3=$(jget "$O4/mo3.json" "['id']")
req "低于阈值免审直通" 200 "$O4/mo3_conf.json" -X POST "$BASE/api/production/orders/$MO3/confirm/" "${C[@]}"
ast_eq "低于阈值 confirmed" confirmed "$(jget "$O4/mo3_conf.json" "['status']")"
BODY=$(printf '{"sku_id":%s,"quantity":50}' "$SKU_F")
req "创建达标单" 201 "$O4/mo4.json" -X POST "$BASE/api/production/orders/create/" "${C[@]}" -d "$BODY"
MO4=$(jget "$O4/mo4.json" "['id']")
req "达到阈值进入审批 202" 202 "$O4/mo4_conf.json" -X POST "$BASE/api/production/orders/$MO4/confirm/" "${C[@]}"
REC4=$(jexp "$O4/mo4_conf.json" "d['approval']['id']")
req "非法条件键拒绝" 400 "$O4/policy_bad1.json" -X PUT "$BASE/api/workflow/approval-policies/$POLICY/update/" "${C[@]}" -d '{"condition":{"bad_key":1}}'
ast_has "非法条件键提示" "不支持的条件键" "$(jget "$O4/policy_bad1.json" "['condition'][0]")"
req "非数字条件拒绝" 400 "$O4/policy_bad2.json" -X PUT "$BASE/api/workflow/approval-policies/$POLICY/update/" "${C[@]}" -d '{"condition":{"quantity_gte":"abc"}}'
ast_has "非数字条件提示" "必须是数字" "$(jget "$O4/policy_bad2.json" "['condition'][0]")"

echo "== 38. [P3-4] 取消/删除终止审批 =="
req "取消待审批单" 200 "$O4/mo4_cancel.json" -X POST "$BASE/api/production/orders/$MO4/cancel/" "${C[@]}" -d '{"reason":"计划变更"}'
ast_eq "取消单状态" cancelled "$(jget "$O4/mo4_cancel.json" "['status']")"
req "取消单审批详情" 200 "$O4/rec4.json" "$BASE/api/workflow/approvals/$REC4/" "${C[@]}"
ast_eq "审批随之终止" cancelled "$(jget "$O4/rec4.json" "['status']")"
BODY=$(printf '{"sku_id":%s,"quantity":60}' "$SKU_F")
req "创建删除测试单" 201 "$O4/mo5.json" -X POST "$BASE/api/production/orders/create/" "${C[@]}" -d "$BODY"
MO5=$(jget "$O4/mo5.json" "['id']")
req "删除测试单确认 202" 202 "$O4/mo5_conf.json" -X POST "$BASE/api/production/orders/$MO5/confirm/" "${C[@]}"
req "删除待审批草稿单" 200 "$O4/mo5_del.json" -X POST "$BASE/api/production/orders/$MO5/delete/" "${C[@]}"
ast_eq "删除响应 success" True "$(jget "$O4/mo5_del.json" "['success']")"
DBCHECK=$("$PY" "$BACK_DIR/manage.py" shell -c "
from workflow.models import ApprovalRecord
print('DBCHECK rec_for_mo5=%d' % ApprovalRecord.objects.filter(object_id=$MO5).count())" 2>&1 | grep DBCHECK | tail -1)
ast_eq "删除后审批记录清理" "DBCHECK rec_for_mo5=0" "$DBCHECK"

echo "== 39. [P3-4] 全自动节点直通 =="
BODY='{"name":"P3E2E-APPR-自动流程","nodes":[{"name":"自动通过","node_type":"auto"}]}'
req "创建自动流程" 201 "$O4/flow_auto.json" -X POST "$BASE/api/workflow/flows/create/" "${C[@]}" -d "$BODY"
FLOW_AUTO=$(jget "$O4/flow_auto.json" "['id']")
BODY=$(printf '{"flow":%s,"condition":null}' "$FLOW_AUTO")
req "策略切自动流程" 200 "$O4/policy_upd2.json" -X PUT "$BASE/api/workflow/approval-policies/$POLICY/update/" "${C[@]}" -d "$BODY"
BODY=$(printf '{"sku_id":%s,"quantity":7}' "$SKU_F")
req "创建自动直通单" 201 "$O4/mo6.json" -X POST "$BASE/api/production/orders/create/" "${C[@]}" -d "$BODY"
MO6=$(jget "$O4/mo6.json" "['id']")
req "自动节点确认直通" 200 "$O4/mo6_conf.json" -X POST "$BASE/api/production/orders/$MO6/confirm/" "${C[@]}"
ast_eq "自动直通 confirmed" confirmed "$(jget "$O4/mo6_conf.json" "['status']")"
req "自动直通日志" 200 "$O4/mo6_logs.json" "$BASE/api/production/orders/$MO6/logs/" "${C[@]}"
ast_eq "留痕全自动直通" 1 "$(jexp "$O4/mo6_logs.json" "sum(1 for l in d['results'] if '全自动' in l['description'])")"

echo "== 40. [P3-4] 匿名 401 与策略删除（解除后续块影响） =="
req "匿名确认 401" 401 "$O4/anon1.json" -X POST "$BASE/api/production/orders/$MO1/confirm/" -H "$H" -H "$J"
req "匿名审批 401" 401 "$O4/anon2.json" -X POST "$BASE/api/workflow/approvals/1/approve/" -H "$H" -H "$J"
req "删除策略" 204 "$O4/policy_del.json" -X DELETE "$BASE/api/workflow/approval-policies/$POLICY/delete/" "${C[@]}"

# ============================================================
# [P3-5] 生产前端 API 契约与菜单种子
# ============================================================
O5="$OUT/p35"
echo "== 41. [P3-5] 菜单种子下发（生产管理目录/路由/权限键） =="
req "我的菜单树" 200 "$O5/menu.json" "${C[@]}" "$BASE/api/roles/menus/mine/"
ast_eq "菜单含 /production/boms" "YES" "$(mcheck route /production/boms)"
ast_eq "菜单含 /production/orders" "YES" "$(mcheck route /production/orders)"
ast_eq "生产管理目录含 BOM/生产单" "YES" "$(mcheck dirchild 生产管理 /production/boms /production/orders)"
ast_eq "生产管理排序 15" "15" "$(mcheck sort 生产管理)"
ast_eq "采购管理排序 10 未破坏" "10" "$(mcheck sort 采购管理)"
ast_eq "权限键 生产 16 项" "YES" "$(mcheck keys \
  production:bom:view production:bom:create production:bom:update production:bom:activate production:bom:delete \
  production:order:view production:order:create production:order:update production:order:confirm \
  production:order:issue production:order:produce production:order:cancel production:order:delete \
  production:cost:view production:cost:create production:cost:delete)"

echo "== 42. [P3-5] 夹具（前端页面 API） =="
FIX=$("$PY" "$BACK_DIR/manage.py" shell -c "
from decimal import Decimal
from products.models import Product, Sku
from production import services
from warehouse.models import Warehouse
from warehouse.services import record_movement
costs = {'F': '0', 'S': '0', 'R': '2', 'R2': '3.33'}
mtypes = {'F': 'finished', 'S': 'semi', 'R': 'raw', 'R2': 'raw'}
skus = {}
for tag in ('F', 'S', 'R', 'R2'):
    p = Product.objects.create(title='P3E2E-FE-' + tag, material_type=mtypes[tag])
    skus[tag] = Sku.objects.create(product=p, price=Decimal('50'), cost=Decimal(costs[tag]))
bom_f = services.create_bom(sku=skus['F'], items=[
    {'sku': skus['S'], 'quantity': Decimal('2'), 'loss_rate': Decimal('0')},
    {'sku': skus['R'], 'quantity': Decimal('1'), 'loss_rate': Decimal('10')},
])
bom_s = services.create_bom(sku=skus['S'], items=[
    {'sku': skus['R2'], 'quantity': Decimal('3'), 'loss_rate': Decimal('0')},
])
services.activate_bom(bom_f)
services.activate_bom(bom_s)
wh = Warehouse.objects.filter(is_active=True).order_by('-is_default', 'id').first()
record_movement(sku=skus['R'], warehouse=wh, biz_type='opening', quantity=1000)
record_movement(sku=skus['R2'], warehouse=wh, biz_type='opening', quantity=1000)
record_movement(sku=skus['S'], warehouse=wh, biz_type='opening', quantity=100)
print('E_FIXTURE F=%d S=%d R=%d R2=%d BOMF=%d BOMS=%d' % (
    skus['F'].id, skus['S'].id, skus['R'].id, skus['R2'].id, bom_f.id, bom_s.id))
" 2>&1 | grep FIXTURE | tail -1)
echo "  $FIX"
SKU_F=$(echo "$FIX" | sed -n 's/.*FIXTURE F=\([0-9]*\).*/\1/p')
SKU_S=$(echo "$FIX" | sed -n 's/.* S=\([0-9]*\) R=.*/\1/p')
SKU_R=$(echo "$FIX" | sed -n 's/.* R=\([0-9]*\) R2=.*/\1/p')
SKU_R2=$(echo "$FIX" | sed -n 's/.*R2=\([0-9]*\).*/\1/p')
BOM_F=$(echo "$FIX" | sed -n 's/.*BOMF=\([0-9]*\).*/\1/p')
if [ -n "$SKU_F" ] && [ -n "$SKU_S" ] && [ -n "$SKU_R" ] && [ -n "$SKU_R2" ] && [ -n "$BOM_F" ]; then
  ok "夹具就绪" "F=$SKU_F S=$SKU_S R=$SKU_R R2=$SKU_R2 BOMF=$BOM_F"
else
  bad "夹具" "五个 id" "$FIX"
fi

echo "== 43. [P3-5] BOM 管理页面 API（列表/详情/多层需求展开/草稿增删） =="
req "BOM 列表(搜索)" 200 "$O5/boms.json" "${C[@]}" "$BASE/api/production/boms/?q=P3E2E-FE-&page=1&page_size=20"
ast_eq "BOM 数量 2" 2 "$(jget "$O5/boms.json" "['count']")"
ast_eq "列表含 item_count" "True" "$(jexp "$O5/boms.json" "all('item_count' in r for r in d['results'])")"
req "BOM 详情" 200 "$O5/bomf.json" "${C[@]}" "$BASE/api/production/boms/$BOM_F/"
ast_eq "详情含子件 2 行" 2 "$(jexp "$O5/bomf.json" "len(d['items'])")"
ast_eq "含损耗单耗 1.1" "1.1000" "$(jexp "$O5/bomf.json" "[i['effective_quantity'] for i in d['items'] if i['sku']==$SKU_R][0]")"
req "多层需求展开 F x10" 200 "$O5/req.json" "${C[@]}" "$BASE/api/production/boms/requirements/?sku_id=$SKU_F&quantity=10"
ast_eq "顶层需求量 10" "10.0000" "$(jget "$O5/req.json" "['tree']['quantity']")"
ast_eq "半成品 S 需求 20" "20.0000" "$(jexp "$O5/req.json" "d['tree']['children'][0]['quantity']")"
ast_eq "S 下钻 R2 需求 60" "60.0000" "$(jexp "$O5/req.json" "d['tree']['children'][0]['children'][0]['quantity']")"
ast_eq "外购件叶子 2 个" 2 "$(jexp "$O5/req.json" "len(d['leaves'])")"
BODY=$(printf '{"sku_id":%s,"remark":"P3E2E-FE-前端草稿","items":[{"sku_id":%s,"quantity":"2.5","loss_rate":"1"}]}' "$SKU_F" "$SKU_R2")
req "创建草稿 BOM" 201 "$O5/bomdraft.json" -X POST "$BASE/api/production/boms/create/" "${C[@]}" -d "$BODY"
BOM_DRAFT=$(jget "$O5/bomdraft.json" "['id']")
ast_eq "草稿版本 v2" 2 "$(jget "$O5/bomdraft.json" "['version']")"
req "删除草稿 BOM" 200 "$O5/bomdel.json" -X POST "$BASE/api/production/boms/$BOM_DRAFT/delete/" "${C[@]}"
ast_eq "删除成功" "True" "$(jget "$O5/bomdel.json" "['success']")"

echo "== 44. [P3-5] 生产单页面 API（建单/确认自动子单/双闭环/成本/封账） =="
BODY=$(printf '{"sku_id":%s,"quantity":10}' "$SKU_F")
req "创建生产单" 201 "$O5/mo.json" -X POST "$BASE/api/production/orders/create/" "${C[@]}" -d "$BODY"
MO=$(jget "$O5/mo.json" "['id']")
MO_CODE=$(jget "$O5/mo.json" "['code']")
echo "$MO_CODE" | grep -Eq '^MO[0-9]{8}[0-9]{4}$' && ok "单号 MO+日期+4 位" "$MO_CODE" || bad "单号格式" "MO############" "$MO_CODE"
ast_eq "缺省取启用 BOM" "$BOM_F" "$(jget "$O5/mo.json" "['bom']")"
ast_eq "初始状态 draft" "draft" "$(jget "$O5/mo.json" "['status']")"
req "列表按单号搜索" 200 "$O5/molist.json" "${C[@]}" "$BASE/api/production/orders/?q=$MO_CODE"
ast_eq "命中 1 单" 1 "$(jget "$O5/molist.json" "['count']")"
ast_eq "列表带 pending_approval 键(None)" "None" "$(jget "$O5/molist.json" "['results'][0]['pending_approval']")"
req "更新备注" 200 "$O5/moupd.json" -X PUT "$BASE/api/production/orders/$MO/update/" "${C[@]}" -d '{"note":"P3E2E-FE-前端建单"}'
ast_eq "备注回显" "P3E2E-FE-前端建单" "$(jget "$O5/moupd.json" "['note']")"
req "确认生产单(免审)" 200 "$O5/moconf.json" -X POST "$BASE/api/production/orders/$MO/confirm/" "${C[@]}"
ast_eq "状态 confirmed" "confirmed" "$(jget "$O5/moconf.json" "['status']")"
ast_eq "领料行 2 条" 2 "$(jexp "$O5/moconf.json" "len(d['lines'])")"
ast_eq "应领 S20 / R11" "20,11" "$(jexp "$O5/moconf.json" "','.join(str(l['required_quantity']) for l in d['lines'])")"
ast_eq "自动子单 1 个" 1 "$(jexp "$O5/moconf.json" "len(d['sub_orders'])")"
SUB=$(jexp "$O5/moconf.json" "d['sub_orders'][0]['id']")
SUB_CODE=$(jexp "$O5/moconf.json" "d['sub_orders'][0]['code']")
req "子单详情(父单回显)" 200 "$O5/subdetail.json" "${C[@]}" "$BASE/api/production/orders/$SUB/"
ast_eq "子单 parent_order_code" "$MO_CODE" "$(jget "$O5/subdetail.json" "['parent_order_code']")"
req "确认子单" 200 "$O5/subconf.json" -X POST "$BASE/api/production/orders/$SUB/confirm/" "${C[@]}"
SUB_LINE=$(jexp "$O5/subconf.json" "d['lines'][0]['id']")
BODY=$(printf '{"items":[{"line_id":%s,"quantity":60}]}' "$SUB_LINE")
req "子单领料 R2x60" 200 "$O5/subissue.json" -X POST "$BASE/api/production/orders/$SUB/issue/" "${C[@]}" -d "$BODY"
req "子单产出 20" 200 "$O5/subprod.json" -X POST "$BASE/api/production/orders/$SUB/produce/" "${C[@]}" -d '{"quantity":20}'
ast_eq "子单完工" "completed" "$(jget "$O5/subprod.json" "['status']")"
PARENT_LINE_S=$(jexp "$O5/moconf.json" "[l['id'] for l in d['lines'] if l['sku']==$SKU_S][0]")
PARENT_LINE_R=$(jexp "$O5/moconf.json" "[l['id'] for l in d['lines'] if l['sku']==$SKU_R][0]")
BODY=$(printf '{"items":[{"line_id":%s,"quantity":20},{"line_id":%s,"quantity":11}]}' "$PARENT_LINE_S" "$PARENT_LINE_R")
req "主单领料 S20+R11" 200 "$O5/moissue.json" -X POST "$BASE/api/production/orders/$MO/issue/" "${C[@]}" -d "$BODY"
ast_eq "领料后 in_progress" "in_progress" "$(jget "$O5/moissue.json" "['status']")"
ast_eq "S 行已领 20" 20 "$(jexp "$O5/moissue.json" "[l['issued_quantity'] for l in d['lines'] if l['sku']==$SKU_S][0]")"
req "超领守卫 R 行再领 1" 400 "$O5/moover.json" -X POST "$BASE/api/production/orders/$MO/issue/" "${C[@]}" -d "$(printf '{"items":[{"line_id":%s,"quantity":1}]}' "$PARENT_LINE_R")"
req "生产中录入工费 100.20" 201 "$O5/costadd.json" -X POST "$BASE/api/production/orders/$MO/costs/add/" "${C[@]}" -d '{"cost_type":"labor","amount":"100.20","remark":"装配工"}'
COST_ID=$(jget "$O5/costadd.json" "['id']")
ast_eq "费用行类型显示" "人工费用" "$(jget "$O5/costadd.json" "['cost_type_display']")"
ast_eq "费用行录入人" "admin" "$(jget "$O5/costadd.json" "['username']")"
req "主单产出 10" 200 "$O5/moprod.json" -X POST "$BASE/api/production/orders/$MO/produce/" "${C[@]}" -d '{"quantity":10}'
ast_eq "产量达标自动结单" "completed" "$(jget "$O5/moprod.json" "['status']")"
req "成本汇总" 200 "$O5/mocost.json" "${C[@]}" "$BASE/api/production/orders/$MO/costs/"
ast_eq "材料明细 2 行" 2 "$(jexp "$O5/mocost.json" "len(d['materials'])")"
ast_eq "半成品均价 9.99(卷积)" "9.99" "$(jexp "$O5/mocost.json" "[m['unit_cost'] for m in d['materials'] if m['sku_id']==$SKU_S][0]")"
ast_eq "材料成本 221.80" "221.80" "$(jget "$O5/mocost.json" "['material_cost']")"
ast_eq "工费 100.20" "100.20" "$(jget "$O5/mocost.json" "['labor_cost']")"
ast_eq "总成本 322.00" "322.00" "$(jget "$O5/mocost.json" "['total_cost']")"
ast_eq "单位成本 32.20" "32.20" "$(jget "$O5/mocost.json" "['unit_cost']")"
ast_eq "完工尾差 0.00" "0.00" "$(jget "$O5/mocost.json" "['rounding_diff']")"
ast_eq "费用行 1 条" 1 "$(jexp "$O5/mocost.json" "len(d['cost_lines'])")"
req "完工后录入拒绝" 400 "$O5/costadd2.json" -X POST "$BASE/api/production/orders/$MO/costs/add/" "${C[@]}" -d '{"cost_type":"other","amount":"1"}'
req "完工后删除拒绝" 400 "$O5/costdel2.json" -X POST "$BASE/api/production/orders/$MO/costs/$COST_ID/delete/" "${C[@]}"

echo "== 45. [P3-5] 列表筛选/日志/匿名 401 =="
req "仅主单筛选" 200 "$O5/moparent.json" "${C[@]}" "$BASE/api/production/orders/?parent_only=1&q=P3E2E-FE-"
ast_eq "主单筛选 1 条" 1 "$(jget "$O5/moparent.json" "['count']")"
req "子单搜索" 200 "$O5/subsearch.json" "${C[@]}" "$BASE/api/production/orders/?q=$SUB_CODE"
ast_eq "子单命中 1 条" 1 "$(jget "$O5/subsearch.json" "['count']")"
req "主单日志" 200 "$O5/mologs.json" "${C[@]}" "$BASE/api/production/orders/$MO/logs/"
ast_eq "日志非空" "True" "$(jexp "$O5/mologs.json" "len(d['results'])>0")"
ast_eq "日志含结单留痕" "True" "$(jexp "$O5/mologs.json" "any('结单' in r['description'] or '完工' in r['description'] for r in d['results'])")"
req "已完成单产物产出拒绝" 400 "$O5/moprod2.json" -X POST "$BASE/api/production/orders/$MO/produce/" "${C[@]}" -d '{"quantity":1}'
req "匿名访问 BOM 列表" 401 "$O5/anon.json" "$BASE/api/production/boms/" -H "$H"

echo "== 46. 终清理（残留核验） =="
CLEANOUT=$(cleanup_prefix); echo "  $CLEANOUT"
ast_eq "残留清零" "LEFTOVER=0/0/0/0/0/0/0/0" "$CLEANOUT"

echo
echo "========================================"
echo "Phase 3 E2E 结果：PASS=$PASS FAIL=$FAIL"
echo "========================================"
[ "$FAIL" -eq 0 ] && exit 0 || exit 1
