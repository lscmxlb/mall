#!/bin/bash
# Phase 2 全链路回归 E2E（P2-1 往来单位 → P2-2 采购单 → P2-3 应付付款 → P2-4 审批策略 → P2-5 采购前端与菜单种子）
#
# 覆盖 45 组场景（合并自 P2-1~P2-5 各阶段脚本，登录/CSRF 仅计一次，共 294 断言）：
#   0  预清理（P2E2E- 前缀，可重复执行）
#   1  登录租户 #1 与 CSRF
#   [P2-1 往来单位主数据] 2-8：D20 取号 BP → 三级筛选 → 详情/更新 → 删除保护与解除 → 期初应付挂 partner
#   [P2-2 采购单核心] 9-19：夹具 → PO 取号/金额/快照 → 列表筛选 → 草稿编辑 → 确认 → 部分/全部收货
#        （purchase_in 流水）→ 取消链路 → 边界 → 清理核对
#   [P2-3 应付与付款] 20-25：税率挂商品（D22）→ 收货自动计提 AP（账期到期日）→ 付款链路（超付/部分/付清）→ 清理核对
#   [P2-4 审批策略] 26-35：策略 CRUD/条件校验 → 小额免审直通(200) → 大额发起(202 保持草稿) →
#        待办/通过回调 → 驳回重提 → 取消终止 → 守卫 → 策略更新删除
#   [P2-5 采购前端与菜单种子] 36-43：菜单下发（目录/排序/20 权限键）→ 供应商页面 API →
#        审批流端点（节点整体替换/校验）→ 小额直通与大额审批全链 → 删除守卫 → 匿名 401
#  44  终清理（残留核验）
#
# 用法（密码只从环境变量读取，不写入仓库）：
#   export T1_PWD=...   # 租户 #1 管理员 admin
#   bash back/docs/test/phase2_e2e.sh
#
# 前置：后端运行于 127.0.0.1:8020；本地租户会计档案须为「未开账」（可写期初）。
# 说明：脚本对租户 #1（localhost）执行；开始与分组边界各清理 “P2E2E-” 前缀测试数据，
#       中途失败可重跑（重跑自动清掉上次残留）；连续两次运行结果一致（幂等）。
# 兼容：macOS 自带 bash 3.2——请求体先写入变量，命令替换内不嵌套转义引号。

set -u

