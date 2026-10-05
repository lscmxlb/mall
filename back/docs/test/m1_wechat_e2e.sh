#!/bin/bash
# M1 小程序工程骨架与双通道登录 全链路 E2E（D23）
#
# 覆盖 6 组场景（共 35 断言）：
#   0  预清理（wx_dev_m1e2e 前缀用户与绑定，可重复执行）
#   1  账密登录签发 Token → Token 访问 user/cart/orders → 匿名与假 Token 401
#   2  控制台登录 → 租户列表含微信字段 → 微信配置复位（幂等前置）→ 无 Token 401
#   3  未配置凭证 mock 通道：缺 code 400 → 首登建号(is_new_user) → 复登复用同 Token/同用户
#   4  控制台配置凭证：回显 → DB 密文存储断言 → 已配置后 mock 失效（真实调用 502）
#   5  清空 Secret：回显 → mock 通道恢复 → 新 code 建号
#   6  终清理（用户/绑定/Token + 微信配置复位核验）
#
# 用法（密码只从环境变量读取，不写入仓库）：
#   export T1_PWD=...        # 租户 #1 管理员 admin 密码
#   export PLATFORM_PWD=...  # 平台超管 platform_admin 密码
#   bash back/docs/test/m1_wechat_e2e.sh
#
# 前置：后端运行于 127.0.0.1:8020（租户 #1 = localhost，controller 控制库）；
#       脚本对租户 #1（Host: localhost）执行；Debug/测试模式下未配置凭证走 mock。
# 说明：开始与分组边界清理 “wx_dev_m1e2e” 前缀；中途失败可重跑；连续两次运行结果一致（幂等）。
# 兼容：macOS 自带 bash 3.2——请求体先写入变量，命令替换内不嵌套转义引号。

set -u

