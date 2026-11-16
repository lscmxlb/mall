#!/bin/bash
# M4-2 项目 + 工时费用验收 E2E：项目/阶段/计划行 / 领料出库与成本归集 / 工时费用转应付 / 冲销 / 项目完成
#
# 覆盖 11 组场景（登录/CSRF 仅计一次）：
#   0  预清理（M4E2E- 前缀）+ 取号序列快照
#   1  登录租户 #1 与 CSRF
#   2  菜单下发：四条项目路由与 project:* 权限键
#   3  夹具（shell）：项目物料 SKU + 期初库存 20@5 + 年度期间
#   4  项目：PJ 取号 / 编辑 / 启动 / 第二个项目
#   5  费用类型：创建 / 重复编码 400 / 编辑 / 列表
#   6  阶段 / 任务 / 计划行：新增、重复阶段 400、删除计划行
#   7  领料：PJI 取号 → 完成出库（20→17，成本 15）→ 自动过账；库存不足 400 回滚
#   8  工时费用：TE 取号（4h+2h 显式 50 → 450）→ 完成生成 AP 应付 → 归集成本
#   9  冲销：领料冲销回补库存 + 红字分录；未付工时冲销删除应付
#   10 项目守卫与完成：未完成单据阻止完成 / 取消；完成后禁止再领料
#   11 终清理残留 0 + 取号序列还原
#
# 用法（密码只从环境变量读取，不写入仓库）：
#   export T1_PWD=...
#   bash back/docs/test/m4_project_e2e.sh
#
# 前置：后端运行于 127.0.0.1:8020（BASE 可覆盖），与 manage.py 同库。
# 隔离：建议使用临时实例（不触碰本机 8020 开发库/进程）：
#   cp back/db.sqlite3 /tmp/m4_project_e2e.sqlite3
#   SQLITE_DB_NAME=/tmp/m4_project_e2e.sqlite3 PYTEST_VERSION=1 \
#     back/.venv/bin/python back/manage.py runserver 127.0.0.1:8121
#   export SQLITE_DB_NAME=/tmp/m4_project_e2e.sqlite3 PYTEST_VERSION=1
#   BASE=http://127.0.0.1:8121 bash back/docs/test/m4_project_e2e.sh
#   使用 “M4E2E-” 前缀自建自清，中途失败可重跑。
# 兼容：macOS 自带 bash 3.2——请求体先写入变量，命令替换内不嵌套转义引号。

set -u

BASE=${BASE:-http://127.0.0.1:8020}
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
BACK_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
PY="$BACK_DIR/.venv/bin/python"
OUT=${OUT:-/tmp/m4_project_e2e_out}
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
from finance.models import Payable
from partners.models import BusinessPartner
from products.models import Product, Sku
from project.models import ExpenseType, Project, ProjectIssue, TimeExpense
from warehouse.models import Cost, StockMovement, WarehouseGoods

P = 'M4E2E-'
product_ids = list(Product.objects.filter(title__startswith=P).values_list('id', flat=True))
sku_ids = list(Sku.objects.filter(product_id__in=product_ids).values_list('id', flat=True))
project_ids = list(Project.objects.filter(name__startswith=P).values_list('id', flat=True))
issue_ids = list(
    ProjectIssue.objects.filter(project_id__in=project_ids).values_list('id', flat=True)
)
te_ids = list(
    TimeExpense.objects.filter(project_id__in=project_ids).values_list('id', flat=True)
)
payable_ids = list(
    TimeExpense.objects.filter(pk__in=te_ids)
    .exclude(payable_id=None).values_list('payable_id', flat=True)
)

Fact.objects.filter(doc_type='project_issue', doc_id__in=issue_ids).delete()
Fact.objects.filter(doc_type='time_expense', doc_id__in=te_ids).delete()
Payable.objects.filter(pk__in=payable_ids).delete()
TimeExpense.objects.filter(pk__in=te_ids).delete()
ProjectIssue.objects.filter(pk__in=issue_ids).delete()
Project.objects.filter(pk__in=project_ids).delete()
ExpenseType.objects.filter(code__startswith='M4E2E-').delete()
StockMovement.objects.filter(sku_id__in=sku_ids).delete()
Cost.objects.filter(sku_id__in=sku_ids).delete()
WarehouseGoods.objects.filter(sku_id__in=sku_ids).delete()
Sku.objects.filter(id__in=sku_ids).delete()
Product.objects.filter(id__in=product_ids).delete()
# 工时费用员工往来：仅清理无任何应付引用的
for partner in BusinessPartner.objects.filter(note__startswith='项目工时费用往来（'):
    if not partner.payables.exists():
        partner.delete()
print('CLEANED products=%d projects=%d issues=%d time_expenses=%d payables=%d' % (
    len(product_ids), len(project_ids), len(issue_ids), len(te_ids), len(payable_ids)))
PYEOF
)"
}