BASE=${BASE:-http://127.0.0.1:8020}
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
BACK_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
PY="$BACK_DIR/.venv/bin/python"
OUT=${OUT:-/tmp/phase2_e2e_out}
rm -rf "$OUT" && mkdir -p "$OUT"

: "${T1_PWD:?请先 export T1_PWD（租户 #1 admin 密码）}"
T1_USER=${T1_USER:-admin}

H='Host: localhost'
J='Content-Type: application/json'
PASS=0; FAIL=0
ok(){ PASS=$((PASS+1)); echo "  [PASS] $1 = $2"; }
bad(){ FAIL=$((FAIL+1)); echo "  [FAIL] $1: 期望 $2，实际 $3"; }
ast_eq(){ if [ "$2" = "$3" ]; then ok "$1" "$3"; else bad "$1" "$2" "$3"; fi; }
ast_ne(){ if [ "$2" != "$3" ]; then ok "$1" "$3"; else bad "$1" "!= $2" "$3"; fi; }
jget(){ "$PY" -c "import json;print(json.load(open('$1'))$2)" 2>/dev/null || true; }
jpy(){ local code=$1; shift; "$PY" -c "$code" "$@" 2>/dev/null || true; }

# req 名称 期望码 输出文件 [curl 参数...]：发请求并断言状态码
req(){
  local name=$1 expected=$2 file=$3; shift 3
  local code
  code=$(curl -s -o "$file" -w '%{http_code}' "$@")
  ast_eq "$name" "$expected" "$code"
}

# 菜单树断言：mcheck route /path | dirchild 目录名 子路由... | sort 菜单名 | keys 权限键...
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

# 清理 P2E2E- 前缀测试数据（全模型覆盖：审批记录先终止避免 PROTECT）
cleanup_prefix(){
  "$PY" "$BACK_DIR/manage.py" shell -c "
from django.db.models import Q
from accounting.models import Fact
from finance.models import Payable, Payment, Receivable
from workflow.services import purge_approvals
from workflow.models import ApprovalFlow, ApprovalPolicy, ApprovalRecord
from purchase.models import PurchaseOrder
from partners.models import BusinessPartner
from products.models import Product, Sku
prefix = 'P2E2E-'
orders = PurchaseOrder.objects.filter(partner__name__startswith=prefix)
for o in orders:
    purge_approvals(o)
ids = list(Payable.objects.filter(partner__name__startswith=prefix).values_list('id', flat=True))
npymt, _ = Payment.objects.filter(partner__name__startswith=prefix).delete()
nrec, _ = Receivable.objects.filter(partner__name__startswith=prefix).delete()
nfact, _ = Fact.objects.filter(Q(lines__partner__name__startswith=prefix)).distinct().delete()
npay, _ = Payable.objects.filter(id__in=ids).delete()
no, _ = orders.delete()
ApprovalRecord.objects.filter(flow__name__startswith=prefix).delete()
npoli, _ = ApprovalPolicy.objects.filter(name__startswith=prefix).delete()
nf, _ = ApprovalFlow.objects.filter(name__startswith=prefix).delete()
Sku.objects.filter(product__title__startswith=prefix).delete()
npr, _ = Product.objects.filter(title__startswith=prefix).delete()
npa, _ = BusinessPartner.objects.filter(name__startswith=prefix).delete()
print('CLEANUP payables=%d payments=%d receivables=%d facts=%d orders=%d policies=%d flows=%d partners=%d products=%d' % (npay, npymt, nrec, nfact, no, npoli, nf, npa, npr))
" 2>&1 | grep CLEANUP | tail -1
}

# P2-4 审批流夹具（按名称幂等）
setup_flow(){
  "$PY" "$BACK_DIR/manage.py" shell -c "
from workflow.models import ApprovalFlow, ApprovalNode
from django.contrib.auth import get_user_model
admin = get_user_model().objects.get(username='admin')
flow, _ = ApprovalFlow.objects.get_or_create(name='P2E2E-金额审批流', defaults={'created_by_id': admin.id})
if not flow.nodes.exists():
    ApprovalNode.objects.create(flow=flow, name='主管审批', order=1, node_type='user', user_id=admin.id)
print('FLOWID=%d' % flow.id)
" 2>&1 | grep FLOWID | tail -1
}

echo "== 0. 预清理（上次失败残留） =="
cleanup_prefix

echo "== 1. 登录租户 #1 =="
BODY=$(printf '{"username":"%s","password":"%s"}' "$T1_USER" "$T1_PWD")
req "租户登录" 200 "$OUT/login.json" -X POST "$BASE/api/auth/login/" -H "$H" -H "$J" -c "$OUT/cookie.txt" -d "$BODY"
CSRF=$(awk '$6=="csrftoken"{print $7}' "$OUT/cookie.txt")
[ -n "$CSRF" ] && ok "CSRF token 提取" "ok" || bad "CSRF token 提取" "非空" "空"
C=( -H "$H" -b "$OUT/cookie.txt" -H "$J" -H "X-CSRFToken: $CSRF" )

# ==================== P2-1 往来单位主数据 ====================
STAMP=$(date +%s)
NAME_A="P2E2E-供应商-$STAMP"
NAME_B="P2E2E-客户-$STAMP"

echo "== 2. [P2-1] 创建往来单位（自动取号） =="
BODY=$(printf '{"type":"supplier","name":"%s","contact_person":"张三","phone":"13800000000","credit_days":45}' "$NAME_A")
req "创建单位A" 201 "$OUT/pa.json" -X POST "$BASE/api/partners/create/" "${C[@]}" -d "$BODY"
PA_ID=$(jget "$OUT/pa.json" "['id']")
PA_CODE=$(jget "$OUT/pa.json" "['code']")
PA_TYPE_DISPLAY=$(jget "$OUT/pa.json" "['type_display']")
echo "$PA_CODE" | grep -Eq '^BP[0-9]{6}$' && ok "A 编码格式 BP+6位序号" "$PA_CODE" || bad "A 编码格式" "BP######" "$PA_CODE"
ast_eq "A 类型回显" "供应商" "$PA_TYPE_DISPLAY"

echo "== 3. [P2-1] 列表筛选 =="
req "列表全量" 200 "$OUT/list.json" "$BASE/api/partners/?page=1&page_size=50" "${C[@]}"
N=$(jget "$OUT/list.json" "['count']")
[ "${N:-0}" -ge 1 ] && ok "列表 count>=1" "$N" || bad "列表 count" ">=1" "$N"
req "按 type 筛选" 200 "$OUT/l_sup.json" "$BASE/api/partners/?type=supplier" "${C[@]}"
N=$(jget "$OUT/l_sup.json" "['count']")
[ "${N:-0}" -ge 1 ] && ok "type=supplier count>=1" "$N" || bad "type=supplier count" ">=1" "$N"
req "按 q 搜索" 200 "$OUT/l_q.json" "$BASE/api/partners/?q=$STAMP" "${C[@]}"
N=$(jget "$OUT/l_q.json" "['count']")
[ "${N:-0}" -ge 1 ] && ok "q 搜索命中" "$N" || bad "q 搜索 count" ">=1" "$N"
req "停用筛选" 200 "$OUT/l_off.json" "$BASE/api/partners/?is_active=false" "${C[@]}"
N=$(jget "$OUT/l_off.json" "['count']")
ast_eq "is_active=false 无命中" 0 "$N"

echo "== 4. [P2-1] 详情 / 更新 =="
req "详情" 200 "$OUT/detail.json" "$BASE/api/partners/$PA_ID/" "${C[@]}"
ast_eq "详情名称" "$NAME_A" "$(jget "$OUT/detail.json" "['name']")"
BODY=$(printf '{"contact_person":"李四","is_active":false}')
req "更新(停用)" 200 "$OUT/upd.json" -X PUT "$BASE/api/partners/$PA_ID/update/" "${C[@]}" -d "$BODY"
ast_eq "更新后联系人" "李四" "$(jget "$OUT/upd.json" "['contact_person']")"
ast_eq "更新后停用" "False" "$(jget "$OUT/upd.json" "['is_active']")"

echo "== 5. [P2-1] 删除未被引用单位 =="
req "删除A(未引用)" 204 "$OUT/del_a.json" -X DELETE "$BASE/api/partners/$PA_ID/delete/" "${C[@]}"

echo "== 6. [P2-1] 期初应付挂 partner =="
BODY=$(printf '{"type":"customer","name":"%s"}' "$NAME_B")
req "创建单位B" 201 "$OUT/pb.json" -X POST "$BASE/api/partners/create/" "${C[@]}" -d "$BODY"
PB_ID=$(jget "$OUT/pb.json" "['id']")
BODY=$(printf '{"direction":"payable","partner":%s,"amount":"1000.50","note":"P2E2E 期初"}' "$PB_ID")
req "创建期初应付" 201 "$OUT/rp.json" -X POST "$BASE/api/finance/opening/receivable-payable/" "${C[@]}" -d "$BODY"
RP_ID=$(jget "$OUT/rp.json" "['id']")
ast_eq "期初回显 partner_name" "$NAME_B" "$(jget "$OUT/rp.json" "['partner_name']")"
ast_eq "期初方向" "payable" "$(jget "$OUT/rp.json" "['direction']")"
req "期初列表含 partner_name" 200 "$OUT/rp_list.json" "$BASE/api/finance/opening/receivable-payable/" "${C[@]}"
HAS=$("$PY" -c "
import json
d = json.load(open('$OUT/rp_list.json'))
hit = [r for r in d.get('results', []) if r.get('id') == $RP_ID]
print(hit[0].get('partner_name') if hit else '')
" 2>/dev/null)
ast_eq "列表中 partner_name" "$NAME_B" "$HAS"

echo "== 7. [P2-1] 删除被引用单位 → 保护 =="
req "删除B(被引用)" 400 "$OUT/del_b.json" -X DELETE "$BASE/api/partners/$PB_ID/delete/" "${C[@]}"
grep -q "不能删除" "$OUT/del_b.json" && ok "保护提示文案" "含「不能删除」" || bad "保护提示文案" "含「不能删除」" "$(cat "$OUT/del_b.json")"

echo "== 8. [P2-1] 解除引用后可删 =="
req "删期初应付" 204 "$OUT/del_rp.json" -X DELETE "$BASE/api/finance/opening/receivable-payable/$RP_ID/" "${C[@]}"
req "删除B(已解除)" 204 "$OUT/del_b2.json" -X DELETE "$BASE/api/partners/$PB_ID/delete/" "${C[@]}"

# ==================== P2-2 采购单核心 ====================
STAMP=$(date +%s)
echo "== 9. [P2-2] 夹具（供应商/非供应商/商品） =="
BODY=$(printf '{"type":"supplier","name":"P2E2E-供应商-%s","contact_person":"王五"}' "$STAMP")
req "创建供应商" 201 "$OUT/partner.json" -X POST "$BASE/api/partners/create/" "${C[@]}" -d "$BODY"
PARTNER_ID=$(jget "$OUT/partner.json" "['id']")
PCODE=$(jget "$OUT/partner.json" "['code']")
echo "$PCODE" | grep -Eq '^BP[0-9]{6}$' && ok "供应商编码 BP######" "$PCODE" || bad "供应商编码" "BP######" "$PCODE"
BODY=$(printf '{"type":"customer","name":"P2E2E-客户-%s"}' "$STAMP")
req "创建非供应商" 201 "$OUT/customer.json" -X POST "$BASE/api/partners/create/" "${C[@]}" -d "$BODY"
CUSTOMER_ID=$(jget "$OUT/customer.json" "['id']")

BODY=$(printf '{"title":"P2E2E-采购商品-%s","summary":"e2e","content":"<p>e2e</p>","status":"published","material_type":"raw","has_specs":false,"price":"88.50","categories":[],"tags":[]}' "$STAMP")
req "创建商品" 201 "$OUT/product.json" -X POST "$BASE/api/products/create/" "${C[@]}" -d "$BODY"
PID=$(jget "$OUT/product.json" "['id']")
SKUID=$(jget "$OUT/product.json" "['skus'][0]['id']")
ast_ne "默认 SKU 生成" "" "$SKUID"
req "仓库列表" 200 "$OUT/wh.json" "${C[@]}" "$BASE/api/warehouse/list/"
WHID=$(jget "$OUT/wh.json" "['results'][0]['id']")

echo "== 10. [P2-2] 创建采购单 =="
BODY=$(printf '{"partner_id":%s,"warehouse_id":%s,"note":"P2E2E","items":[{"sku_id":%s,"quantity":10,"unit_price":"5.50"}]}' "$PARTNER_ID" "$WHID" "$SKUID")
req "创建采购单" 201 "$OUT/po.json" -X POST "$BASE/api/purchase/orders/create/" "${C[@]}" -d "$BODY"
POID=$(jget "$OUT/po.json" "['id']")
POCODE=$(jget "$OUT/po.json" "['code']")
echo "$POCODE" | grep -Eq '^PO[0-9]{12}$' && ok "单号 PO+日期+4序" "$POCODE" || bad "单号格式" "PO############" "$POCODE"
ast_eq "初始状态" "draft" "$(jget "$OUT/po.json" "['status']")"
ast_eq "状态回显" "草稿" "$(jget "$OUT/po.json" "['status_display']")"
ast_eq "金额 10x5.50" "55.00" "$(jget "$OUT/po.json" "['total_amount']")"
ast_eq "明细 SKU 编码" "$(jget "$OUT/product.json" "['skus'][0]['code']")" "$(jget "$OUT/po.json" "['items'][0]['sku_code']")"
ast_eq "明细金额" "55.00" "$(jget "$OUT/po.json" "['items'][0]['amount']")"
ITEM_ID=$(jget "$OUT/po.json" "['items'][0]['id']")

echo "== 11. [P2-2] 列表筛选 =="
req "status=draft" 200 "$OUT/l_draft.json" "${C[@]}" "$BASE/api/purchase/orders/?status=draft&page_size=50"
HAS=$("$PY" -c "import json;d=json.load(open('$OUT/l_draft.json'));print(any(r['id']==$POID for r in d['results']))")
ast_eq "草稿列表含新单" "True" "$HAS"
req "q=单号" 200 "$OUT/l_q.json" "${C[@]}" "$BASE/api/purchase/orders/?q=$POCODE"
ast_eq "单号搜索 count=1" "1" "$(jget "$OUT/l_q.json" "['count']")"
req "partner_id 筛选" 200 "$OUT/l_p.json" "${C[@]}" "$BASE/api/purchase/orders/?partner_id=$PARTNER_ID"
ast_eq "供应商筛选 count=1" "1" "$(jget "$OUT/l_p.json" "['count']")"
req "status=received 无命中" 200 "$OUT/l_r.json" "${C[@]}" "$BASE/api/purchase/orders/?status=received&partner_id=$PARTNER_ID"
ast_eq "已收货无命中" "0" "$(jget "$OUT/l_r.json" "['count']")"

echo "== 12. [P2-2] 详情与日志 =="
req "详情" 200 "$OUT/detail.json" "${C[@]}" "$BASE/api/purchase/orders/$POID/"
ast_eq "详情含供应商名" "P2E2E-供应商-$STAMP" "$(jget "$OUT/detail.json" "['partner_name']")"
req "日志" 200 "$OUT/logs.json" "${C[@]}" "$BASE/api/purchase/orders/$POID/logs/"
ast_eq "日志含创建动作" "True" "$("$PY" -c "import json;d=json.load(open('$OUT/logs.json'));print(any(r['action']=='created' for r in d['results']))")"

echo "== 13. [P2-2] 草稿编辑 =="
BODY=$(printf '{"items":[{"sku_id":%s,"quantity":4,"unit_price":"5.50"}],"note":"P2E2E-改"}' "$SKUID")
req "编辑明细 4x5.50" 200 "$OUT/upd.json" -X PUT "$BASE/api/purchase/orders/$POID/update/" "${C[@]}" -d "$BODY"
ast_eq "重算金额 22.00" "22.00" "$(jget "$OUT/upd.json" "['total_amount']")"
ast_eq "明细数 1" "1" "$("$PY" -c "import json;print(len(json.load(open('$OUT/upd.json'))['items']))")"
ITEM_ID=$(jget "$OUT/upd.json" "['items'][0]['id']")

echo "== 14. [P2-2] 确认 =="
req "确认" 200 "$OUT/confirm.json" -X PUT "$BASE/api/purchase/orders/$POID/confirm/" "${C[@]}"
ast_eq "状态 confirmed" "confirmed" "$(jget "$OUT/confirm.json" "['status']")"
ast_ne "确认时间已落" "" "$(jget "$OUT/confirm.json" "['confirmed_at']")"
req "重复确认→400" 400 "$OUT/confirm2.json" -X PUT "$BASE/api/purchase/orders/$POID/confirm/" "${C[@]}"

echo "== 15. [P2-2] 部分收货 =="
BODY=$(printf '{"items":[{"item_id":%s,"quantity":2}]}' "$ITEM_ID")
req "收货 2 件" 200 "$OUT/recv1.json" -X POST "$BASE/api/purchase/orders/$POID/receive/" "${C[@]}" -d "$BODY"
ast_eq "状态 partial_received" "partial_received" "$(jget "$OUT/recv1.json" "['status']")"
ast_eq "累计收货 2" "2" "$(jget "$OUT/recv1.json" "['items'][0]['received_quantity']")"
ast_eq "未收 2" "2" "$(jget "$OUT/recv1.json" "['items'][0]['unreceived_quantity']")"
req "商品库存=2" 200 "$OUT/pd1.json" "${C[@]}" "$BASE/api/products/$PID/"
ast_eq "可用库存 2" "2" "$(jget "$OUT/pd1.json" "['stock']")"
req "流水 purchase_in" 200 "$OUT/mv.json" "${C[@]}" "$BASE/api/warehouse/movements/?biz_ref=$POCODE&biz_type=purchase_in"
ast_eq "流水条数 1" "1" "$(jget "$OUT/mv.json" "['count']")"
ast_eq "流水数量 2" "2" "$(jget "$OUT/mv.json" "['results'][0]['quantity']")"
ast_eq "流水成本 5.5000" "5.5000" "$(jget "$OUT/mv.json" "['results'][0]['unit_cost']")"
BODY=$(printf '{"items":[{"item_id":%s,"quantity":99}]}' "$ITEM_ID")
req "超收→400" 400 "$OUT/over.json" -X POST "$BASE/api/purchase/orders/$POID/receive/" "${C[@]}" -d "$BODY"

echo "== 16. [P2-2] 全部收货 =="
BODY=$(printf '{"items":[{"item_id":%s,"quantity":2}]}' "$ITEM_ID")
req "收尾 2 件" 200 "$OUT/recv2.json" -X POST "$BASE/api/purchase/orders/$POID/receive/" "${C[@]}" -d "$BODY"
ast_eq "状态 received" "received" "$(jget "$OUT/recv2.json" "['status']")"
ast_ne "收货完成时间已落" "" "$(jget "$OUT/recv2.json" "['received_at']")"
req "商品库存=4" 200 "$OUT/pd2.json" "${C[@]}" "$BASE/api/products/$PID/"
ast_eq "可用库存 4" "4" "$(jget "$OUT/pd2.json" "['stock']")"
req "终态取消→400" 400 "$OUT/c_r.json" -X PUT "$BASE/api/purchase/orders/$POID/cancel/" "${C[@]}"
req "终态删除→400" 400 "$OUT/d_r.json" -X DELETE "$BASE/api/purchase/orders/$POID/delete/" "${C[@]}"

echo "== 17. [P2-2] 取消链路与草稿删除 =="
BODY=$(printf '{"partner_id":%s,"warehouse_id":%s,"items":[{"sku_id":%s,"quantity":1,"unit_price":"5.50"}]}' "$PARTNER_ID" "$WHID" "$SKUID")
req "创建第二单" 201 "$OUT/po2.json" -X POST "$BASE/api/purchase/orders/create/" "${C[@]}" -d "$BODY"
PO2=$(jget "$OUT/po2.json" "['id']")
ITEM2=$(jget "$OUT/po2.json" "['items'][0]['id']")
BODY=$(printf '{"items":[{"item_id":%s,"quantity":1}]}' "$ITEM2")
req "草稿直接收货→400" 400 "$OUT/recv_draft.json" -X POST "$BASE/api/purchase/orders/$PO2/receive/" "${C[@]}" -d "$BODY"
req "确认第二单" 200 "$OUT/c2.json" -X PUT "$BASE/api/purchase/orders/$PO2/confirm/" "${C[@]}"
BODY='{"reason":"P2E2E"}'
req "取消第二单" 200 "$OUT/cancel.json" -X PUT "$BASE/api/purchase/orders/$PO2/cancel/" "${C[@]}" -d "$BODY"
ast_eq "状态 cancelled" "cancelled" "$(jget "$OUT/cancel.json" "['status']")"
req "重复取消→400" 400 "$OUT/cancel2.json" -X PUT "$BASE/api/purchase/orders/$PO2/cancel/" "${C[@]}"
req "取消单删除→400" 400 "$OUT/d_c.json" -X DELETE "$BASE/api/purchase/orders/$PO2/delete/" "${C[@]}"

BODY=$(printf '{"partner_id":%s,"warehouse_id":%s,"items":[{"sku_id":%s,"quantity":1,"unit_price":"5.50"}]}' "$PARTNER_ID" "$WHID" "$SKUID")
req "创建第三单" 201 "$OUT/po3.json" -X POST "$BASE/api/purchase/orders/create/" "${C[@]}" -d "$BODY"
PO3=$(jget "$OUT/po3.json" "['id']")
req "删除草稿单" 204 "$OUT/d3.json" -X DELETE "$BASE/api/purchase/orders/$PO3/delete/" "${C[@]}"
req "已删单详情 404" 404 "$OUT/d3g.json" "${C[@]}" "$BASE/api/purchase/orders/$PO3/"

echo "== 18. [P2-2] 入参边界 =="
BODY=$(printf '{"partner_id":%s,"warehouse_id":%s,"items":[]}' "$PARTNER_ID" "$WHID")
req "空明细→400" 400 "$OUT/g_empty.json" -X POST "$BASE/api/purchase/orders/create/" "${C[@]}" -d "$BODY"
BODY=$(printf '{"partner_id":%s,"warehouse_id":%s,"items":[{"sku_id":%s,"quantity":1,"unit_price":"1.00"}]}' "$CUSTOMER_ID" "$WHID" "$SKUID")
req "客户当供应商→400" 400 "$OUT/g_cust.json" -X POST "$BASE/api/purchase/orders/create/" "${C[@]}" -d "$BODY"
grep -q "不是供应商" "$OUT/g_cust.json" && ok "供应商类型提示" "含「不是供应商」" || bad "供应商类型提示" "含「不是供应商」" "$(cat "$OUT/g_cust.json")"

echo "== 19. [P2-2] 清理核对 =="
cleanup_prefix
req "采购单已删除 404" 404 "$OUT/po_gone.json" "${C[@]}" "$BASE/api/purchase/orders/$POID/"

# ==================== P2-3 应付与付款 ====================
STAMP=$(date +%s)
echo "== 20. [P2-3] 夹具（供应商 + 税率商品） =="
BODY=$(printf '{"type":"supplier","name":"P2E2E-供应商-%s","credit_days":30}' "$STAMP")
req "创建供应商(账期30)" 201 "$OUT/partner.json" -X POST "$BASE/api/partners/create/" "${C[@]}" -d "$BODY"
PARTNER_ID=$(jget "$OUT/partner.json" "['id']")

req "税率表" 200 "$OUT/rates.json" "${C[@]}" "$BASE/api/finance/tax-rates/"
RATE_ID=$(jget "$OUT/rates.json" "['results'][0]['id']")
RATE_NAME=$(jget "$OUT/rates.json" "['results'][0]['name']")
ast_eq "税率表非空" "True" "$("$PY" -c "print(bool('$RATE_ID'))")"

BODY=$(printf '{"title":"P2E2E-采购商品-%s","summary":"e2e","content":"<p>e2e</p>","status":"published","material_type":"raw","has_specs":false,"price":"88.50","categories":[],"tags":[],"tax_rate":%s}' "$STAMP" "$RATE_ID")
req "创建商品(挂税率)" 201 "$OUT/product.json" -X POST "$BASE/api/products/create/" "${C[@]}" -d "$BODY"
PID=$(jget "$OUT/product.json" "['id']")
SKUID=$(jget "$OUT/product.json" "['skus'][0]['id']")
req "商品详情税率回显" 200 "$OUT/pd.json" "${C[@]}" "$BASE/api/products/$PID/"
ast_eq "tax_rate id" "$RATE_ID" "$(jget "$OUT/pd.json" "['tax_rate']")"
ast_eq "tax_rate_name 回显" "$RATE_NAME" "$(jget "$OUT/pd.json" "['tax_rate_name']")"
req "仓库列表" 200 "$OUT/wh.json" "${C[@]}" "$BASE/api/warehouse/list/"
WHID=$(jget "$OUT/wh.json" "['results'][0]['id']")

echo "== 21. [P2-3] 采购收货自动计提应付 =="
BODY=$(printf '{"partner_id":%s,"warehouse_id":%s,"items":[{"sku_id":%s,"quantity":5,"unit_price":"8.00"}]}' "$PARTNER_ID" "$WHID" "$SKUID")
req "创建采购单 5x8.00" 201 "$OUT/po.json" -X POST "$BASE/api/purchase/orders/create/" "${C[@]}" -d "$BODY"
POID=$(jget "$OUT/po.json" "['id']")
POCODE=$(jget "$OUT/po.json" "['code']")
ORDER_DATE=$(jget "$OUT/po.json" "['order_date']")
ITEM_ID=$(jget "$OUT/po.json" "['items'][0]['id']")
BODY=$(printf '{"items":[{"item_id":%s,"quantity":5}]}' "$ITEM_ID")
req "确认" 200 "$OUT/c.json" -X PUT "$BASE/api/purchase/orders/$POID/confirm/" "${C[@]}"
req "收货 5 件" 200 "$OUT/r.json" -X POST "$BASE/api/purchase/orders/$POID/receive/" "${C[@]}" -d "$BODY"
ast_eq "采购单 received" "received" "$(jget "$OUT/r.json" "['status']")"

echo "== 22. [P2-3] 应付列表与详情 =="
req "应付列表(partner)" 200 "$OUT/pl.json" "${C[@]}" "$BASE/api/finance/payables/?partner_id=$PARTNER_ID"
PAY_ID=$("$PY" -c "
import json
d = json.load(open('$OUT/pl.json'))
hit = [r for r in d['results'] if r['purchase_order'] == $POID]
print(hit[0]['id'] if hit else '')
")
[ -n "$PAY_ID" ] && ok "应付已计提" "$PAY_ID" || bad "应付已计提" "非空" "空"
PAY_CODE=$("$PY" -c "
import json
d = json.load(open('$OUT/pl.json'))
hit = [r for r in d['results'] if r['id'] == $PAY_ID]
print(hit[0]['code'] if hit else '')
")
echo "$PAY_CODE" | grep -Eq '^AP[0-9]{12}$' && ok "应付单号 AP+日期+4序" "$PAY_CODE" || bad "应付单号格式" "AP############" "$PAY_CODE"
AMT=$("$PY" -c "
import json
d = json.load(open('$OUT/pl.json'))
hit = [r for r in d['results'] if r['id'] == $PAY_ID]
print(hit[0]['amount'], hit[0]['status'], hit[0]['outstanding']) if hit else print('MISS')
")
ast_eq "金额/状态/未付" "40.00 unpaid 40.00" "$AMT"
DUE=$("$PY" -c "
import json
d = json.load(open('$OUT/pl.json'))
hit = [r for r in d['results'] if r['id'] == $PAY_ID]
print(hit[0]['due_date']) if hit else print('MISS')
")
EXPECT_DUE=$("$PY" -c "
from datetime import date, timedelta
y, m, dd = map(int, '$ORDER_DATE'.split('-'))
print((date(y, m, dd) + timedelta(days=30)).isoformat())
")
ast_eq "账期到期日 order_date+30" "$EXPECT_DUE" "$DUE"

req "按状态筛选" 200 "$OUT/pl_unpaid.json" "${C[@]}" "$BASE/api/finance/payables/?partner_id=$PARTNER_ID&status=unpaid"
ast_eq "unpaid 筛选 count=1" "1" "$(jget "$OUT/pl_unpaid.json" "['count']")"
req "单号搜索" 200 "$OUT/pl_q.json" "${C[@]}" "$BASE/api/finance/payables/?q=$PAY_CODE"
ast_eq "q 搜索 count=1" "1" "$(jget "$OUT/pl_q.json" "['count']")"
req "应付详情" 200 "$OUT/pd2.json" "${C[@]}" "$BASE/api/finance/payables/$PAY_ID/"
ast_eq "详情付款数 0" "0" "$("$PY" -c "import json;print(len(json.load(open('$OUT/pd2.json'))['payments']))")"
ast_eq "详情 purchase_code" "$POCODE" "$(jget "$OUT/pd2.json" "['purchase_code']")"

echo "== 23. [P2-3] 付款链路 =="
BODY='{"amount":"100.00","method":"bank"}'
req "超付→400" 400 "$OUT/over.json" -X POST "$BASE/api/finance/payables/$PAY_ID/pay/" "${C[@]}" -d "$BODY"
BODY='{"amount":"15.00","method":"bank","note":"P2E2E 首付"}'
req "部分付款 15.00" 201 "$OUT/pay1.json" -X POST "$BASE/api/finance/payables/$PAY_ID/pay/" "${C[@]}" -d "$BODY"
ast_eq "付款后状态 partial" "partial" "$(jget "$OUT/pay1.json" "['payable']['status']")"
ast_eq "付款后未付 25.00" "25.00" "$(jget "$OUT/pay1.json" "['payable']['outstanding']")"
ast_eq "已付 15.00" "15.00" "$(jget "$OUT/pay1.json" "['payable']['paid_amount']")"
req "应付付款列表" 200 "$OUT/pp.json" "${C[@]}" "$BASE/api/finance/payables/$PAY_ID/payments/"
ast_eq "付款条数 1" "1" "$(jget "$OUT/pp.json" "['count']")"
ast_eq "付款方式回显" "银行转账" "$(jget "$OUT/pp.json" "['results'][0]['method_display']")"
req "付款流水列表" 200 "$OUT/pml.json" "${C[@]}" "$BASE/api/finance/payments/?partner_id=$PARTNER_ID"
ast_eq "流水 count=1" "1" "$(jget "$OUT/pml.json" "['count']")"
BODY='{"amount":"25.00","method":"cash"}'
req "付清尾款 25.00" 201 "$OUT/pay2.json" -X POST "$BASE/api/finance/payables/$PAY_ID/pay/" "${C[@]}" -d "$BODY"
ast_eq "付清状态 paid" "paid" "$(jget "$OUT/pay2.json" "['payable']['status']")"
ast_eq "未付 0.00" "0.00" "$(jget "$OUT/pay2.json" "['payable']['outstanding']")"
BODY='{"amount":"1.00"}'
req "付清后再付→400" 400 "$OUT/pay3.json" -X POST "$BASE/api/finance/payables/$PAY_ID/pay/" "${C[@]}" -d "$BODY"

echo "== 24. [P2-3] 入参边界 =="
BODY='{"amount":"0.00"}'
req "付款 0→400" 400 "$OUT/zero.json" -X POST "$BASE/api/finance/payables/$PAY_ID/pay/" "${C[@]}" -d "$BODY"

echo "== 25. [P2-3] 清理核对 =="
cleanup_prefix
req "应付已删除 404" 404 "$OUT/gone.json" "${C[@]}" "$BASE/api/finance/payables/$PAY_ID/"

# ==================== P2-4 审批策略 ====================
echo "== 26. [P2-4] 审批策略 CRUD 与条件校验 =="
FIX=$(setup_flow); FLOWID=${FIX#FLOWID=}
ast_ne "审批流 id" "" "$FLOWID"

BODY=$(printf '{"name":"P2E2E-大额审批","doc_type":"purchase_order","condition":{"amount_gte":100},"flow":%s,"priority":10}' "$FLOWID")
req "创建策略" 201 "$OUT/policy_create.json" "${C[@]}" -X POST "$BASE/api/workflow/approval-policies/create/" -d "$BODY"
POLICYID=$(jget "$OUT/policy_create.json" "['id']")
ast_ne "策略 id" "" "$POLICYID"
ast_eq "单据类型回显" "采购单" "$(jget "$OUT/policy_create.json" "['doc_type_display']")"
ast_eq "审批流名称回显" "P2E2E-金额审批流" "$(jget "$OUT/policy_create.json" "['flow_name']")"
ast_eq "条件回显" "100" "$(jget "$OUT/policy_create.json" "['condition']['amount_gte']")"

BODY=$(printf '{"name":"P2E2E-非法条件","doc_type":"purchase_order","condition":{"foo":1},"flow":%s}' "$FLOWID")
req "非法条件键 400" 400 "$OUT/policy_bad.json" "${C[@]}" -X POST "$BASE/api/workflow/approval-policies/create/" -d "$BODY"
MSG=$(jpy "import json;print(json.load(open('$OUT/policy_bad.json'))['condition'][0])")
case "$MSG" in *"不支持的条件键"*) ok "非法条件提示" "$MSG";; *) bad "非法条件提示" "含「不支持的条件键」" "$MSG";; esac

BODY=$(printf '{"name":"P2E2E-非法值","doc_type":"purchase_order","condition":{"amount_gte":"abc"},"flow":%s}' "$FLOWID")
req "非数字条件值 400" 400 "$OUT/policy_bad2.json" "${C[@]}" -X POST "$BASE/api/workflow/approval-policies/create/" -d "$BODY"

req "策略列表" 200 "$OUT/policy_list.json" "${C[@]}" "$BASE/api/workflow/approval-policies/?doc_type=purchase_order"
HAS=$(jpy "import json;d=json.load(open('$OUT/policy_list.json'));print(any(r['id']==$POLICYID for r in d['results']))")
ast_eq "列表包含新策略" "True" "$HAS"
req "停用筛选" 200 "$OUT/policy_list2.json" "${C[@]}" "$BASE/api/workflow/approval-policies/?is_active=false"
ast_eq "停用筛选为空" "0" "$(jget "$OUT/policy_list2.json" "['count']")"

echo "== 27. [P2-4] 测试数据（供应商/商品） =="
BODY='{"name":"P2E2E-审批供应商","type":"supplier","credit_days":30}'
req "创建供应商" 201 "$OUT/partner.json" "${C[@]}" -X POST "$BASE/api/partners/create/" -d "$BODY"
PARTNERID=$(jget "$OUT/partner.json" "['id']")

STAMP=$(date +%s)
BODY=$(printf '{"title":"P2E2E-审批商品-%s","summary":"e2e","content":"<p>e2e</p>","status":"published","material_type":"finished","has_specs":false,"price":"10.00","categories":[],"tags":[],"min_order_quantity":1,"max_purchase_quantity":0}' "$STAMP")
req "创建商品" 201 "$OUT/product.json" "${C[@]}" -X POST "$BASE/api/products/create/" -d "$BODY"
PRODUCTID=$(jget "$OUT/product.json" "['id']")
req "商品详情取 SKU" 200 "$OUT/product_detail.json" "${C[@]}" "$BASE/api/products/$PRODUCTID/"
SKUID=$(jget "$OUT/product_detail.json" "['skus'][0]['id']")
ast_ne "SKU id" "" "$SKUID"

echo "== 28. [P2-4] 小额免审直通（200） =="
BODY=$(printf '{"partner_id":%s,"items":[{"sku_id":%s,"quantity":1,"unit_price":"59.99"}]}' "$PARTNERID" "$SKUID")
req "创建小额采购单" 201 "$OUT/po_small.json" "${C[@]}" -X POST "$BASE/api/purchase/orders/create/" -d "$BODY"
OID1=$(jget "$OUT/po_small.json" "['id']")
req "小额确认(免审)" 200 "$OUT/po_small_confirm.json" "${C[@]}" -X PUT "$BASE/api/purchase/orders/$OID1/confirm/"
ast_eq "小额直接 confirmed" "confirmed" "$(jget "$OUT/po_small_confirm.json" "['status']")"
ast_eq "小额无待审批" "None" "$(jget "$OUT/po_small_confirm.json" "['pending_approval']")"

echo "== 29. [P2-4] 大额发起审批（202） =="
BODY=$(printf '{"partner_id":%s,"items":[{"sku_id":%s,"quantity":1,"unit_price":"150.00"}]}' "$PARTNERID" "$SKUID")
req "创建大额采购单" 201 "$OUT/po_big.json" "${C[@]}" -X POST "$BASE/api/purchase/orders/create/" -d "$BODY"
OID2=$(jget "$OUT/po_big.json" "['id']")
req "大额确认(发起审批)" 202 "$OUT/po_big_confirm.json" "${C[@]}" -X PUT "$BASE/api/purchase/orders/$OID2/confirm/"
ast_eq "响应 approval_required" "True" "$(jget "$OUT/po_big_confirm.json" "['approval_required']")"
ast_eq "订单保持 draft" "draft" "$(jget "$OUT/po_big_confirm.json" "['order']['status']")"
APPRID=$(jget "$OUT/po_big_confirm.json" "['approval']['id']")
ast_ne "审批单 id" "" "$APPRID"
ast_eq "审批单 pending" "pending" "$(jget "$OUT/po_big_confirm.json" "['approval']['status']")"
ast_eq "当前节点" "主管审批" "$(jget "$OUT/po_big_confirm.json" "['approval']['current_node_name']")"
ast_eq "审批流名称" "P2E2E-金额审批流" "$(jget "$OUT/po_big_confirm.json" "['approval']['flow_name']")"

req "重复提交 400" 400 "$OUT/po_big_confirm2.json" "${C[@]}" -X PUT "$BASE/api/purchase/orders/$OID2/confirm/"
req "采购单日志" 200 "$OUT/po_big_logs.json" "${C[@]}" "$BASE/api/purchase/orders/$OID2/logs/"
HAS=$(jpy "import json;d=json.load(open('$OUT/po_big_logs.json'));print(any(r['action']=='approval_requested' for r in d['results']))")
ast_eq "日志含 approval_requested" "True" "$HAS"
req "采购单详情带待审批" 200 "$OUT/po_big_detail.json" "${C[@]}" "$BASE/api/purchase/orders/$OID2/"
ast_eq "详情 pending_approval.id" "$APPRID" "$(jget "$OUT/po_big_detail.json" "['pending_approval']['id']")"

echo "== 30. [P2-4] 审批单列表/详情/待办 =="
req "待审批列表" 200 "$OUT/appr_list.json" "${C[@]}" "$BASE/api/workflow/approvals/?status=pending&doc_type=purchase_order"
HAS=$(jpy "import json;d=json.load(open('$OUT/appr_list.json'));print(any(r['id']==$APPRID for r in d['results']))")
ast_eq "列表包含待审批" "True" "$HAS"
req "我的待办" 200 "$OUT/appr_mine.json" "${C[@]}" "$BASE/api/workflow/approvals/?mine=1"
HAS=$(jpy "import json;d=json.load(open('$OUT/appr_mine.json'));print(any(r['id']==$APPRID for r in d['results']))")
ast_eq "我的待办包含" "True" "$HAS"
req "审批单详情" 200 "$OUT/appr_detail.json" "${C[@]}" "$BASE/api/workflow/approvals/$APPRID/"
ast_eq "详情状态" "pending" "$(jget "$OUT/appr_detail.json" "['status']")"
ast_eq "分派给 admin" "admin" "$(jget "$OUT/appr_detail.json" "['assignments'][0]['assigned_to_name']")"
HAS=$(jpy "import json;d=json.load(open('$OUT/appr_detail.json'));print(any(r['action']=='assign' for r in d['logs']))")
ast_eq "日志含 assign" "True" "$HAS"

echo "== 31. [P2-4] 审批通过 → 回调确认 =="
BODY='{"comment":"同意采购"}'
req "审批通过" 200 "$OUT/appr_approve.json" "${C[@]}" -X POST "$BASE/api/workflow/approvals/$APPRID/approve/" -d "$BODY"
ast_eq "审批单 approved" "approved" "$(jget "$OUT/appr_approve.json" "['status']")"
HAS=$(jpy "import json;d=json.load(open('$OUT/appr_approve.json'));print(any(l['comment']=='同意采购' for l in d['logs']))")
ast_eq "审批意见留痕" "True" "$HAS"
req "通过后采购单详情" 200 "$OUT/po_big_after.json" "${C[@]}" "$BASE/api/purchase/orders/$OID2/"
ast_eq "订单已 confirmed" "confirmed" "$(jget "$OUT/po_big_after.json" "['status']")"
ast_eq "通过后无待审批" "None" "$(jget "$OUT/po_big_after.json" "['pending_approval']")"
req "重复审批 400" 400 "$OUT/appr_approve2.json" "${C[@]}" -X POST "$BASE/api/workflow/approvals/$APPRID/approve/" -d "$BODY"

echo "== 32. [P2-4] 驳回 → 重新提交复用 → 通过 =="
BODY=$(printf '{"partner_id":%s,"items":[{"sku_id":%s,"quantity":1,"unit_price":"150.00"}]}' "$PARTNERID" "$SKUID")
req "创建第三单" 201 "$OUT/po3.json" "${C[@]}" -X POST "$BASE/api/purchase/orders/create/" -d "$BODY"
OID3=$(jget "$OUT/po3.json" "['id']")
req "第三单确认(发起审批)" 202 "$OUT/po3_confirm.json" "${C[@]}" -X PUT "$BASE/api/purchase/orders/$OID3/confirm/"
APPRID3=$(jget "$OUT/po3_confirm.json" "['approval']['id']")
BODY='{"comment":"金额再谈"}'
req "审批驳回" 200 "$OUT/appr3_reject.json" "${C[@]}" -X POST "$BASE/api/workflow/approvals/$APPRID3/reject/" -d "$BODY"
ast_eq "审批单 rejected" "rejected" "$(jget "$OUT/appr3_reject.json" "['status']")"
req "驳回后订单详情" 200 "$OUT/po3_after.json" "${C[@]}" "$BASE/api/purchase/orders/$OID3/"
ast_eq "驳回后保持 draft" "draft" "$(jget "$OUT/po3_after.json" "['status']")"
req "第三单日志" 200 "$OUT/po3_logs.json" "${C[@]}" "$BASE/api/purchase/orders/$OID3/logs/"
HAS=$(jpy "import json;d=json.load(open('$OUT/po3_logs.json'));print(any(r['action']=='approval_rejected' for r in d['results']))")
ast_eq "日志含 approval_rejected" "True" "$HAS"
req "第三单重新提交" 202 "$OUT/po3_confirm2.json" "${C[@]}" -X PUT "$BASE/api/purchase/orders/$OID3/confirm/"
ast_eq "复用同一审批记录" "$APPRID3" "$(jget "$OUT/po3_confirm2.json" "['approval']['id']")"
req "第三单审批通过" 200 "$OUT/appr3_approve.json" "${C[@]}" -X POST "$BASE/api/workflow/approvals/$APPRID3/approve/" -d "$BODY"
ast_eq "审批单 approved" "approved" "$(jget "$OUT/appr3_approve.json" "['status']")"
req "第三单最终详情" 200 "$OUT/po3_final.json" "${C[@]}" "$BASE/api/purchase/orders/$OID3/"
ast_eq "订单 confirmed" "confirmed" "$(jget "$OUT/po3_final.json" "['status']")"

echo "== 33. [P2-4] 取消连带终止 / 删除清理 =="
BODY=$(printf '{"partner_id":%s,"items":[{"sku_id":%s,"quantity":1,"unit_price":"150.00"}]}' "$PARTNERID" "$SKUID")
req "创建第四单" 201 "$OUT/po4.json" "${C[@]}" -X POST "$BASE/api/purchase/orders/create/" -d "$BODY"
OID4=$(jget "$OUT/po4.json" "['id']")
req "第四单确认(发起审批)" 202 "$OUT/po4_confirm.json" "${C[@]}" -X PUT "$BASE/api/purchase/orders/$OID4/confirm/"
APPRID4=$(jget "$OUT/po4_confirm.json" "['approval']['id']")
BODY='{"reason":"不再需要"}'
req "取消第四单" 200 "$OUT/po4_cancel.json" "${C[@]}" -X PUT "$BASE/api/purchase/orders/$OID4/cancel/" -d "$BODY"
ast_eq "订单 cancelled" "cancelled" "$(jget "$OUT/po4_cancel.json" "['status']")"
req "第四单审批单详情" 200 "$OUT/appr4_detail.json" "${C[@]}" "$BASE/api/workflow/approvals/$APPRID4/"
ast_eq "审批随取消终止" "cancelled" "$(jget "$OUT/appr4_detail.json" "['status']")"

BODY=$(printf '{"partner_id":%s,"items":[{"sku_id":%s,"quantity":1,"unit_price":"150.00"}]}' "$PARTNERID" "$SKUID")
req "创建第五单" 201 "$OUT/po5.json" "${C[@]}" -X POST "$BASE/api/purchase/orders/create/" -d "$BODY"
OID5=$(jget "$OUT/po5.json" "['id']")
req "第五单确认(发起审批)" 202 "$OUT/po5_confirm.json" "${C[@]}" -X PUT "$BASE/api/purchase/orders/$OID5/confirm/"
APPRID5=$(jget "$OUT/po5_confirm.json" "['approval']['id']")
req "删除第五单(草稿)" 204 "$OUT/po5_delete.json" "${C[@]}" -X DELETE "$BASE/api/purchase/orders/$OID5/delete/"
req "第五单审批记录已清理" 404 "$OUT/appr5_detail.json" "${C[@]}" "$BASE/api/workflow/approvals/$APPRID5/"

echo "== 34. [P2-4] 守卫 =="
req "匿名访问审批列表 401" 401 "$OUT/anon.json" -H "$H" "$BASE/api/workflow/approvals/"
req "匿名访问策略列表 401" 401 "$OUT/anon2.json" -H "$H" "$BASE/api/workflow/approval-policies/"

echo "== 35. [P2-4] 策略更新与删除 =="
BODY='{"priority":20,"is_active":false}'
req "更新策略" 200 "$OUT/policy_update.json" "${C[@]}" -X PUT "$BASE/api/workflow/approval-policies/$POLICYID/update/" -d "$BODY"
ast_eq "优先级更新" "20" "$(jget "$OUT/policy_update.json" "['priority']")"
ast_eq "停用生效" "False" "$(jget "$OUT/policy_update.json" "['is_active']")"
req "删除策略" 204 "$OUT/policy_delete.json" "${C[@]}" -X DELETE "$BASE/api/workflow/approval-policies/$POLICYID/delete/"
req "删除后 404" 404 "$OUT/policy_gone.json" "${C[@]}" "$BASE/api/workflow/approval-policies/$POLICYID/"
cleanup_prefix

# ==================== P2-5 采购前端与菜单种子 ====================
echo "== 36. [P2-5] 菜单种子下发（D13：采购/工作流目录结构与权限键） =="
req "我的菜单树" 200 "$OUT/menu.json" "${C[@]}" "$BASE/api/roles/menus/mine/"
ast_eq "菜单含 /partners" "YES" "$(mcheck route /partners)"
ast_eq "菜单含 /purchase/orders" "YES" "$(mcheck route /purchase/orders)"
ast_eq "菜单含 /payables" "YES" "$(mcheck route /payables)"
ast_eq "菜单含 /workflow/approvals" "YES" "$(mcheck route /workflow/approvals)"
ast_eq "菜单含 /workflow/policies" "YES" "$(mcheck route /workflow/policies)"
ast_eq "会计初始化按种子隐藏" "NO" "$(mcheck route /finance/accounting)"
ast_eq "采购管理目录含 供应商/采购单" "YES" "$(mcheck dirchild 采购管理 /partners /purchase/orders)"
ast_eq "工作流目录含 审批中心/审批策略" "YES" "$(mcheck dirchild 工作流 /workflow/approvals /workflow/policies)"
ast_eq "采购管理排序 10" "10" "$(mcheck sort 采购管理)"
ast_eq "工作流排序 40（系统设置内）" "40" "$(mcheck sort 工作流)"
ast_eq "权限键 采购/应付/审批/供应商" "YES" "$(mcheck keys purchase:order:view purchase:order:create purchase:order:confirm purchase:order:receive purchase:order:cancel purchase:order:delete purchase:order:update finance:payable:view finance:payable:pay partners:partner:view partners:partner:create partners:partner:update partners:partner:delete workflow:approval:view workflow:approval:approve workflow:approval:reject workflow:policy:view workflow:policy:create workflow:policy:update workflow:policy:delete)"

STAMP=$(date +%s)
echo "== 37. [P2-5] 夹具（供应商/商品/用户） =="
BODY=$(printf '{"type":"supplier","name":"P2E2E-供应商-%s","contact_person":"王五"}' "$STAMP")
req "创建供应商" 201 "$OUT/partner.json" -X POST "$BASE/api/partners/create/" "${C[@]}" -d "$BODY"
PARTNER_ID=$(jget "$OUT/partner.json" "['id']")
PCODE=$(jget "$OUT/partner.json" "['code']")
echo "$PCODE" | grep -Eq '^BP[0-9]{6}$' && ok "供应商编码 BP######" "$PCODE" || bad "供应商编码" "BP######" "$PCODE"
BODY=$(printf '{"title":"P2E2E-前端采购商品-%s","summary":"e2e","content":"<p>e2e</p>","status":"published","material_type":"raw","has_specs":false,"price":"88.50","categories":[],"tags":[]}' "$STAMP")
req "创建商品" 201 "$OUT/product.json" -X POST "$BASE/api/products/create/" "${C[@]}" -d "$BODY"
SKUID=$(jget "$OUT/product.json" "['skus'][0]['id']")
ast_ne "默认 SKU 生成" "" "$SKUID"
req "仓库列表" 200 "$OUT/wh.json" "${C[@]}" "$BASE/api/warehouse/list/"
WHID=$(jget "$OUT/wh.json" "['results'][0]['id']")
USERID=$("$PY" "$BACK_DIR/manage.py" shell -c "
from django.contrib.auth import get_user_model
print(get_user_model().objects.get(username='admin').id)
" 2>&1 | tail -1)
ast_ne "admin 用户 id" "" "$USERID"

echo "== 38. [P2-5] 供应商页面 API：详情/更新/搜索 =="
req "供应商详情" 200 "$OUT/pd.json" "${C[@]}" "$BASE/api/partners/$PARTNER_ID/"
BODY='{"contact_person":"赵六","credit_days":45}'
req "更新供应商(partial)" 200 "$OUT/pu.json" -X PUT "$BASE/api/partners/$PARTNER_ID/update/" "${C[@]}" -d "$BODY"
ast_eq "联系人回显" "赵六" "$(jget "$OUT/pu.json" "['contact_person']")"
ast_eq "账期回显 45" "45" "$(jget "$OUT/pu.json" "['credit_days']")"
req "按名称搜索" 200 "$OUT/pl.json" "${C[@]}" "$BASE/api/partners/?type=supplier&q=P2E2E-"
ast_eq "搜索结果含本单" "True" "$(jpy "import json;d=json.load(open('$OUT/pl.json'));print(any(r['id']==$PARTNER_ID for r in d['results']))")"

echo "== 39. [P2-5] 审批流端点（新增）：创建/校验/更新/筛选 =="
BODY=$(printf '{"name":"P2E2E-前端审批流-%s","description":"e2e","is_active":true,"nodes":[{"name":"条件门","node_type":"conditional","condition_rules":{"amount_gte":10}},{"name":"管理员审批","node_type":"user","user_id":%s,"comments_required":true}]}' "$STAMP" "$USERID")
req "创建审批流(2节点)" 201 "$OUT/flow.json" -X POST "$BASE/api/workflow/flows/create/" "${C[@]}" -d "$BODY"
FLOWID=$(jget "$OUT/flow.json" "['id']")
ast_ne "审批流 id" "" "$FLOWID"
ast_eq "节点数 2" "2" "$(jget "$OUT/flow.json" "['node_count']")"
ast_eq "节点1类型回显" "条件判断" "$(jget "$OUT/flow.json" "['nodes'][0]['node_type_display']")"
ast_eq "节点2用户回显" "admin" "$(jget "$OUT/flow.json" "['nodes'][1]['user_name']")"
BODY='{"name":"P2E2E-非法条件","nodes":[{"name":"门","node_type":"conditional","condition_rules":{"amount_gte":1,"bogus_key":1}}]}'
req "条件键非法→400" 400 "$OUT/f_bad.json" -X POST "$BASE/api/workflow/flows/create/" "${C[@]}" -d "$BODY"
BODY='{"name":"P2E2E-缺用户","nodes":[{"name":"审批","node_type":"user"}]}'
req "用户节点缺 user_id→400" 400 "$OUT/f_bad2.json" -X POST "$BASE/api/workflow/flows/create/" "${C[@]}" -d "$BODY"
BODY=$(printf '{"name":"P2E2E-前端审批流改-%s","description":"e2e改","is_active":true,"nodes":[{"name":"管理员审批","node_type":"user","user_id":%s,"timeout_days":3}]}' "$STAMP" "$USERID")
req "更新审批流(节点整体替换)" 200 "$OUT/f_upd.json" -X PUT "$BASE/api/workflow/flows/$FLOWID/update/" "${C[@]}" -d "$BODY"
ast_eq "替换后节点数 1" "1" "$(jget "$OUT/f_upd.json" "['node_count']")"
ast_eq "替换后超时 3" "3" "$(jget "$OUT/f_upd.json" "['nodes'][0]['timeout_days']")"
ast_eq "名称已改" 1 "$(jpy "import json;d=json.load(open('$OUT/f_upd.json'));print(1 if d['name'].endswith('-'+'$STAMP') else 0)")"
req "审批流列表" 200 "$OUT/fl.json" "${C[@]}" "$BASE/api/workflow/flows/"
ast_eq "列表含本流" "True" "$(jpy "import json;d=json.load(open('$OUT/fl.json'));print(any(r['id']==$FLOWID for r in d['results']))")"
req "停用筛选不含本流" 200 "$OUT/fl2.json" "${C[@]}" "$BASE/api/workflow/flows/?is_active=false"
ast_eq "停用筛选为空" "False" "$(jpy "import json;d=json.load(open('$OUT/fl2.json'));print(any(r['id']==$FLOWID for r in d['results']))")"
BODY=$(printf '{"name":"P2E2E-前端策略-%s","doc_type":"purchase_order","condition":{"amount_gte":100},"flow":%s,"priority":10}' "$STAMP" "$FLOWID")
req "创建策略绑定审批流" 201 "$OUT/policy.json" -X POST "$BASE/api/workflow/approval-policies/create/" "${C[@]}" -d "$BODY"
POLICYID=$(jget "$OUT/policy.json" "['id']")

echo "== 40. [P2-5] 小额免审链路（22.00 < 100）：确认直通→收货→应付→付款 =="
BODY=$(printf '{"partner_id":%s,"warehouse_id":%s,"note":"P2E2E-小额","items":[{"sku_id":%s,"quantity":4,"unit_price":"5.50"}]}' "$PARTNER_ID" "$WHID" "$SKUID")
req "创建采购单A" 201 "$OUT/poA.json" -X POST "$BASE/api/purchase/orders/create/" "${C[@]}" -d "$BODY"
POA=$(jget "$OUT/poA.json" "['id']")
req "确认A(免审直通)" 200 "$OUT/cA.json" -X PUT "$BASE/api/purchase/orders/$POA/confirm/" "${C[@]}"
ast_eq "A 状态 confirmed" "confirmed" "$(jget "$OUT/cA.json" "['status']")"
ast_eq "A 无待审批" "None" "$(jget "$OUT/cA.json" "['pending_approval']")"
ITEM_A=$(jget "$OUT/poA.json" "['items'][0]['id']")
BODY=$(printf '{"items":[{"item_id":%s,"quantity":4}]}' "$ITEM_A")
req "A 收货 4 件" 200 "$OUT/rA.json" -X POST "$BASE/api/purchase/orders/$POA/receive/" "${C[@]}" -d "$BODY"
ast_eq "A 状态 received" "received" "$(jget "$OUT/rA.json" "['status']")"
req "A 应付列表" 200 "$OUT/payA.json" "${C[@]}" "$BASE/api/finance/payables/?partner_id=$PARTNER_ID"
PAYA=$(jpy "import json;d=json.load(open('$OUT/payA.json'));print(d['results'][0]['id'])")
ast_eq "A 应付 22.00" "22.00" "$(jget "$OUT/payA.json" "['results'][0]['outstanding']")"
BODY='{"amount":"22.00","method":"bank","note":"P2E2E 付清"}'
req "A 付款 22.00" 201 "$OUT/payA1.json" -X POST "$BASE/api/finance/payables/$PAYA/pay/" "${C[@]}" -d "$BODY"
ast_eq "A 应付 status paid" "paid" "$(jget "$OUT/payA1.json" "['payable']['status']")"
ast_eq "A 未付 0.00" "0.00" "$(jget "$OUT/payA1.json" "['payable']['outstanding']")"
req "A 付清后再付→400" 400 "$OUT/payA2.json" -X POST "$BASE/api/finance/payables/$PAYA/pay/" "${C[@]}" -d "$BODY"

echo "== 41. [P2-5] 大额审批链路（132.00 ≥ 100）：202→节点改动守卫→通过回调→收货→部分付款 =="
BODY=$(printf '{"partner_id":%s,"warehouse_id":%s,"note":"P2E2E-大额","items":[{"sku_id":%s,"quantity":24,"unit_price":"5.50"}]}' "$PARTNER_ID" "$WHID" "$SKUID")
req "创建采购单B" 201 "$OUT/poB.json" -X POST "$BASE/api/purchase/orders/create/" "${C[@]}" -d "$BODY"
POB=$(jget "$OUT/poB.json" "['id']")
req "确认B(发起审批 202)" 202 "$OUT/cB.json" -X PUT "$BASE/api/purchase/orders/$POB/confirm/" "${C[@]}"
ast_eq "B approval_required" "True" "$(jget "$OUT/cB.json" "['approval_required']")"
APPRID=$(jget "$OUT/cB.json" "['approval']['id']")
ast_eq "审批单 pending" "pending" "$(jget "$OUT/cB.json" "['approval']['status']")"
ast_eq "当前节点" "管理员审批" "$(jget "$OUT/cB.json" "['approval']['current_node_name']")"
req "B 保持草稿" 200 "$OUT/poB_d.json" "${C[@]}" "$BASE/api/purchase/orders/$POB/"
ast_eq "B 状态 draft" "draft" "$(jget "$OUT/poB_d.json" "['status']")"
echo "$(jget "$OUT/poB_d.json" "['pending_approval']['id']")" | grep -q "$APPRID" && ok "B 详情带 pending_approval" "$APPRID" || bad "B pending_approval" "$APPRID" "$(jget "$OUT/poB_d.json" "['pending_approval']")"
BODY=$(printf '{"name":"P2E2E-前端审批流改-%s","nodes":[{"name":"改节点","node_type":"user","user_id":%s}]}' "$STAMP" "$USERID")
req "pending 时改节点→400" 400 "$OUT/f_locked.json" -X PUT "$BASE/api/workflow/flows/$FLOWID/update/" "${C[@]}" -d "$BODY"
req "待我处理列表" 200 "$OUT/mine.json" "${C[@]}" "$BASE/api/workflow/approvals/?mine=1"
ast_eq "待办含本审批单" "True" "$(jpy "import json;d=json.load(open('$OUT/mine.json'));print(any(r['id']==$APPRID for r in d['results']))")"
BODY='{"comment":"P2E2E 同意"}'
req "审批通过" 200 "$OUT/appr.json" -X POST "$BASE/api/workflow/approvals/$APPRID/approve/" "${C[@]}" -d "$BODY"
ast_eq "审批单 approved" "approved" "$(jget "$OUT/appr.json" "['status']")"
req "B 回调后确认" 200 "$OUT/poB_d2.json" "${C[@]}" "$BASE/api/purchase/orders/$POB/"
ast_eq "B 状态 confirmed" "confirmed" "$(jget "$OUT/poB_d2.json" "['status']")"
ast_eq "B 无待审批" "None" "$(jget "$OUT/poB_d2.json" "['pending_approval']")"
ITEM_B=$(jget "$OUT/poB.json" "['items'][0]['id']")
BODY=$(printf '{"items":[{"item_id":%s,"quantity":24}]}' "$ITEM_B")
req "B 收货 24 件" 200 "$OUT/rB.json" -X POST "$BASE/api/purchase/orders/$POB/receive/" "${C[@]}" -d "$BODY"
req "B 应付列表" 200 "$OUT/payB.json" "${C[@]}" "$BASE/api/finance/payables/?partner_id=$PARTNER_ID&status=unpaid"
PAYB=$(jpy "import json;d=json.load(open('$OUT/payB.json'));print([r['id'] for r in d['results'] if str(r['purchase_code'])=='$(jget "$OUT/poB.json" "['code']")'][0])")
ast_eq "B 应付 132.00" "132.00" "$(jget "$OUT/payB.json" "['results'][0]['outstanding']")"
BODY='{"amount":"32.00","method":"cash"}'
req "B 部分付款 32.00" 201 "$OUT/payB1.json" -X POST "$BASE/api/finance/payables/$PAYB/pay/" "${C[@]}" -d "$BODY"
ast_eq "B 应付 partial" "partial" "$(jget "$OUT/payB1.json" "['payable']['status']")"
ast_eq "B 未付 100.00" "100.00" "$(jget "$OUT/payB1.json" "['payable']['outstanding']")"
req "B 付款流水" 200 "$OUT/pmts.json" "${C[@]}" "$BASE/api/finance/payables/$PAYB/payments/"
ast_eq "B 流水 1 条" "1" "$(jget "$OUT/pmts.json" "['count']")"

echo "== 42. [P2-5] 删除守卫 =="
req "流被策略引用→400" 400 "$OUT/f_del1.json" "${C[@]}" -X DELETE "$BASE/api/workflow/flows/$FLOWID/delete/"
req "删除策略" 204 "$OUT/policy_del.json" "${C[@]}" -X DELETE "$BASE/api/workflow/approval-policies/$POLICYID/delete/"
req "流有审批记录→400" 400 "$OUT/f_del2.json" "${C[@]}" -X DELETE "$BASE/api/workflow/flows/$FLOWID/delete/"
req "供应商被引用→400" 400 "$OUT/p_del.json" "${C[@]}" -X DELETE "$BASE/api/partners/$PARTNER_ID/delete/"

echo "== 43. [P2-5] 权限负例 =="
req "匿名访问审批流 401" 401 "$OUT/anon.json" -H "$H" "$BASE/api/workflow/flows/"

echo "== 44. 终清理 =="
cleanup_prefix

echo
echo "========================================"
echo "Phase 2 E2E 结果：PASS=$PASS FAIL=$FAIL"
echo "========================================"
[ "$FAIL" -eq 0 ]
