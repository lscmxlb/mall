#!/bin/bash
# P4-1 渠道 listing 底座与 MallListing 全链路 E2E（D11：商城侧车/上架门禁/推荐位迁移）
#
# 覆盖 6 组场景（共 30+ 断言）：
#   0  预清理 + 用户重建（P4E2E 前缀：普通用户 + staff 用户，可重复执行）
#   1  创建商品（草稿）→ 自动派生 listing=off_sale（信号）
#   2  草稿不可见：匿名列表不含/详情 404 → 草稿直接上架 400（先决条件）
#   3  发布商品 → 自动上架 on_sale → 匿名列表可见/详情 200 → staff 始终可见
#   4  推荐位写穿：PUT /listing/ is_featured → 详情 is_featured=True（uniapp 热门标签口径）
#   5  下架 → 匿名不可见/详情 404/下单 400「已下架」→ 幂等重复下架/上架 → 归档与恢复
#   6  终清理与核验（REMAIN 0）
#
# 用法（测试账号密码脚本内随机生成，只存变量、不落仓库）：
#   bash back/docs/test/p4_1_listing_e2e.sh
#
# 前置：后端运行于 127.0.0.1:8020（租户 #1 = localhost）。
# 说明：开始与结束均清理 P4E2E 前缀数据；中途失败可重跑；连续两次运行结果一致（幂等）。
# 兼容：macOS 自带 bash 3.2——请求体先写入变量，命令替换内不嵌套转义引号。

set -u

