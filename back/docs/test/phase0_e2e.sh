#!/bin/bash
# Phase 0 全链路回归 E2E（任务 #16：控制平面骨架 → 租户 #1 全链路）
#
# 覆盖 12 组场景：
#   1  平台控制台登录与异常分支
#   2  控制台资源列表（菜单/统计/租户/模块注册表）
#   3  跨平面隔离（租户会话→控制台、平台 token→租户 API、匿名）
#   4  租户开通（globex；幂等，可重复执行）
#   5  租户域名路由与租户管理员登录
#   6  租户生命周期（停服 503 / 归档 410 / 恢复 200）
#   7  模块开关运行时拦截（租户 #1 关闭 mall→403，恢复→200；结束时为开通状态）
#   8  域名绑定/重复绑定/新域名路由/解绑
#   9  订阅创建与列表
#  10  租户 #1（现有库）核心链路：登录、菜单、角色、商品、订单、审计
#  11  多租户登录与跨租户会话隔离
#  12  控制台登出与 token 失效
#
# 用法（密码只从环境变量读取，不写入仓库）：
#   export PLATFORM_PWD=...   # 平台超管 platform_admin
#   export T1_PWD=...         # 租户 #1 管理员 admin
#   export DEMO_PWD=...       # demo_probe
#   export ACME_PWD=...       # acme_admin
#   export GLOBEX_PWD=...     # globex_admin（首次开通写入；库中已存在须与之一致）
#   bash back/docs/test/phase0_e2e.sh
#
# 前置：后端运行于 127.0.0.1:8020（back/.venv/bin/python manage.py runserver 8020）
# 说明：租户 #1 = local（db.sqlite3，域名 localhost/127.0.0.1）；脚本对租户 #1 的
#       模块开关关闭后恢复开通（会留下一条 enabled=true 的租户覆盖记录，等价默认值）。
# 兼容：macOS 自带 bash 3.2——请求体先写入变量，避免命令替换内嵌套转义引号。

set -u

