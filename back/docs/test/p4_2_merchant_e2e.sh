#!/bin/bash
# P4-2 入驻商档案与商品归属全链路 E2E（D8：完整档案/状态机/D20 取号/归属单一来源=listing.merchant）
#
# 覆盖 7 组场景（共 40+ 断言）：
#   0  预清理 + 用户重建（P4M2E2E 前缀：超管 + 普通用户，可重复执行）
#   1  权限门禁：匿名 401 / 普通用户(无 mall:merchant:*) 403
#   2  创建档案（D20 自动取号 MT 前缀）→ 列表搜索/状态筛选 → 详情
#   3  状态机全链：待审核→通过→停用→恢复；驳回；非法转移 400
#   4  档案编辑：字段更新 / 编码不可改
#   5  商品归属分配：未审核 400 / 分配成功 / 商品列表 merchant_id 与 self 筛选 / 改回自营幂等
#   6  删除入驻商 → listing 归属置空（SET_NULL 级联）
#   7  终清理与核验（REMAIN 0）
#
# 用法（测试账号密码脚本内随机生成，只存变量、不落仓库）：
#   bash back/docs/test/p4_2_merchant_e2e.sh
#
# 前置：后端运行于 127.0.0.1:8020（租户 #1 = localhost）。
# 说明：开始与结束均清理 P4M2E2E 前缀数据；中途失败可重跑；连续两次运行结果一致（幂等）。
# 兼容：macOS 自带 bash 3.2——请求体先写入变量，命令替换内不嵌套转义引号。

set -u