BASE=${BASE:-http://127.0.0.1:8020}
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
BACK_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
PY="$BACK_DIR/.venv/bin/python"
OUT=${OUT:-/tmp/p4_1_e2e_out}
rm -rf "$OUT" && mkdir -p "$OUT"

E2E_USER=p4e2e_user
E2E_STAFF=p4e2e_staff
E2E_PWD=$("$PY" -c 'import secrets;print(secrets.token_urlsafe(12))')
export P4E2E_PWD="$E2E_PWD"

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

# 清理 P4E2E 前缀数据（租户平面=default）
cleanup_all(){
  "$PY" "$BACK_DIR/manage.py" shell -c "
from django.contrib.auth import get_user_model
from orders.models import Order
from products.models import Product, Sku
no, _ = Order.objects.filter(order_number__startswith='P4E2E').delete()
ns, _ = Sku.objects.filter(code__startswith='P4E2E').delete()
np, _ = Product.objects.filter(slug__startswith='p4e2e-').delete()
nu, _ = get_user_model().objects.filter(username__in=['p4e2e_user', 'p4e2e_staff']).delete()
print('CLEANUP orders=%d skus=%d products=%d users=%d' % (no, ns, np, nu))
" 2>&1 | grep CLEANUP | tail -1
}

# 重建用户（普通 + staff，随机密码）
create_users(){
  "$PY" "$BACK_DIR/manage.py" shell -c "
import os
from django.contrib.auth import get_user_model
U = get_user_model()
for name, staff in (('p4e2e_user', False), ('p4e2e_staff', True)):
    u = U.objects.filter(username=name).first()
    if u is None:
        u = U.objects.create_user(username=name, password=os.environ['P4E2E_PWD'])
    else:
        u.set_password(os.environ['P4E2E_PWD'])
    u.is_staff = staff
    u.save()
print('USERS ok')
" 2>&1 | grep USERS | tail -1
}

echo "== 0. 预清理 + 用户重建 =="
cleanup_all
create_users

BODY=$(printf '{"username":"%s","password":"%s"}' "$E2E_USER" "$E2E_PWD")
req "普通用户登录" 200 "$OUT/login.json" -X POST "$BASE/api/auth/login/" -H "$H" -H "$J" -d "$BODY"
TOKEN=$(jget "$OUT/login.json" "['token']")
ast_ne "登录签发 token" "" "$TOKEN"
AUTH=( -H "$H" -H "Authorization: Token $TOKEN" -H "$J" )

BODY=$(printf '{"username":"%s","password":"%s"}' "$E2E_STAFF" "$E2E_PWD")
req "staff 登录" 200 "$OUT/login_staff.json" -X POST "$BASE/api/auth/login/" -H "$H" -H "$J" -d "$BODY"
STOKEN=$(jget "$OUT/login_staff.json" "['token']")
ast_ne "staff 签发 token" "" "$STOKEN"
SAUTH=( -H "$H" -H "Authorization: Token $STOKEN" -H "$J" )

echo "== 1. 创建商品（草稿）→ 自动派生 listing =="
BODY='{"title":"P4E2E 上下架商品","content":"<p>P4E2E</p>","status":"draft","price":"88.00"}'
req "创建草稿商品 201" 201 "$OUT/p1.json" "${AUTH[@]}" -X POST "$BASE/api/products/create/" -d "$BODY"
PRODUCT_ID=$(jget "$OUT/p1.json" "['id']")
SKU_ID=$(jget "$OUT/p1.json" "['skus'][0]['id']")
ast_ne "商品 ID" "" "$PRODUCT_ID"
ast_ne "默认 SKU ID" "" "$SKU_ID"
ast_eq "草稿派生 listing=off_sale" "off_sale" "$(jget "$OUT/p1.json" "['listing_status']")"
ast_eq "草稿 is_featured=False" "False" "$(jget "$OUT/p1.json" "['is_featured']")"

echo "== 2. 草稿不可见 + 上架先决条件 =="
req "匿名列表(草稿) count=0" 200 "$OUT/l1.json" -H "$H" "$BASE/api/products/?q=P4E2E&page_size=20"
ast_eq "匿名列表命中" "0" "$(jget "$OUT/l1.json" "['count']")"
req "匿名详情 404" 404 "$OUT/d1.json" -H "$H" "$BASE/api/products/$PRODUCT_ID/"
req "草稿直接上架 400" 400 "$OUT/s1.json" "${AUTH[@]}" -X POST "$BASE/api/products/$PRODUCT_ID/listing/on-sale/"

echo "== 3. 发布 → 自动上架 → 可见性 =="
BODY='{"status":"published"}'
req "发布商品" 200 "$OUT/p2.json" "${AUTH[@]}" -X PATCH "$BASE/api/products/$PRODUCT_ID/update/" -d "$BODY"
ast_eq "发布自动上架 on_sale" "on_sale" "$(jget "$OUT/p2.json" "['listing_status']")"
req "匿名列表(已发布) count>=1" 200 "$OUT/l2.json" -H "$H" "$BASE/api/products/?q=P4E2E&page_size=20"
ast_eq "匿名列表命中" "True" "$(jget "$OUT/l2.json" "['count']>=1")"
req "匿名详情 200" 200 "$OUT/d2.json" -H "$H" "$BASE/api/products/$PRODUCT_ID/"
req "staff 详情 200" 200 "$OUT/ds1.json" "${SAUTH[@]}" "$BASE/api/products/$PRODUCT_ID/"

echo "== 4. 推荐位写穿 listing =="
BODY='{"is_featured":true,"sort_order":5}'
req "PUT listing 推荐" 200 "$OUT/s2.json" "${AUTH[@]}" -X PUT "$BASE/api/products/$PRODUCT_ID/listing/" -d "$BODY"
ast_eq "listing 返回 is_featured" "True" "$(jget "$OUT/s2.json" "['is_featured']")"
req "匿名详情 is_featured=True" 200 "$OUT/d3.json" -H "$H" "$BASE/api/products/$PRODUCT_ID/"
ast_eq "详情 is_featured" "True" "$(jget "$OUT/d3.json" "['is_featured']")"

echo "== 5. 下架门禁 + 幂等 + 归档 =="
req "下架" 200 "$OUT/s3.json" "${AUTH[@]}" -X POST "$BASE/api/products/$PRODUCT_ID/listing/off-sale/"
ast_eq "下架 listing_status" "off_sale" "$(jget "$OUT/s3.json" "['listing_status']")"
req "重复下架幂等 200" 200 "$OUT/s4.json" "${AUTH[@]}" -X POST "$BASE/api/products/$PRODUCT_ID/listing/off-sale/"
req "匿名列表(下架) count=0" 200 "$OUT/l3.json" -H "$H" "$BASE/api/products/?q=P4E2E&page_size=20"
ast_eq "下架后匿名不可见" "0" "$(jget "$OUT/l3.json" "['count']")"
req "匿名详情(下架) 404" 404 "$OUT/d4.json" -H "$H" "$BASE/api/products/$PRODUCT_ID/"
req "staff 详情(下架) 200" 200 "$OUT/ds2.json" "${SAUTH[@]}" "$BASE/api/products/$PRODUCT_ID/"

BODY=$(printf '{"order_type":"product","payment_method":"wechat","receiver":{"name":"P4E2E 王五","phone":"13800000002","province":"广东省","city":"深圳市","district":"南山区","detail":"测试路 2 号"},"items":[{"product_id":%s,"sku_id":%s,"quantity":1}]}' "$PRODUCT_ID" "$SKU_ID")
req "下架商品下单 400" 400 "$OUT/o1.json" "${AUTH[@]}" -X POST "$BASE/api/orders/create/" -d "$BODY"
ast_eq "下单报已下架" "True" "$("$PY" -c "import json;print('已下架' in str(json.load(open('$OUT/o1.json'))))" 2>/dev/null)"

req "重新上架 200" 200 "$OUT/s5.json" "${AUTH[@]}" -X POST "$BASE/api/products/$PRODUCT_ID/listing/on-sale/"
ast_eq "重新上架 listing_status" "on_sale" "$(jget "$OUT/s5.json" "['listing_status']")"
req "重复上架幂等 200" 200 "$OUT/s6.json" "${AUTH[@]}" -X POST "$BASE/api/products/$PRODUCT_ID/listing/on-sale/"
req "恢复可见" 200 "$OUT/d5.json" -H "$H" "$BASE/api/products/$PRODUCT_ID/"

BODY='{"status":"archived"}'
req "归档商品" 200 "$OUT/p3.json" "${AUTH[@]}" -X PATCH "$BASE/api/products/$PRODUCT_ID/update/" -d "$BODY"
req "归档后匿名 404" 404 "$OUT/d6.json" -H "$H" "$BASE/api/products/$PRODUCT_ID/"
req "staff 归档后 200" 200 "$OUT/ds3.json" "${SAUTH[@]}" "$BASE/api/products/$PRODUCT_ID/"

echo "== 6. 终清理与核验 =="
req "删除商品 204" 204 "$OUT/p4.json" "${AUTH[@]}" -X DELETE "$BASE/api/products/$PRODUCT_ID/delete/"
req "重复删除 404" 404 "$OUT/p5.json" "${AUTH[@]}" -X DELETE "$BASE/api/products/$PRODUCT_ID/delete/"
cleanup_all
REMAIN=$("$PY" "$BACK_DIR/manage.py" shell -c "
from django.contrib.auth import get_user_model
from orders.models import Order
from products.models import Product, Sku
n = (Product.objects.filter(slug__startswith='p4e2e-').count()
     + Sku.objects.filter(code__startswith='P4E2E').count()
     + Order.objects.filter(order_number__startswith='P4E2E').count()
     + get_user_model().objects.filter(username__in=['p4e2e_user', 'p4e2e_staff']).count())
print('REMAIN %d' % n)
" 2>&1 | grep REMAIN | tail -1)
ast_eq "测试数据已清空" "REMAIN 0" "$REMAIN"

echo
echo "========================================"
echo "P4-1 E2E 结果：PASS=$PASS FAIL=$FAIL"
echo "========================================"
[ "$FAIL" -eq 0 ]