BASE=${BASE:-http://127.0.0.1:8020}
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
BACK_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
PY="$BACK_DIR/.venv/bin/python"
OUT=${OUT:-/tmp/phase0_e2e_out}
rm -rf "$OUT" && mkdir -p "$OUT"

: "${PLATFORM_PWD:?请先 export PLATFORM_PWD（platform_admin 密码）}"
: "${T1_PWD:?请先 export T1_PWD（租户 #1 admin 密码）}"
: "${DEMO_PWD:?请先 export DEMO_PWD（demo_probe 密码）}"
: "${ACME_PWD:?请先 export ACME_PWD（acme_admin 密码）}"
: "${GLOBEX_PWD:?请先 export GLOBEX_PWD（globex_admin 密码）}"

PLATFORM_USER=${PLATFORM_USER:-platform_admin}
T1_USER=${T1_USER:-admin}
DEMO_USER=${DEMO_USER:-demo_probe}
ACME_USER=${ACME_USER:-acme_admin}
GLOBEX_USER=${GLOBEX_USER:-globex_admin}

PASS=0; FAIL=0
ok(){ PASS=$((PASS+1)); echo "  [PASS] $1 = $2"; }
bad(){ FAIL=$((FAIL+1)); echo "  [FAIL] $1: 期望 $2，实际 $3"; }
ast_eq(){ if [ "$2" = "$3" ]; then ok "$1" "$3"; else bad "$1" "$2" "$3"; fi; }
jget(){ "$PY" -c "import json;print(json.load(open('$1'))$2)" 2>/dev/null || true; }

# req 名称 期望码 输出文件 [curl 参数...]：发请求并断言状态码
req(){
  local name=$1 expected=$2 file=$3; shift 3
  local code
  code=$(curl -s -o "$file" -w '%{http_code}' "$@")
  ast_eq "$name" "$expected" "$code"
}

body_login(){ printf '{"username":"%s","password":"%s"}' "$1" "$2"; }
BODY_PLATFORM=$(body_login "$PLATFORM_USER" "$PLATFORM_PWD")
BODY_PLATFORM_BAD=$(body_login "$PLATFORM_USER" wrong)
BODY_T1=$(body_login "$T1_USER" "$T1_PWD")
BODY_DEMO=$(body_login "$DEMO_USER" "$DEMO_PWD")
BODY_ACME=$(body_login "$ACME_USER" "$ACME_PWD")
BODY_GLOBEX=$(body_login "$GLOBEX_USER" "$GLOBEX_PWD")
BODY_TENANT_CREATE=$(printf '{"code":"globex","name":"环球租户","domain":"globex.localhost","admin_password":"%s"}' "$GLOBEX_PWD")

echo "== 1. 平台控制台登录 =="
req "平台登录" 200 "$OUT/login.json" -X POST "$BASE/console/api/auth/login/" -H 'Content-Type: application/json' -d "$BODY_PLATFORM"
TOKEN=$(jget "$OUT/login.json" "['token']")
req "错误密码 401" 401 "$OUT/login_bad.json" -X POST "$BASE/console/api/auth/login/" -H 'Content-Type: application/json' -d "$BODY_PLATFORM_BAD"
req "空参数 400" 400 "$OUT/login_empty.json" -X POST "$BASE/console/api/auth/login/" -H 'Content-Type: application/json' -d '{}'
req "租户账号登录控制台 401" 401 "$OUT/login_tenant.json" -X POST "$BASE/console/api/auth/login/" -H 'Content-Type: application/json' -d "$BODY_T1"

echo "== 2. 控制台资源列表 =="
req "菜单树" 200 "$OUT/menus.json" "$BASE/console/api/menus/mine/" -H "Authorization: Token $TOKEN"
req "仪表盘统计" 200 "$OUT/stats.json" "$BASE/console/api/dashboard/stats/" -H "Authorization: Token $TOKEN"
req "租户列表" 200 "$OUT/tenants.json" "$BASE/console/api/tenants/" -H "Authorization: Token $TOKEN"
req "模块注册表" 200 "$OUT/modules.json" "$BASE/console/api/modules/" -H "Authorization: Token $TOKEN"

echo "== 3. 跨平面隔离 =="
req "租户#1 会话登录" 200 "$OUT/t1_login.json" -c "$OUT/t1_cookie.txt" -X POST "$BASE/api/auth/login/" -H 'Content-Type: application/json' -H 'Host: localhost' -d "$BODY_T1"
req "租户会话→控制台 401" 401 "$OUT/x_session.json" -b "$OUT/t1_cookie.txt" "$BASE/console/api/tenants/"
req "平台 token→租户 API 401" 401 "$OUT/x_token.json" "$BASE/api/roles/" -H "Authorization: Token $TOKEN" -H 'Host: localhost'
req "匿名→控制台 401" 401 "$OUT/x_anon.json" "$BASE/console/api/tenants/"
req "控制台登录公开放行(空参400)" 400 "$OUT/x_login_public.json" -X POST "$BASE/console/api/auth/login/" -H 'Content-Type: application/json' -d '{}'

echo "== 4. 租户开通（globex，幂等） =="
req "开通租户" 201 "$OUT/tenant_create.json" -X POST "$BASE/console/api/tenants/create/" -H "Authorization: Token $TOKEN" -H 'Content-Type: application/json' -d "$BODY_TENANT_CREATE"
"$PY" -c "import json;print('  notes: ' + '；'.join(json.load(open('$OUT/tenant_create.json')).get('notes', [])))"
req "非法编码 400" 400 "$OUT/tenant_create_bad.json" -X POST "$BASE/console/api/tenants/create/" -H "Authorization: Token $TOKEN" -H 'Content-Type: application/json' -d '{"code":"BAD CODE"}'

echo "== 5. 租户域名路由与登录 =="
req "globex 域名路由" 200 "$OUT/globex_home.json" -H 'Host: globex.localhost' "$BASE/"
req "globex 管理员登录" 200 "$OUT/globex_login.json" -c "$OUT/globex_cookie.txt" -X POST "$BASE/api/auth/login/" -H 'Content-Type: application/json' -H 'Host: globex.localhost' -d "$BODY_GLOBEX"
req "globex 当前用户" 200 "$OUT/globex_user.json" -b "$OUT/globex_cookie.txt" -H 'Host: globex.localhost' "$BASE/api/auth/user/"

echo "== 6. 租户生命周期 =="
req "停服" 200 "$OUT/suspend.json" -X POST "$BASE/console/api/tenants/globex/status/" -H "Authorization: Token $TOKEN" -H 'Content-Type: application/json' -d '{"status":"suspended"}'
req "停服拦截 503" 503 "$OUT/globex_suspended.json" -H 'Host: globex.localhost' "$BASE/"
req "归档" 200 "$OUT/archive.json" -X POST "$BASE/console/api/tenants/globex/status/" -H "Authorization: Token $TOKEN" -H 'Content-Type: application/json' -d '{"status":"archived"}'
req "归档拦截 410" 410 "$OUT/globex_archived.json" -H 'Host: globex.localhost' "$BASE/"
req "恢复" 200 "$OUT/restore.json" -X POST "$BASE/console/api/tenants/globex/status/" -H "Authorization: Token $TOKEN" -H 'Content-Type: application/json' -d '{"status":"active"}'
req "恢复后 200" 200 "$OUT/globex_restored.json" -H 'Host: globex.localhost' "$BASE/"

echo "== 7. 模块开关运行时拦截（租户 #1） =="
req "模块列表(local)" 200 "$OUT/local_modules.json" "$BASE/console/api/tenants/local/modules/" -H "Authorization: Token $TOKEN"
req "关闭 mall" 200 "$OUT/local_mall_off.json" -X POST "$BASE/console/api/tenants/local/modules/toggle/" -H "Authorization: Token $TOKEN" -H 'Content-Type: application/json' -d '{"module":"mall","enabled":false}'
req "关闭后 /api/products/ 403" 403 "$OUT/local_products_off.json" -b "$OUT/t1_cookie.txt" -H 'Host: localhost' "$BASE/api/products/"
req "恢复 mall" 200 "$OUT/local_mall_on.json" -X POST "$BASE/console/api/tenants/local/modules/toggle/" -H "Authorization: Token $TOKEN" -H 'Content-Type: application/json' -d '{"module":"mall","enabled":true}'
req "恢复后 /api/products/ 200" 200 "$OUT/local_products_on.json" -b "$OUT/t1_cookie.txt" -H 'Host: localhost' "$BASE/api/products/"

echo "== 8. 域名绑定/解绑 =="
req "域名列表" 200 "$OUT/domains_list.json" "$BASE/console/api/domains/" -H "Authorization: Token $TOKEN"
DID=$("$PY" - <<PYEOF
import json
data = json.load(open('$OUT/domains_list.json'))
for item in data.get('results', []):
    if item.get('domain') == 'shop.globex.localhost':
        print(item['id']); break
PYEOF
)
if [ -n "${DID:-}" ]; then
  curl -s -X DELETE "$BASE/console/api/domains/$DID/" -H "Authorization: Token $TOKEN" -o /dev/null
  echo "  [info] 清理上次遗留域名绑定 id=$DID"
fi
req "绑定新域名" 201 "$OUT/domain_create.json" -X POST "$BASE/console/api/domains/create/" -H "Authorization: Token $TOKEN" -H 'Content-Type: application/json' -d '{"domain":"shop.globex.localhost","tenant_code":"globex"}'
req "重复绑定 400" 400 "$OUT/domain_dup.json" -X POST "$BASE/console/api/domains/create/" -H "Authorization: Token $TOKEN" -H 'Content-Type: application/json' -d '{"domain":"globex.localhost","tenant_code":"globex"}'
req "新域名路由" 200 "$OUT/shop_home.json" -H 'Host: shop.globex.localhost' "$BASE/"
DPK=$(jget "$OUT/domain_create.json" "['id']")
req "解绑" 200 "$OUT/domain_del.json" -X DELETE "$BASE/console/api/domains/$DPK/" -H "Authorization: Token $TOKEN"

echo "== 9. 订阅 =="
req "创建订阅" 201 "$OUT/sub_create.json" -X POST "$BASE/console/api/subscriptions/create/" -H "Authorization: Token $TOKEN" -H 'Content-Type: application/json' -d '{"tenant_code":"globex","domain":"globex.localhost","start_date":"2026-10-05","amount":"999.00"}'
req "订阅列表" 200 "$OUT/subs.json" "$BASE/console/api/subscriptions/" -H "Authorization: Token $TOKEN"

echo "== 10. 租户 #1 核心链路（现有库） =="
req "当前用户" 200 "$OUT/t1_user.json" -b "$OUT/t1_cookie.txt" -H 'Host: localhost' "$BASE/api/auth/user/"
req "菜单树" 200 "$OUT/t1_menus.json" -b "$OUT/t1_cookie.txt" -H 'Host: localhost' "$BASE/api/roles/menus/mine/"
req "角色列表" 200 "$OUT/t1_roles.json" -b "$OUT/t1_cookie.txt" -H 'Host: localhost' "$BASE/api/roles/"
req "商品列表" 200 "$OUT/t1_products.json" -b "$OUT/t1_cookie.txt" -H 'Host: localhost' "$BASE/api/products/"
req "订单列表" 200 "$OUT/t1_orders.json" -b "$OUT/t1_cookie.txt" -H 'Host: localhost' "$BASE/api/orders/"
req "审计日志" 200 "$OUT/t1_audit.json" -b "$OUT/t1_cookie.txt" -H 'Host: localhost' "$BASE/api/audit/logs/"

echo "== 11. 多租户登录与隔离 =="
req "demo 登录" 200 "$OUT/demo_login.json" -c "$OUT/demo_cookie.txt" -X POST "$BASE/api/auth/login/" -H 'Content-Type: application/json' -H 'Host: demo.localhost' -d "$BODY_DEMO"
req "demo 当前用户" 200 "$OUT/demo_user.json" -b "$OUT/demo_cookie.txt" -H 'Host: demo.localhost' "$BASE/api/auth/user/"
req "acme 登录" 200 "$OUT/acme_login.json" -c "$OUT/acme_cookie.txt" -X POST "$BASE/api/auth/login/" -H 'Content-Type: application/json' -H 'Host: acme.localhost' -d "$BODY_ACME"
req "acme 当前用户" 200 "$OUT/acme_user.json" -b "$OUT/acme_cookie.txt" -H 'Host: acme.localhost' "$BASE/api/auth/user/"
req "租户#1 会话跨租户 401" 401 "$OUT/x_tenant_cookie.json" -b "$OUT/t1_cookie.txt" -H 'Host: demo.localhost' "$BASE/api/auth/user/"

echo "== 12. 控制台登出 =="
req "登出" 200 "$OUT/logout.json" -X POST "$BASE/console/api/auth/logout/" -H "Authorization: Token $TOKEN"
req "登出后 token 失效 401" 401 "$OUT/after_logout.json" "$BASE/console/api/tenants/" -H "Authorization: Token $TOKEN"

echo
echo "== 结果：PASS $PASS / FAIL $FAIL（输出目录 $OUT）=="
[ "$FAIL" -eq 0 ]