BASE=${BASE:-http://127.0.0.1:8020}
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
BACK_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
PY="$BACK_DIR/.venv/bin/python"
OUT=${OUT:-/tmp/p4_2_e2e_out}
rm -rf "$OUT" && mkdir -p "$OUT"

E2E_ADMIN=p4m2e2e_admin
E2E_USER=p4m2e2e_user
E2E_PWD=$("$PY" -c 'import secrets;print(secrets.token_urlsafe(12))')
export P4M2E2E_PWD="$E2E_PWD"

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

# 清理 P4M2E2E 前缀数据（租户平面=default）
cleanup_all(){
  "$PY" "$BACK_DIR/manage.py" shell -c "
from django.contrib.auth import get_user_model
from merchants.models import Merchant
from products.models import Product
nm, _ = Merchant.objects.filter(name__startswith='P4M2E2E').delete()
np, _ = Product.objects.filter(slug__startswith='p4m2e2e-').delete()
nu, _ = get_user_model().objects.filter(username__in=['p4m2e2e_admin', 'p4m2e2e_user']).delete()
print('CLEANUP merchants=%d products=%d users=%d' % (nm, np, nu))
" 2>&1 | grep CLEANUP | tail -1
}

# 重建用户（超管 + 普通用户，随机密码）
create_users(){
  "$PY" "$BACK_DIR/manage.py" shell -c "
import os
from django.contrib.auth import get_user_model
U = get_user_model()
for name, is_super in (('p4m2e2e_admin', True), ('p4m2e2e_user', False)):
    u = U.objects.filter(username=name).first()
    if u is None:
        u = U.objects.create_user(username=name, password=os.environ['P4M2E2E_PWD'])
    else:
        u.set_password(os.environ['P4M2E2E_PWD'])
    u.is_superuser = is_super
    u.is_staff = is_super
    u.save()
print('USERS ok')
" 2>&1 | grep USERS | tail -1
}

echo "== 0. 预清理 + 用户重建 =="
cleanup_all
create_users

BODY=$(printf '{"username":"%s","password":"%s"}' "$E2E_ADMIN" "$E2E_PWD")
req "超管登录" 200 "$OUT/login_admin.json" -X POST "$BASE/api/auth/login/" -H "$H" -H "$J" -d "$BODY"
ATOKEN=$(jget "$OUT/login_admin.json" "['token']")
ast_ne "超管签发 token" "" "$ATOKEN"
AUTH=( -H "$H" -H "Authorization: Token $ATOKEN" -H "$J" )

BODY=$(printf '{"username":"%s","password":"%s"}' "$E2E_USER" "$E2E_PWD")
req "普通用户登录" 200 "$OUT/login_user.json" -X POST "$BASE/api/auth/login/" -H "$H" -H "$J" -d "$BODY"
UTOKEN=$(jget "$OUT/login_user.json" "['token']")
ast_ne "普通用户签发 token" "" "$UTOKEN"
UAUTH=( -H "$H" -H "Authorization: Token $UTOKEN" -H "$J" )

echo "== 1. 权限门禁 =="
req "匿名列表 401" 401 "$OUT/g1.json" "$BASE/api/merchants/"
req "无权限用户列表 403" 403 "$OUT/g2.json" "${UAUTH[@]}" "$BASE/api/merchants/"
BODY='{"name":"P4M2E2E 越权创建"}'
req "无权限用户创建 403" 403 "$OUT/g3.json" "${UAUTH[@]}" -X POST "$BASE/api/merchants/create/" -d "$BODY"

echo "== 2. 创建档案 + 列表 + 详情 =="
BODY='{"name":"P4M2E2E 甲入驻商","contact_name":"张三","phone":"13800000001","license_number":"91320000P4M2E2E","commission_rate":"0.05","description":"E2E 档案"}'
req "创建入驻商 201" 201 "$OUT/c1.json" "${AUTH[@]}" -X POST "$BASE/api/merchants/create/" -d "$BODY"
M1_ID=$(jget "$OUT/c1.json" "['id']")
M1_CODE=$(jget "$OUT/c1.json" "['code']")
ast_ne "入驻商 ID" "" "$M1_ID"
ast_eq "编码 MT 前缀" "True" "$("$PY" -c "print('$M1_CODE'.startswith('MT'))" 2>/dev/null)"
ast_eq "初始状态 pending" "pending" "$(jget "$OUT/c1.json" "['status']")"
ast_eq "状态显示 待审核" "待审核" "$(jget "$OUT/c1.json" "['status_display']")"
ast_eq "佣金率 0.05" "0.0500" "$(jget "$OUT/c1.json" "['commission_rate']")"

req "列表搜索 count=1" 200 "$OUT/l1.json" "${AUTH[@]}" "$BASE/api/merchants/?search=P4M2E2E&page_size=50"
ast_eq "搜索命中" "1" "$(jget "$OUT/l1.json" "['count']")"
req "状态筛选 pending" 200 "$OUT/l2.json" "${AUTH[@]}" "$BASE/api/merchants/?status=pending&search=P4M2E2E"
ast_eq "pending 筛选命中" "1" "$(jget "$OUT/l2.json" "['count']")"
req "详情 200" 200 "$OUT/d1.json" "${AUTH[@]}" "$BASE/api/merchants/$M1_ID/"
ast_eq "详情编码一致" "$M1_CODE" "$(jget "$OUT/d1.json" "['code']")"
req "详情不存在 404" 404 "$OUT/d2.json" "${AUTH[@]}" "$BASE/api/merchants/999999/"

echo "== 3. 状态机全链 =="
BODY='{"comment":"资料齐全，通过"}'
req "审核通过" 200 "$OUT/s1.json" "${AUTH[@]}" -X POST "$BASE/api/merchants/$M1_ID/approve/" -d "$BODY"
ast_eq "状态 approved" "approved" "$(jget "$OUT/s1.json" "['status']")"
ast_eq "审核时间已落" "True" "$("$PY" -c "import json;print(json.load(open('$OUT/s1.json'))['approved_at'] is not None)" 2>/dev/null)"
ast_eq "审核意见" "资料齐全，通过" "$(jget "$OUT/s1.json" "['review_comment']")"

req "重复通过 400" 400 "$OUT/s2.json" "${AUTH[@]}" -X POST "$BASE/api/merchants/$M1_ID/approve/"
ast_eq "重复通过报仅待审核" "True" "$("$PY" -c "import json;print('仅待审核' in json.load(open('$OUT/s2.json'))['error'])" 2>/dev/null)"

req "通过后驳回 400" 400 "$OUT/s2b.json" "${AUTH[@]}" -X POST "$BASE/api/merchants/$M1_ID/reject/"
req "停用" 200 "$OUT/s3.json" "${AUTH[@]}" -X POST "$BASE/api/merchants/$M1_ID/suspend/"
ast_eq "状态 suspended" "suspended" "$(jget "$OUT/s3.json" "['status']")"
req "恢复" 200 "$OUT/s4.json" "${AUTH[@]}" -X POST "$BASE/api/merchants/$M1_ID/resume/"
ast_eq "状态 approved" "approved" "$(jget "$OUT/s4.json" "['status']")"

BODY='{"name":"P4M2E2E 乙入驻商","contact_name":"李四"}'
req "创建乙 201" 201 "$OUT/c2.json" "${AUTH[@]}" -X POST "$BASE/api/merchants/create/" -d "$BODY"
M2_ID=$(jget "$OUT/c2.json" "['id']")
req "待审核停用 400" 400 "$OUT/s5.json" "${AUTH[@]}" -X POST "$BASE/api/merchants/$M2_ID/suspend/"
ast_eq "停用报仅已通过" "True" "$("$PY" -c "import json;print('仅已通过' in json.load(open('$OUT/s5.json'))['error'])" 2>/dev/null)"
BODY='{"comment":"资料不全"}'
req "驳回乙" 200 "$OUT/s6.json" "${AUTH[@]}" -X POST "$BASE/api/merchants/$M2_ID/reject/" -d "$BODY"
ast_eq "乙状态 rejected" "rejected" "$(jget "$OUT/s6.json" "['status']")"
req "驳回后再通过 400" 400 "$OUT/s7.json" "${AUTH[@]}" -X POST "$BASE/api/merchants/$M2_ID/approve/"
req "驳回后再驳回 400" 400 "$OUT/s8.json" "${AUTH[@]}" -X POST "$BASE/api/merchants/$M2_ID/reject/"

echo "== 4. 档案编辑 =="
BODY='{"name":"P4M2E2E 甲改名","phone":"13900000009","code":"MT-HACK"}'
req "PATCH 更新" 200 "$OUT/u1.json" "${AUTH[@]}" -X PATCH "$BASE/api/merchants/$M1_ID/update/" -d "$BODY"
ast_eq "名称已更新" "P4M2E2E 甲改名" "$(jget "$OUT/u1.json" "['name']")"
ast_eq "电话已更新" "13900000009" "$(jget "$OUT/u1.json" "['phone']")"
ast_eq "编码不可改" "$M1_CODE" "$(jget "$OUT/u1.json" "['code']")"

echo "== 5. 商品归属分配 =="
BODY='{"title":"P4M2E2E 归属商品","content":"<p>E2E</p>","status":"published","price":"66.00"}'
req "创建商品 201" 201 "$OUT/p1.json" "${AUTH[@]}" -X POST "$BASE/api/products/create/" -d "$BODY"
PRODUCT_ID=$(jget "$OUT/p1.json" "['id']")
ast_ne "商品 ID" "" "$PRODUCT_ID"
ast_eq "初始为自营" "True" "$("$PY" -c "import json;print(json.load(open('$OUT/p1.json'))['merchant_name'] is None)" 2>/dev/null)"

BODY=$(printf '{"product_ids":[%s],"merchant_id":%s}' "$PRODUCT_ID" "$M2_ID")
req "分配给驳回状态 400" 400 "$OUT/a1.json" "${AUTH[@]}" -X POST "$BASE/api/merchants/assign-products/" -d "$BODY"
ast_eq "报仅已通过" "True" "$("$PY" -c "import json;print('仅已通过' in json.load(open('$OUT/a1.json'))['error'])" 2>/dev/null)"

BODY=$(printf '{"product_ids":[%s],"merchant_id":%s}' "$PRODUCT_ID" "$M1_ID")
req "分配给已通过 200" 200 "$OUT/a2.json" "${AUTH[@]}" -X POST "$BASE/api/merchants/assign-products/" -d "$BODY"
ast_eq "changed=1" "1" "$(jget "$OUT/a2.json" "['changed']")"
req "重复分配 changed=0" 200 "$OUT/a3.json" "${AUTH[@]}" -X POST "$BASE/api/merchants/assign-products/" -d "$BODY"
ast_eq "重复分配无变化" "0" "$(jget "$OUT/a3.json" "['changed']")"

req "商品详情归属商人" 200 "$OUT/p2.json" "${AUTH[@]}" "$BASE/api/products/$PRODUCT_ID/"
ast_eq "merchant_id 一致" "$M1_ID" "$(jget "$OUT/p2.json" "['merchant_id']")"
ast_eq "merchant_name 一致" "P4M2E2E 甲改名" "$(jget "$OUT/p2.json" "['merchant_name']")"

req "按入驻商筛选" 200 "$OUT/pf1.json" -H "$H" "$BASE/api/products/?merchant_id=$M1_ID&q=P4M2E2E&page_size=50"
ast_eq "入驻商筛选命中" "True" "$("$PY" -c "import json;d=json.load(open('$OUT/pf1.json'));print(any(p['id']==$PRODUCT_ID for p in d['results']))" 2>/dev/null)"
req "自营筛选不含" 200 "$OUT/pf2.json" -H "$H" "$BASE/api/products/?merchant_id=self&q=P4M2E2E&page_size=50"
ast_eq "self 筛选不命中" "False" "$("$PY" -c "import json;d=json.load(open('$OUT/pf2.json'));print(any(p['id']==$PRODUCT_ID for p in d['results']))" 2>/dev/null)"

BODY=$(printf '{"product_ids":[%s],"merchant_id":null}' "$PRODUCT_ID")
req "改回自营 200" 200 "$OUT/a4.json" "${AUTH[@]}" -X POST "$BASE/api/merchants/assign-products/" -d "$BODY"
ast_eq "改回自营 changed=1" "1" "$(jget "$OUT/a4.json" "['changed']")"
req "改回后 self 命中" 200 "$OUT/pf3.json" -H "$H" "$BASE/api/products/?merchant_id=self&q=P4M2E2E&page_size=50"
ast_eq "self 筛选命中" "True" "$("$PY" -c "import json;d=json.load(open('$OUT/pf3.json'));print(any(p['id']==$PRODUCT_ID for p in d['results']))" 2>/dev/null)"

BODY='{"product_ids":[]}'
req "空商品列表 400" 400 "$OUT/a5.json" "${AUTH[@]}" -X POST "$BASE/api/merchants/assign-products/" -d "$BODY"
BODY=$(printf '{"product_ids":[%s,999999],"merchant_id":%s}' "$PRODUCT_ID" "$M1_ID")
req "含不存在商品 400" 400 "$OUT/a6.json" "${AUTH[@]}" -X POST "$BASE/api/merchants/assign-products/" -d "$BODY"
ast_eq "报部分商品不存在" "True" "$("$PY" -c "import json;print('部分商品不存在' in json.load(open('$OUT/a6.json'))['error'])" 2>/dev/null)"

echo "== 6. 删除入驻商 → 归属置空 =="
BODY=$(printf '{"product_ids":[%s],"merchant_id":%s}' "$PRODUCT_ID" "$M1_ID")
req "重新归属 200" 200 "$OUT/a7.json" "${AUTH[@]}" -X POST "$BASE/api/merchants/assign-products/" -d "$BODY"
req "删除入驻商" 200 "$OUT/d3.json" "${AUTH[@]}" -X DELETE "$BASE/api/merchants/$M1_ID/delete/"
req "重复删除 404" 404 "$OUT/d4.json" "${AUTH[@]}" -X DELETE "$BASE/api/merchants/$M1_ID/delete/"
req "删除后商品归属置空" 200 "$OUT/p3.json" "${AUTH[@]}" "$BASE/api/products/$PRODUCT_ID/"
ast_eq "merchant_name 已置空" "True" "$("$PY" -c "import json;print(json.load(open('$OUT/p3.json'))['merchant_name'] is None)" 2>/dev/null)"

echo "== 7. 终清理与核验 =="
req "删除商品 204" 204 "$OUT/p4.json" "${AUTH[@]}" -X DELETE "$BASE/api/products/$PRODUCT_ID/delete/"
cleanup_all
REMAIN=$("$PY" "$BACK_DIR/manage.py" shell -c "
from django.contrib.auth import get_user_model
from merchants.models import Merchant
from products.models import Product
n = (Merchant.objects.filter(name__startswith='P4M2E2E').count()
     + Product.objects.filter(slug__startswith='p4m2e2e-').count()
     + get_user_model().objects.filter(username__in=['p4m2e2e_admin', 'p4m2e2e_user']).count())
print('REMAIN %d' % n)
" 2>&1 | grep REMAIN | tail -1)
ast_eq "测试数据已清空" "REMAIN 0" "$REMAIN"

echo
echo "========================================"
echo "P4-2 E2E 结果：PASS=$PASS FAIL=$FAIL"
echo "========================================"
[ "$FAIL" -eq 0 ]