BASE=${BASE:-http://127.0.0.1:8020}
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
BACK_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
PY="$BACK_DIR/.venv/bin/python"
OUT=${OUT:-/tmp/m1_e2e_out}
rm -rf "$OUT" && mkdir -p "$OUT"

: "${T1_PWD:?请先 export T1_PWD（租户 #1 admin 密码）}"
: "${PLATFORM_PWD:?请先 export PLATFORM_PWD（平台超管密码）}"
T1_USER=${T1_USER:-admin}
PLATFORM_USER=${PLATFORM_USER:-platform_admin}

H='Host: localhost'
J='Content-Type: application/json'
PASS=0; FAIL=0
ok(){ PASS=$((PASS+1)); echo "  [PASS] $1 = $2"; }
bad(){ FAIL=$((FAIL+1)); echo "  [FAIL] $1: 期望 $2，实际 $3"; }
ast_eq(){ if [ "$2" = "$3" ]; then ok "$1" "$3"; else bad "$1" "$2" "$3"; fi; }
ast_ne(){ if [ "$2" != "$3" ]; then ok "$1" "$3"; else bad "$1" "!= $2" "$3"; fi; }
jget(){ "$PY" -c "import json;print(json.load(open('$1'))$2)" 2>/dev/null || true; }

# req 名称 期望码 输出文件 [curl 参数...]：发请求并断言状态码
req(){
  local name=$1 expected=$2 file=$3; shift 3
  local code
  code=$(curl -s -o "$file" -w '%{http_code}' "$@")
  ast_eq "$name" "$expected" "$code"
}

# 清理 wx_dev_m1e2e 前缀测试用户（绑定与 Token 先删，租户平面=default）
cleanup_users(){
  "$PY" "$BACK_DIR/manage.py" shell -c "
from django.contrib.auth import get_user_model
from rest_framework.authtoken.models import Token
from authentication.models import WechatBinding
U = get_user_model()
us = U.objects.filter(username__startswith='wx_dev_m1e2e')
nb, _ = WechatBinding.objects.filter(user__in=us).delete()
nt, _ = Token.objects.filter(user__in=us).delete()
nu, _ = us.delete()
print('CLEANUP users=%d bindings=%d tokens=%d' % (nu, nb, nt))
" 2>&1 | grep CLEANUP | tail -1
}

# 微信配置复位（控制库直写，避免依赖控制台会话；幂等）
reset_wechat_config(){
  "$PY" "$BACK_DIR/manage.py" shell -c "
from tenants.models import Tenant
t = Tenant.objects.get(code='local')
t.wx_appid = ''
t.wx_secret = ''
t.save(update_fields=['wx_appid', 'wx_secret_encrypted', 'updated_at'])
print('CLEANUP wechat reset code=%s appid=%r secret_set=%s' % (t.code, t.wx_appid, bool(t.wx_secret_encrypted)))
" 2>&1 | grep CLEANUP | tail -1
}

echo "== 0. 预清理（用户 + 微信配置） =="
cleanup_users
reset_wechat_config

echo "== 1. 账密登录与 Token 链路（租户 #1） =="
BODY=$(printf '{"username":"%s","password":"%s"}' "$T1_USER" "$T1_PWD")
req "账密登录" 200 "$OUT/login.json" -X POST "$BASE/api/auth/login/" -H "$H" -H "$J" -d "$BODY"
TOKEN=$(jget "$OUT/login.json" "['token']")
ast_ne "登录响应含 token" "" "$TOKEN"
ast_eq "登录用户名" "$T1_USER" "$(jget "$OUT/login.json" "['username']")"

req "Token 访问 user" 200 "$OUT/user.json" -H "$H" -H "Authorization: Token $TOKEN" "$BASE/api/auth/user/"
ast_eq "user.username" "$T1_USER" "$(jget "$OUT/user.json" "['username']")"
req "Token 访问 cart/items" 200 "$OUT/cart.json" -H "$H" -H "Authorization: Token $TOKEN" "$BASE/api/cart/items/"
req "Token 访问 orders" 200 "$OUT/orders.json" -H "$H" -H "Authorization: Token $TOKEN" "$BASE/api/orders/"
req "匿名访问 user 401" 401 "$OUT/anon.json" -H "$H" "$BASE/api/auth/user/"
req "伪造 Token 401" 401 "$OUT/badtok.json" -H "$H" -H "Authorization: Token deadbeef-invalid" "$BASE/api/auth/user/"

echo "== 2. 控制台会话与租户微信字段 =="
BODY=$(printf '{"username":"%s","password":"%s"}' "$PLATFORM_USER" "$PLATFORM_PWD")
req "控制台登录" 200 "$OUT/clogin.json" -X POST "$BASE/console/api/auth/login/" -H "$H" -H "$J" -d "$BODY"
CTOKEN=$(jget "$OUT/clogin.json" "['token']")
ast_ne "控制台 token" "" "$CTOKEN"
CA=( -H "$H" -H "Authorization: Token $CTOKEN" -H "$J" )

req "租户列表" 200 "$OUT/tenants.json" "${CA[@]}" "$BASE/console/api/tenants/"
HASFIELD=$("$PY" -c "
import json
d = json.load(open('$OUT/tenants.json'))
hit = [r for r in d['results'] if r['code'] == 'local']
print('YES' if hit and 'wx_appid' in hit[0] and 'has_wx_secret' in hit[0] else 'NO')
" 2>/dev/null)
ast_eq "列表含微信配置字段" "YES" "$HASFIELD"

BODY='{"wx_appid":"","clear_secret":true}'
req "微信配置复位(控制台)" 200 "$OUT/wxreset.json" -X POST "$BASE/console/api/tenants/local/wechat/" "${CA[@]}" -d "$BODY"
ast_eq "复位后 has_wx_secret" "False" "$(jget "$OUT/wxreset.json" "['has_wx_secret']")"

req "无 Token 访问控制台 401" 401 "$OUT/canon.json" -H "$H" "$BASE/console/api/tenants/"

echo "== 3. 未配置凭证：mock 微信登录通道 =="
BODY='{}'
req "缺 code → 400" 400 "$OUT/nocode.json" -X POST "$BASE/api/auth/wechat/login/" -H "$H" -H "$J" -d "$BODY"

BODY='{"code":"m1e2e-alpha"}'
req "mock 首登" 200 "$OUT/wx1.json" -X POST "$BASE/api/auth/wechat/login/" -H "$H" -H "$J" -d "$BODY"
WTOKEN=$(jget "$OUT/wx1.json" "['token']")
WUID=$(jget "$OUT/wx1.json" "['user']['id']")
ast_ne "首登 token 非空" "" "$WTOKEN"
ast_eq "首登 is_new_user" "True" "$(jget "$OUT/wx1.json" "['is_new_user']")"
ast_eq "首登 username=wx_+openid" "wx_dev_m1e2e-alpha" "$(jget "$OUT/wx1.json" "['user']['username']")"

BODY='{"code":"m1e2e-alpha"}'
req "mock 复登" 200 "$OUT/wx2.json" -X POST "$BASE/api/auth/wechat/login/" -H "$H" -H "$J" -d "$BODY"
ast_eq "复登 is_new_user" "False" "$(jget "$OUT/wx2.json" "['is_new_user']")"
ast_eq "复登同用户" "$WUID" "$(jget "$OUT/wx2.json" "['user']['id']")"
ast_eq "复登复用同一 token" "$WTOKEN" "$(jget "$OUT/wx2.json" "['token']")"

req "微信账号 Token 访问 user" 200 "$OUT/wxuser.json" -H "$H" -H "Authorization: Token $WTOKEN" "$BASE/api/auth/user/"
ast_eq "微信账号 username" "wx_dev_m1e2e-alpha" "$(jget "$OUT/wxuser.json" "['username']")"
req "微信账号 Token 访问 cart/items" 200 "$OUT/wxcart.json" -H "$H" -H "Authorization: Token $WTOKEN" "$BASE/api/cart/items/"

echo "== 4. 控制台配置凭证：密文入库 + mock 失效 =="
BODY='{"wx_appid":"wxM1E2ETEST0000001","wx_secret":"m1e2e-secret-xyz"}'
req "配置 appid+secret" 200 "$OUT/wxset.json" -X POST "$BASE/console/api/tenants/local/wechat/" "${CA[@]}" -d "$BODY"
ast_eq "appid 回显" "wxM1E2ETEST0000001" "$(jget "$OUT/wxset.json" "['wx_appid']")"
ast_eq "secret 标记已配置" "True" "$(jget "$OUT/wxset.json" "['has_wx_secret']")"
req "列表回显已配置" 200 "$OUT/tenants2.json" "${CA[@]}" "$BASE/console/api/tenants/"
HASCFG=$("$PY" -c "
import json
d = json.load(open('$OUT/tenants2.json'))
hit = [r for r in d['results'] if r['code'] == 'local']
print('YES' if hit and hit[0]['wx_appid'] == 'wxM1E2ETEST0000001' and hit[0]['has_wx_secret'] else 'NO')
" 2>/dev/null)
ast_eq "列表回显 appid/已配置" "YES" "$HASCFG"

ENC=$("$PY" "$BACK_DIR/manage.py" shell -c "
from tenants.models import Tenant
t = Tenant.objects.get(code='local')
print('ENC encrypted_at_rest=%s roundtrip=%s' % (t.wx_secret_encrypted != 'm1e2e-secret-xyz', t.wx_secret == 'm1e2e-secret-xyz'))
" 2>&1 | grep ENC | tail -1)
ast_eq "Secret 密文存储且可解密" "ENC encrypted_at_rest=True roundtrip=True" "$ENC"

BODY='{"code":"m1e2e-alpha"}'
req "已配置后 mock 失效(真实调用 502)" 502 "$OUT/wxreal.json" -X POST "$BASE/api/auth/wechat/login/" -H "$H" -H "$J" -d "$BODY"

echo "== 5. 清空 Secret：mock 通道恢复 =="
BODY='{"clear_secret":true}'
req "清空 Secret" 200 "$OUT/wxclear.json" -X POST "$BASE/console/api/tenants/local/wechat/" "${CA[@]}" -d "$BODY"
ast_eq "清空后 has_wx_secret" "False" "$(jget "$OUT/wxclear.json" "['has_wx_secret']")"
BODY='{"code":"m1e2e-beta"}'
req "mock 恢复(新 code)" 200 "$OUT/wx3.json" -X POST "$BASE/api/auth/wechat/login/" -H "$H" -H "$J" -d "$BODY"
ast_eq "恢复后首登 is_new_user" "True" "$(jget "$OUT/wx3.json" "['is_new_user']")"
ast_eq "新 code username" "wx_dev_m1e2e-beta" "$(jget "$OUT/wx3.json" "['user']['username']")"

echo "== 6. 终清理与核验 =="
cleanup_users
reset_wechat_config
REMAIN=$("$PY" "$BACK_DIR/manage.py" shell -c "
from django.contrib.auth import get_user_model
print('REMAIN %d' % get_user_model().objects.filter(username__startswith='wx_dev_m1e2e').count())
" 2>&1 | grep REMAIN | tail -1)
ast_eq "测试用户已清空" "REMAIN 0" "$REMAIN"

echo
echo "========================================"
echo "M1 E2E 结果：PASS=$PASS FAIL=$FAIL"
echo "========================================"
[ "$FAIL" -eq 0 ]