seq_capture(){
  "$PY" "$BACK_DIR/manage.py" shell -c "
import json
from core.models import NumberRule
biz = ['project', 'project_issue', 'time_expense', 'payable']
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
USER_ID=$(jget "$OUT/me.json" "['id']")

echo "== 2. 菜单与权限键 =="
req "我的菜单树" 200 "$OUT/menu.json" "${C[@]}" "$BASE/api/roles/menus/mine/"
ast_eq "菜单路由 /project/projects" "YES" "$(mcheck route /project/projects)"
ast_eq "菜单路由 /project/issues" "YES" "$(mcheck route /project/issues)"
ast_eq "菜单路由 /project/time-expenses" "YES" "$(mcheck route /project/time-expenses)"
ast_eq "菜单路由 /project/expense-types" "YES" "$(mcheck route /project/expense-types)"
ast_eq "项目权限键" "YES" "$(mcheck keys project:project:view project:project:create project:project:update project:project:delete project:project:status project:issue:view project:issue:create project:issue:update project:issue:delete project:issue:status project:timeexpense:view project:timeexpense:create project:timeexpense:update project:timeexpense:delete project:timeexpense:status project:expensetype:view project:expensetype:manage)"

echo "== 3. 夹具（物料 SKU / 期初库存 / 期间） =="
FIX=$("$PY" "$BACK_DIR/manage.py" shell -c "
from decimal import Decimal
from accounting.services import ensure_year_periods
from products.models import Product, Sku
from warehouse.models import Warehouse
from warehouse.services import record_movement
from django.utils import timezone

P = 'M4E2E-'
mat_p = Product.objects.create(title=P + '项目物料', material_type='raw')
mat = Sku.objects.create(product=mat_p, price=Decimal('10'), cost=Decimal('5'))
wh = Warehouse.objects.filter(is_active=True).order_by('-is_default', 'id').first()
record_movement(sku=mat, warehouse=wh, biz_type='opening', quantity=20,
                unit_cost=Decimal('5'), remark='M4E2E 项目备料')
ensure_year_periods(timezone.localdate().year)
print('FIXTURE SKU=%d W=%d' % (mat.id, wh.id))
" 2>&1 | grep FIXTURE | tail -1)
echo "  $FIX"
SKU=$(echo "$FIX" | sed -n 's/.*FIXTURE SKU=\([0-9]*\).*/\1/p')
WID=$(echo "$FIX" | sed -n 's/.* W=\([0-9]*\).*/\1/p')
if [ -n "$SKU" ] && [ -n "$WID" ]; then
  ok "夹具就绪" "SKU=$SKU W=$WID"
else
  bad "夹具" "sku/warehouse" "$FIX"
fi

TODAY=$(date +%Y-%m-%d)

echo "== 4. 项目创建 / 编辑 / 启动 =="
BODY=$(printf '{"name":"%s项目","project_type":"fixed_price","contract_amount":1000,"start_date":"%s","note":"M4E2E 主项目"}' "M4E2E-" "$TODAY")
req "创建项目" 201 "$OUT/project.json" -X POST "$BASE/api/project/projects/create/" "${C[@]}" -d "$BODY"
PID=$(jget "$OUT/project.json" "['id']")
ast_eq "PJ 编码前缀" "PJ" "$(jget "$OUT/project.json" "['code'][:2]")"
ast_eq "项目草稿" "draft" "$(jget "$OUT/project.json" "['status']")"
BODY=$(printf '{"name":"%s主项目","contract_amount":1000}' "M4E2E-")
req "编辑项目" 200 "$OUT/project_upd.json" -X PUT "$BASE/api/project/projects/$PID/update/" "${C[@]}" -d "$BODY"
ast_eq "编辑后名称" "M4E2E-主项目" "$(jget "$OUT/project_upd.json" "['name']")"
req "启动项目" 200 "$OUT/project_act.json" -X POST "$BASE/api/project/projects/$PID/activate/" "${C[@]}"
ast_eq "项目进行中" "active" "$(jget "$OUT/project_act.json" "['status']")"
BODY=$(printf '{"name":"%s守卫项目","project_type":"internal","contract_amount":0,"start_date":"%s"}' "M4E2E-" "$TODAY")
req "创建守卫项目" 201 "$OUT/project2.json" -X POST "$BASE/api/project/projects/create/" "${C[@]}" -d "$BODY"
PID2=$(jget "$OUT/project2.json" "['id']")
req "守卫项目启动" 200 "$OUT/project2_act.json" -X POST "$BASE/api/project/projects/$PID2/activate/" "${C[@]}"
req "项目列表" 200 "$OUT/project_list.json" "${C[@]}" "$BASE/api/project/projects/?q=M4E2E"
ast_eq "列表含本单" "True" "$(jexp "$OUT/project_list.json" "str($PID) in [str(r['id']) for r in d['results']]")"

echo "== 5. 费用类型 =="
BODY='{"code":"M4E2E-LABOR","name":"M4E2E 人工","unit":"hour","default_rate":100,"is_billable":true}'
req "创建费用类型" 201 "$OUT/etype.json" -X POST "$BASE/api/project/expense-types/create/" "${C[@]}" -d "$BODY"
ETID=$(jget "$OUT/etype.json" "['id']")
req "重复编码 400" 400 "$OUT/etype_dup.json" -X POST "$BASE/api/project/expense-types/create/" "${C[@]}" -d "$BODY"
ast_has "重复提示" "已存在" "$(jget "$OUT/etype_dup.json" "['error']")"
BODY='{"name":"M4E2E 人工费","default_rate":100}'
req "编辑费用类型" 200 "$OUT/etype_upd.json" -X PUT "$BASE/api/project/expense-types/$ETID/update/" "${C[@]}" -d "$BODY"
ast_eq "编辑后名称" "M4E2E 人工费" "$(jget "$OUT/etype_upd.json" "['name']")"
req "费用类型列表" 200 "$OUT/etype_list.json" "${C[@]}" "$BASE/api/project/expense-types/?q=M4E2E"

echo "== 6. 阶段 / 任务 / 计划行 =="
BODY='{"name":"M4E2E 实施阶段","sequence":10,"planned_start":"'"$TODAY"'"}'
req "新增阶段" 201 "$OUT/phase.json" -X POST "$BASE/api/project/projects/$PID/phases/" "${C[@]}" -d "$BODY"
PHID=$(jget "$OUT/phase.json" "['id']")
req "重复阶段 400" 400 "$OUT/phase_dup.json" -X POST "$BASE/api/project/projects/$PID/phases/" "${C[@]}" -d "$BODY"
BODY=$(printf '{"name":"M4E2E 安装任务","sequence":10,"assignee_id":%s,"planned_hours":8}' "$USER_ID")
req "新增任务" 201 "$OUT/task.json" -X POST "$BASE/api/project/phases/$PHID/tasks/" "${C[@]}" -d "$BODY"
TASKID=$(jget "$OUT/task.json" "['id']")
ast_eq "任务负责人" "$USER_ID" "$(jget "$OUT/task.json" "['assignee']")"
BODY='{"name":"M4E2E 预算行","line_type":"budget","quantity":1,"planned_amount":10000}'
req "新增计划行" 201 "$OUT/line.json" -X POST "$BASE/api/project/projects/$PID/lines/" "${C[@]}" -d "$BODY"
LINEID=$(jget "$OUT/line.json" "['id']")
req "项目详情" 200 "$OUT/project_detail.json" "${C[@]}" "$BASE/api/project/projects/$PID/"
ast_eq "阶段 1 / 任务 1 / 计划行 1" "1 1 1" "$(jexp "$OUT/project_detail.json" "len(d['phases']), len(d['phases'][0]['tasks']), len(d['lines'])")"
req "删除计划行" 200 "$OUT/line_del.json" -X DELETE "$BASE/api/project/lines/$LINEID/delete/" "${C[@]}"

echo "== 7. 领料出库与成本归集 =="
BODY=$(printf '{"project_id":%s,"warehouse_id":%s,"doc_date":"%s","phase_id":%s,"description":"M4E2E 领料","lines":[{"sku_id":%s,"quantity":3}]}' "$PID" "$WID" "$TODAY" "$PHID" "$SKU")
req "创建领料单" 201 "$OUT/issue.json" -X POST "$BASE/api/project/issues/create/" "${C[@]}" -d "$BODY"
ISSUEID=$(jget "$OUT/issue.json" "['id']")
ast_eq "PJI 单号前缀" "PJI" "$(jget "$OUT/issue.json" "['doc_no'][:3]")"
ast_eq "领料草稿" "DR" "$(jget "$OUT/issue.json" "['doc_status']")"
req "完成领料" 200 "$OUT/issue_done.json" -X POST "$BASE/api/project/issues/$ISSUEID/complete/" "${C[@]}"
ast_eq "领料已完成" "CO" "$(jget "$OUT/issue_done.json" "['doc_status']")"
ast_eq "领料自动过账" "Y" "$(jget "$OUT/issue_done.json" "['posted']")"
ast_eq "领料成本 15" "15.00" "$(jget "$OUT/issue_done.json" "['total_cost']")"
STOCK=$("$PY" "$BACK_DIR/manage.py" shell -c "
from warehouse.models import StockMovement, WarehouseGoods
g = WarehouseGoods.objects.filter(sku_id=$SKU, warehouse_id=$WID).first()
mov = StockMovement.objects.filter(sku_id=$SKU, biz_type='project_issue').count()
print('STOCK qty=%s mov=%s' % (g.quantity if g else '-', mov))
" 2>&1 | grep STOCK | tail -1)
echo "  $STOCK"
ast_eq "库存 20→17 且领料移动 1 条" "STOCK qty=17 mov=1" "$STOCK"
req "超库存领料单" 201 "$OUT/issue_bad.json" -X POST "$BASE/api/project/issues/create/" "${C[@]}" -d "$(printf '{"project_id":%s,"warehouse_id":%s,"doc_date":"%s","lines":[{"sku_id":%s,"quantity":999}]}' "$PID" "$WID" "$TODAY" "$SKU")"
IBAD=$(jget "$OUT/issue_bad.json" "['id']")
req "超库存完成 400" 400 "$OUT/issue_bad_done.json" -X POST "$BASE/api/project/issues/$IBAD/complete/" "${C[@]}"
ast_has "库存不足提示" "库存" "$(jget "$OUT/issue_bad_done.json" "['error']")"
req "删除超库存草稿" 200 "$OUT/issue_bad_del.json" -X DELETE "$BASE/api/project/issues/$IBAD/delete/" "${C[@]}"

echo "== 8. 工时费用与应付 =="
BODY=$(printf '{"employee_id":%s,"project_id":%s,"doc_date":"%s","phase_id":%s,"description":"M4E2E 工时","lines":[{"expense_type_id":%s,"hours":4},{"expense_type_id":%s,"hours":2,"amount":50}]}' "$USER_ID" "$PID" "$TODAY" "$PHID" "$ETID" "$ETID")
req "创建工时费用" 201 "$OUT/te.json" -X POST "$BASE/api/project/time-expenses/create/" "${C[@]}" -d "$BODY"
TEID=$(jget "$OUT/te.json" "['id']")
ast_eq "TE 单号前缀" "TE" "$(jget "$OUT/te.json" "['doc_no'][:2]")"
ast_eq "总工时 6" "6.00" "$(jget "$OUT/te.json" "['total_hours']")"
ast_eq "总金额 450" "450.00" "$(jget "$OUT/te.json" "['total_amount']")"
req "完成工时费用" 200 "$OUT/te_done.json" -X POST "$BASE/api/project/time-expenses/$TEID/complete/" "${C[@]}"
ast_eq "工时费用已完成" "CO" "$(jget "$OUT/te_done.json" "['doc_status']")"
ast_eq "工时费用自动过账" "Y" "$(jget "$OUT/te_done.json" "['posted']")"
ast_eq "AP 应付前缀" "AP" "$(jget "$OUT/te_done.json" "['payable_code'][:2]")"
ast_eq "应付金额 450" "450.00" "$("$PY" "$BACK_DIR/manage.py" shell -c "
from finance.models import Payable
p = Payable.objects.filter(time_expense=$TEID).first()
print(p.amount if p else '-')
" 2>&1 | tail -1)"
req "项目成本汇总" 200 "$OUT/summary.json" "${C[@]}" "$BASE/api/project/projects/$PID/summary/"
ast_eq "材料 15 / 工时 450 / 合计 465" "15.00 450.00 465.00" "$(jexp "$OUT/summary.json" "d['material_cost'], d['labor_cost'], d['total_cost']")"
ast_eq "毛利 535" "535.00" "$(jget "$OUT/summary.json" "['margin']")"
ast_eq "单据计数 1/1" "1 1" "$(jexp "$OUT/summary.json" "d['issue_count'], d['time_expense_count']")"

echo "== 9. 冲销：库存回补与应付回退 =="
req "冲销领料" 200 "$OUT/issue_void.json" -X POST "$BASE/api/project/issues/$ISSUEID/void/" "${C[@]}"
ast_eq "领料已冲销" "RE" "$(jget "$OUT/issue_void.json" "['doc_status']")"
STOCK2=$("$PY" "$BACK_DIR/manage.py" shell -c "
from accounting.models import Fact
from warehouse.models import StockMovement, WarehouseGoods
g = WarehouseGoods.objects.filter(sku_id=$SKU, warehouse_id=$WID).first()
rev = StockMovement.objects.filter(sku_id=$SKU, biz_type='reverse').count()
f = Fact.objects.filter(doc_type='project_issue', doc_id=$ISSUEID, kind='reversal').count()
print('REVSTOCK qty=%s reverse=%s fact=%s' % (g.quantity if g else '-', rev, f))
" 2>&1 | grep REVSTOCK | tail -1)
echo "  $STOCK2"
ast_eq "库存回到 20 且红字分录" "REVSTOCK qty=20 reverse=1 fact=1" "$STOCK2"
req "冲销工时费用" 200 "$OUT/te_void.json" -X POST "$BASE/api/project/time-expenses/$TEID/void/" "${C[@]}"
ast_eq "工时费用已冲销" "RE" "$(jget "$OUT/te_void.json" "['doc_status']")"
ast_eq "未付应付已删除" "0" "$("$PY" "$BACK_DIR/manage.py" shell -c "
from finance.models import Payable
print(Payable.objects.filter(time_expense=$TEID).count())
" 2>&1 | tail -1)"
req "冲销后汇总归零" 200 "$OUT/summary2.json" "${C[@]}" "$BASE/api/project/projects/$PID/summary/"
ast_eq "材料/工时/合计归零" "0.00 0.00 0.00" "$(jexp "$OUT/summary2.json" "d['material_cost'], d['labor_cost'], d['total_cost']")"

echo "== 10. 项目守卫与完成 =="
BODY=$(printf '{"project_id":%s,"warehouse_id":%s,"doc_date":"%s","lines":[{"sku_id":%s,"quantity":1}]}' "$PID2" "$WID" "$TODAY" "$SKU")
req "守卫项目创建领料" 201 "$OUT/issue2.json" -X POST "$BASE/api/project/issues/create/" "${C[@]}" -d "$BODY"
ISSUE2=$(jget "$OUT/issue2.json" "['id']")
req "存在草稿阻止完成" 400 "$OUT/project2_complete.json" -X POST "$BASE/api/project/projects/$PID2/complete/" "${C[@]}"
ast_has "未完成单据提示" "未完成" "$(jget "$OUT/project2_complete.json" "['error']")"
req "删除守卫草稿" 200 "$OUT/issue2_del.json" -X DELETE "$BASE/api/project/issues/$ISSUE2/delete/" "${C[@]}"
req "取消守卫项目" 200 "$OUT/project2_cancel.json" -X POST "$BASE/api/project/projects/$PID2/cancel/" "${C[@]}"
ast_eq "守卫项目已取消" "cancelled" "$(jget "$OUT/project2_cancel.json" "['status']")"
BODY=$(printf '{"project_id":%s,"warehouse_id":%s,"doc_date":"%s","lines":[{"sku_id":%s,"quantity":1}]}' "$PID" "$WID" "$TODAY" "$SKU")
req "主项目再领料 1" 201 "$OUT/issue3.json" -X POST "$BASE/api/project/issues/create/" "${C[@]}" -d "$BODY"
ISSUE3=$(jget "$OUT/issue3.json" "['id']")
req "完成主项目领料" 200 "$OUT/issue3_done.json" -X POST "$BASE/api/project/issues/$ISSUE3/complete/" "${C[@]}"
req "完成主项目" 200 "$OUT/project_complete.json" -X POST "$BASE/api/project/projects/$PID/complete/" "${C[@]}"
ast_eq "主项目已完成" "completed" "$(jget "$OUT/project_complete.json" "['status']")"
req "完成后领料 400" 400 "$OUT/issue_after.json" -X POST "$BASE/api/project/issues/create/" "${C[@]}" -d "$BODY"
ast_has "非进行中提示" "进行中" "$(jget "$OUT/issue_after.json" "['error']")"
req "完成后工时 400" 400 "$OUT/te_after.json" -X POST "$BASE/api/project/time-expenses/create/" "${C[@]}" -d "$(printf '{"employee_id":%s,"project_id":%s,"doc_date":"%s","lines":[{"expense_type_id":%s,"hours":1}]}' "$USER_ID" "$PID" "$TODAY" "$ETID")"
ast_has "工时非进行中提示" "进行中" "$(jget "$OUT/te_after.json" "['error']")"

echo "== 11. 终清理与取号还原 =="
CLEANOUT=$(cleanup_prefix); echo "  $CLEANOUT"
ast_eq "残留产品 0" 0 "$("$PY" "$BACK_DIR/manage.py" shell -c "from products.models import Product;print(Product.objects.filter(title__startswith='M4E2E-').count())" 2>/dev/null | tail -1)"
ast_eq "残留项目 0" 0 "$("$PY" "$BACK_DIR/manage.py" shell -c "from project.models import Project;print(Project.objects.filter(name__startswith='M4E2E-').count())" 2>/dev/null | tail -1)"
ast_eq "残留领料/工时 0" "0 0" "$("$PY" "$BACK_DIR/manage.py" shell -c "from project.models import ProjectIssue, TimeExpense;print(ProjectIssue.objects.filter(project__name__startswith='M4E2E-').count(), TimeExpense.objects.filter(project__name__startswith='M4E2E-').count())" 2>/dev/null | tail -1)"
ast_eq "残留费用类型 0" 0 "$("$PY" "$BACK_DIR/manage.py" shell -c "from project.models import ExpenseType;print(ExpenseType.objects.filter(code__startswith='M4E2E-').count())" 2>/dev/null | tail -1)"
SEQR=$(seq_restore); echo "  $SEQR"

echo
echo "========== 结果：PASS=$PASS FAIL=$FAIL =========="
[ "$FAIL" -eq 0 ] || exit 1
