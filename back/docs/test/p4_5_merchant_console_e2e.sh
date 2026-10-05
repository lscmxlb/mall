#!/bin/bash
# P4-5 入驻商后台全链路 E2E（D8：账号开通 → merchant:* 权限门控 → 工作台数据隔离 → 订单访问加固）
#
# 覆盖 8 组场景（共 90+ 断言）：
#   0  预清理 + 用户重建（P4E5E 前缀：超管 + 买家，可重复执行）
#   1  登录 + 平台侧门控（匿名 401 / 买家 403 / 超管全键通行）
#   2  入驻商 + 主理人账号：开通 201、重置 200、待审核 400、短密码 400、用户名冲突 400、
#      主理人登录、RBAC 键与数据范围（shell 核验）、owner_username 回显
#   3  菜单下发：主理人菜单树仅含 /merchant/*（无平台侧菜单）、权限键全为 merchant:*、data_scope=self
#   4  我的商品：隔离列表、筛选/搜索、上架/下架、草稿不可上架 400、他人商品 404、买家 403
#   5  我的订单：隔离列表、确认→发货→买家收货全链、非法流转 400、跨商户 404/403、
#      停用商户写 403 读 200、订单行级加固（主理/买家本人可达，他商 404/403）
#   6  我的结算单：生成 → 隔离列表/详情 + 他商 404 + 台账明细
#   7  终清理与核验（REMAIN 0）
#
# 用法（测试账号密码脚本内随机生成，只存变量、不落仓库）：
#   bash back/docs/test/p4_5_merchant_console_e2e.sh
#
# 前置：后端运行于 127.0.0.1:8020（租户 #1 = localhost）。
# 说明：开始与结束均清理 P4E5E 前缀数据；中途失败可重跑；连续两次运行结果一致（幂等）。
# 兼容：macOS 自带 bash 3.2——请求体先写入变量，命令替换内不嵌套转义引号。

set -u

BASE=${BASE:-http://127.0.0.1:8020}
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
BACK_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
PY="$BACK_DIR/.venv/bin/python"
OUT=${OUT:-/tmp/p4_5_e2e_out}
rm -rf "$OUT" && mkdir -p "$OUT"

E2E_ADMIN=p4e5e_admin
E2E_USER=p4e5e_user
E2E_PWD=$("$PY" -c 'import secrets;print(secrets.token_urlsafe(12))')
export P4E5E_PWD="$E2E_PWD"
TODAY=$("$PY" -c 'from datetime import date;print(date.today().isoformat())')

H='Host: localhost'
J='Content-Type: application/json'
PASS=0; FAIL=0
ok(){ PASS=$((PASS+1)); echo "  [PASS] $1 = $2"; }
bad(){ FAIL=$((FAIL+1)); echo "  [FAIL] $1: 期望 $2，实际 $3"; }
ast_eq(){ if [ "$2" = "$3" ]; then ok "$1" "$3"; else bad "$1" "$2" "$3"; fi; }
ast_ne(){ if [ "$2" != "$3" ]; then ok "$1" "$3"; else bad "$1" "!= $2" "$3"; fi; }
jget(){ "$PY" -c "import json;print(json.load(open('$1'))$2)" 2>/dev/null || true; }
jhas(){ "$PY" -c "import json;print('$2' in json.dumps(json.load(open('$1')), ensure_ascii=False))" 2>/dev/null || true; }

# req 名称 期望码 输出文件 [curl 参数...]：发请求并断言状态码
req(){
  local name=$1 expected=$2 file=$3; shift 3
  local code
  code=$(curl -s -o "$file" -w '%{http_code}' "$@")
  ast_eq "$name" "$expected" "$code"
}

# 清理 P4E5E 前缀数据（租户平面=default；订单先删，入驻商再删，最后删账号）
cleanup_all(){
  "$PY" "$BACK_DIR/manage.py" shell -c "
from django.contrib.auth import get_user_model
from merchants.models import Merchant
from settlement.models import Settlement, SettlementEntry
from products.models import Product
from orders.models import Order, OrderItem
from warehouse.models import StockMovement, WarehouseGoods
ids = set(Order.objects.filter(notes__contains='P4E5E').values_list('id', flat=True))
ids |= set(OrderItem.objects.filter(product__slug__startswith='p4e5e').values_list('order_id', flat=True))
ids |= set(Order.objects.filter(parent_order_id__in=ids).values_list('id', flat=True))
no, _ = Order.objects.filter(id__in=ids).delete()
ns, _ = Settlement.objects.filter(merchant__name__startswith='P4E5E').delete()
ne, _ = SettlementEntry.objects.filter(merchant__name__startswith='P4E5E').delete()
nm, _ = Merchant.objects.filter(name__startswith='P4E5E').delete()
ng, _ = StockMovement.objects.filter(sku__product__slug__startswith='p4e5e').delete()
nw, _ = WarehouseGoods.objects.filter(product__slug__startswith='p4e5e').delete()
np, _ = Product.objects.filter(slug__startswith='p4e5e').delete()
nu, _ = get_user_model().objects.filter(username__startswith='p4e5e').delete()
print('CLEANUP orders=%d settlements=%d entries=%d merchants=%d movements=%d goods=%d products=%d users=%d' % (no, ns, ne, nm, ng, nw, np, nu))
" 2>&1 | grep CLEANUP | tail -1
}

# 重建用户（超管 + 买家，随机密码）
create_fixtures(){
  "$PY" "$BACK_DIR/manage.py" shell -c "
import os
from django.contrib.auth import get_user_model
U = get_user_model()
for name, is_super in (('p4e5e_admin', True), ('p4e5e_user', False)):
    u = U.objects.filter(username=name).first()
    if u is None:
        u = U.objects.create_user(username=name, password=os.environ['P4E5E_PWD'])
    else:
        u.set_password(os.environ['P4E5E_PWD'])
    u.is_superuser = is_super
    u.is_staff = is_super
    u.save()
print('FIXTURES ok')
" 2>&1 | grep FIXTURES | tail -1
}

echo "== 0. 预清理 + 用户重建 =="
cleanup_all
FIXTURES=$(create_fixtures)
echo "  $FIXTURES"
ast_eq "用户重建" "FIXTURES ok" "$FIXTURES"

echo "== 1. 登录 + 平台侧门控 =="
req "匿名访问工作台 401" 401 "$OUT/anon_m.json" "$BASE/api/merchant/products/" -H "$H"
req "匿名访问账号接口 401" 401 "$OUT/anon_a.json" "$BASE/api/merchants/1/account/" -H "$H" -X POST -d '{"username":"x","password":"123456"}'

BODY=$(printf '{"username":"%s","password":"%s"}' "$E2E_ADMIN" "$E2E_PWD")
req "超管登录" 200 "$OUT/login_admin.json" -X POST "$BASE/api/auth/login/" -H "$H" -H "$J" -d "$BODY"
ATOKEN=$(jget "$OUT/login_admin.json" "['token']")
ast_ne "超管签发 token" "" "$ATOKEN"
AUTH=( -H "$H" -H "Authorization: Token $ATOKEN" -H "$J" )

BODY=$(printf '{"username":"%s","password":"%s"}' "$E2E_USER" "$E2E_PWD")
req "买家登录" 200 "$OUT/login_user.json" -X POST "$BASE/api/auth/login/" -H "$H" -H "$J" -d "$BODY"
UTOKEN=$(jget "$OUT/login_user.json" "['token']")
ast_ne "买家签发 token" "" "$UTOKEN"
UAUTH=( -H "$H" -H "Authorization: Token $UTOKEN" -H "$J" )

req "买家访问我的商品 403" 403 "$OUT/u_mp.json" "${UAUTH[@]}" "$BASE/api/merchant/products/"
req "买家访问我的订单 403" 403 "$OUT/u_mo.json" "${UAUTH[@]}" "$BASE/api/merchant/orders/"
req "买家访问我的结算单 403" 403 "$OUT/u_ms.json" "${UAUTH[@]}" "$BASE/api/merchant/settlements/"
req "买家开通账号 403" 403 "$OUT/u_ac.json" "${UAUTH[@]}" -X POST "$BASE/api/merchants/1/account/" -d '{"username":"x","password":"123456"}'
req "超管工作台通行(全键)" 200 "$OUT/a_mp.json" "${AUTH[@]}" "$BASE/api/merchant/products/"
ast_eq "超管无归属商品 count=0" "0" "$(jget "$OUT/a_mp.json" "['count']")"

echo "== 2. 入驻商 + 主理人账号 =="
BODY='{"name":"P4E5E 甲入驻商","contact_name":"张三","phone":"13800000001"}'
req "创建甲" 201 "$OUT/m1.json" "${AUTH[@]}" -X POST "$BASE/api/merchants/create/" -d "$BODY"
M1_ID=$(jget "$OUT/m1.json" "['id']")
req "通过甲" 200 "$OUT/m1a.json" "${AUTH[@]}" -X POST "$BASE/api/merchants/$M1_ID/approve/" -d '{}'
BODY='{"name":"P4E5E 乙入驻商","contact_name":"李四","phone":"13800000002"}'
req "创建乙" 201 "$OUT/m2.json" "${AUTH[@]}" -X POST "$BASE/api/merchants/create/" -d "$BODY"
M2_ID=$(jget "$OUT/m2.json" "['id']")
req "通过乙" 200 "$OUT/m2a.json" "${AUTH[@]}" -X POST "$BASE/api/merchants/$M2_ID/approve/" -d '{}'
BODY='{"name":"P4E5E 丙入驻商","contact_name":"王五","phone":"13800000003"}'
req "创建丙" 201 "$OUT/m3.json" "${AUTH[@]}" -X POST "$BASE/api/merchants/create/" -d "$BODY"
M3_ID=$(jget "$OUT/m3.json" "['id']")
req "通过丙" 200 "$OUT/m3a.json" "${AUTH[@]}" -X POST "$BASE/api/merchants/$M3_ID/approve/" -d '{}'
BODY='{"name":"P4E5E 丁入驻商","contact_name":"赵六","phone":"13800000004"}'
req "创建丁(不通过)" 201 "$OUT/m4.json" "${AUTH[@]}" -X POST "$BASE/api/merchants/create/" -d "$BODY"
M4_ID=$(jget "$OUT/m4.json" "['id']")

# 甲开通主理人账号 → 201（预清理已删除历史账号，双跑一致）
BODY=$(printf '{"username":"p4e5e_bossa","password":"%s"}' "$E2E_PWD")
req "甲开通账号 201" 201 "$OUT/ac1.json" "${AUTH[@]}" -X POST "$BASE/api/merchants/$M1_ID/account/" -d "$BODY"
ast_eq "账号已开通" "True" "$(jhas "$OUT/ac1.json" '账号已开通')"
ast_eq "created=true" "True" "$(jget "$OUT/ac1.json" "['created']")"
# 重置（同用户名=改密）→ 200
req "甲重置账号 200" 200 "$OUT/ac1r.json" "${AUTH[@]}" -X POST "$BASE/api/merchants/$M1_ID/account/" -d "$BODY"
ast_eq "账号信息已更新" "True" "$(jhas "$OUT/ac1r.json" '账号信息已更新')"
ast_eq "created=false" "False" "$(jget "$OUT/ac1r.json" "['created']")"
# 待审核入驻商 → 400
BODY=$(printf '{"username":"p4e5e_bossd","password":"%s"}' "$E2E_PWD")
req "丁未通过开通 400" 400 "$OUT/ac4.json" "${AUTH[@]}" -X POST "$BASE/api/merchants/$M4_ID/account/" -d "$BODY"
ast_eq "报未通过审核" "True" "$(jhas "$OUT/ac4.json" '审核')"
# 短密码 → 400
req "短密码 400" 400 "$OUT/ac1s.json" "${AUTH[@]}" -X POST "$BASE/api/merchants/$M1_ID/account/" -d '{"username":"p4e5e_bossa","password":"123"}'
# 用户名冲突（甲已占用）→ 400
BODY=$(printf '{"username":"p4e5e_bossa","password":"%s"}' "$E2E_PWD")
req "乙用户名冲突 400" 400 "$OUT/ac2c.json" "${AUTH[@]}" -X POST "$BASE/api/merchants/$M2_ID/account/" -d "$BODY"
ast_eq "报已被占用" "True" "$(jhas "$OUT/ac2c.json" '已被占用')"
# 乙/丙正常开通
BODY=$(printf '{"username":"p4e5e_bossb","password":"%s"}' "$E2E_PWD")
req "乙开通账号" 201 "$OUT/ac2.json" "${AUTH[@]}" -X POST "$BASE/api/merchants/$M2_ID/account/" -d "$BODY"
BODY=$(printf '{"username":"p4e5e_bossc","password":"%s"}' "$E2E_PWD")
req "丙开通账号" 201 "$OUT/ac3.json" "${AUTH[@]}" -X POST "$BASE/api/merchants/$M3_ID/account/" -d "$BODY"
# owner_username 回显
req "甲详情" 200 "$OUT/m1d.json" "${AUTH[@]}" "$BASE/api/merchants/$M1_ID/"
ast_eq "owner_username 回显" "p4e5e_bossa" "$(jget "$OUT/m1d.json" "['owner_username']")"

# 主理人登录
BODY=$(printf '{"username":"p4e5e_bossa","password":"%s"}' "$E2E_PWD")
req "甲主理人登录" 200 "$OUT/login_ba.json" -X POST "$BASE/api/auth/login/" -H "$H" -H "$J" -d "$BODY"
BTOKEN_A=$(jget "$OUT/login_ba.json" "['token']")
ast_ne "甲主理人 token" "" "$BTOKEN_A"
BAUTH=( -H "$H" -H "Authorization: Token $BTOKEN_A" -H "$J" )
BODY=$(printf '{"username":"p4e5e_bossb","password":"%s"}' "$E2E_PWD")
req "乙主理人登录" 200 "$OUT/login_bb.json" -X POST "$BASE/api/auth/login/" -H "$H" -H "$J" -d "$BODY"
BTOKEN_B=$(jget "$OUT/login_bb.json" "['token']")
BBUTH=( -H "$H" -H "Authorization: Token $BTOKEN_B" -H "$J" )
BODY=$(printf '{"username":"p4e5e_bossc","password":"%s"}' "$E2E_PWD")
req "丙主理人登录" 200 "$OUT/login_bc.json" -X POST "$BASE/api/auth/login/" -H "$H" -H "$J" -d "$BODY"
BTOKEN_C=$(jget "$OUT/login_bc.json" "['token']")
CAUTH=( -H "$H" -H "Authorization: Token $BTOKEN_C" -H "$J" )

# RBAC 键与数据范围（shell 核验：merchant_owner 仅 merchant:* + self）
RBAC=$("$PY" "$BACK_DIR/manage.py" shell -c "
from django.contrib.auth import get_user_model
from roles.services import user_permission_keys, user_data_scope
o = get_user_model().objects.get(username='p4e5e_bossa')
k = user_permission_keys(o)
print('RBAC %s|%s|%s|%s' % (
    'merchant:product:view' in k, 'merchant:order:ship' in k,
    'mall:order:view' in k, user_data_scope(o)))" 2>&1 | grep RBAC | tail -1)
ast_eq "主理人键/范围" "RBAC True|True|False|self" "$RBAC"

echo "== 3. 菜单下发（主理人视角） =="
req "主理人菜单树" 200 "$OUT/menu.json" "${BAUTH[@]}" "$BASE/api/roles/menus/mine/"
MENU_CHK=$("$PY" -c "
import json
d = json.load(open('$OUT/menu.json'))
routes = []
def walk(ns):
    for n in ns:
        routes.append(n['route_path'])
        walk(n.get('children') or [])
walk(d['results'])
keys = d['permission_keys']
print('%s|%s|%s|%s' % (
    '/merchant/products' in routes and '/merchant/orders' in routes and '/merchant/settlements' in routes,
    '/orders' not in routes and '/products' not in routes and '/settlement' not in routes,
    all(k.startswith('merchant:') for k in keys) and 'merchant:order:ship' in keys,
    d['data_scope']))" 2>/dev/null)
ast_eq "菜单/键/范围" "True|True|True|self" "$MENU_CHK"

echo "== 4. 我的商品 =="
WID=$("$PY" "$BACK_DIR/manage.py" shell -c "
from warehouse.models import Warehouse
print(Warehouse.objects.filter(is_active=True).order_by('-is_default','id').first().id)" 2>&1 | tail -1)
ast_ne "默认仓库ID" "" "$WID"

# create_product 名称 标题 价格 输出前缀 状态
create_product(){
  local name=$1 title=$2 price=$3 file=$4 status=$5
  local body pid sid sbody q
  body=$(printf '{"title":"%s","content":"<p>E2E</p>","status":"%s","price":"%s"}' "$title" "$status" "$price")
  req "$name" 201 "$OUT/$file.json" "${AUTH[@]}" -X POST "$BASE/api/products/create/" -d "$body"
  pid=$(jget "$OUT/$file.json" "['id']")
  req "$name 详情" 200 "$OUT/$file-d.json" "${AUTH[@]}" "$BASE/api/products/$pid/"
  sid=$(jget "$OUT/$file-d.json" "['skus'][0]['id']")
  sbody=$(printf '{"sku_id":%s,"warehouse_id":%s,"change_quantity":100,"remark":"P4E5E 期初"}' "$sid" "$WID")
  req "$name 库存100" 200 "$OUT/$file-st.json" "${AUTH[@]}" -X POST "$BASE/api/warehouse/goods/adjust/" -d "$sbody"
  q=$(jget "$OUT/$file-st.json" "['quantity']")
  ast_eq "$name 库存落账" "100" "$q"
  eval "PID_$file=$pid"
  eval "SKU_$file=$sid"
}

create_product "创建甲商品A(已发布)" "P4E5E-MA 甲商品A" "40.00" pa published
create_product "创建甲商品B(草稿)" "P4E5E-MA 甲商品B" "50.00" pb draft
create_product "创建乙商品(已发布)" "P4E5E-MB 乙商品" "30.00" pc published
create_product "创建丙商品(已发布)" "P4E5E-MC 丙商品" "20.00" pd published

assign_merchant(){
  local pid=$1 mid=$2 name=$3 file=$4
  local body
  body=$(printf '{"product_ids":[%s],"merchant_id":%s}' "$pid" "$mid")
  req "$name" 200 "$OUT/$file.json" "${AUTH[@]}" -X POST "$BASE/api/merchants/assign-products/" -d "$body"
}
assign_merchant "$PID_pa" "$M1_ID" "甲商品A归甲" as1
assign_merchant "$PID_pb" "$M1_ID" "甲商品B归甲" as2
assign_merchant "$PID_pc" "$M2_ID" "乙商品归乙" as3
assign_merchant "$PID_pd" "$M3_ID" "丙商品归丙" as4

req "甲商品列表" 200 "$OUT/mp_a.json" "${BAUTH[@]}" "$BASE/api/merchant/products/?page_size=50"
ast_eq "甲 count=2" "2" "$(jget "$OUT/mp_a.json" "['count']")"
PL_A=$("$PY" -c "
import json
d = json.load(open('$OUT/mp_a.json'))['results']
ids = sorted(r['id'] for r in d)
print('%s|%s' % (ids == sorted([$PID_pa, $PID_pb]),
                 all(r['merchant_name'] == 'P4E5E 甲入驻商' for r in d)))" 2>/dev/null)
ast_eq "甲列表=甲商品且归属正确" "True|True" "$PL_A"
req "乙商品列表" 200 "$OUT/mp_b.json" "${BBUTH[@]}" "$BASE/api/merchant/products/?page_size=50"
ast_eq "乙 count=1" "1" "$(jget "$OUT/mp_b.json" "['count']")"
ast_eq "乙列表不含甲商品" "True" "$("$PY" -c "
import json
d = json.load(open('$OUT/mp_b.json'))['results']
print(all(r['id'] != $PID_pa for r in d))" 2>/dev/null)"

req "搜索甲商品A" 200 "$OUT/mp_q.json" "${BAUTH[@]}" "$BASE/api/merchant/products/?search=%E7%94%B2%E5%95%86%E5%93%81A"
ast_eq "搜索 count=1" "1" "$(jget "$OUT/mp_q.json" "['count']")"

# 上架/下架（已发布商品）
req "甲上架PA1" 200 "$OUT/sh1.json" "${BAUTH[@]}" -X PUT "$BASE/api/merchant/products/$PID_pa/shelf/" -d '{"status":"on_sale"}'
ast_eq "PA1 on_sale" "on_sale" "$(jget "$OUT/sh1.json" "['listing_status']")"
req "在售筛选 count=1" 200 "$OUT/mp_on.json" "${BAUTH[@]}" "$BASE/api/merchant/products/?listing_status=on_sale"
ast_eq "在售 count=1" "1" "$(jget "$OUT/mp_on.json" "['count']")"
req "甲下架PA1" 200 "$OUT/sh2.json" "${BAUTH[@]}" -X PUT "$BASE/api/merchant/products/$PID_pa/shelf/" -d '{"status":"off_sale"}'
ast_eq "PA1 off_sale" "off_sale" "$(jget "$OUT/sh2.json" "['listing_status']")"
# 重新上架（恢复在售，供后续下单；listing 门禁要求 published+on_sale 双条件）
req "甲重新上架PA1" 200 "$OUT/sh2r.json" "${BAUTH[@]}" -X PUT "$BASE/api/merchant/products/$PID_pa/shelf/" -d '{"status":"on_sale"}'
ast_eq "PA1 恢复在售" "on_sale" "$(jget "$OUT/sh2r.json" "['listing_status']")"
# 草稿不可上架 → 400
req "草稿上架 400" 400 "$OUT/sh3.json" "${BAUTH[@]}" -X PUT "$BASE/api/merchant/products/$PID_pb/shelf/" -d '{"status":"on_sale"}'
# 非法状态 → 400
req "非法状态 400" 400 "$OUT/sh4.json" "${BAUTH[@]}" -X PUT "$BASE/api/merchant/products/$PID_pa/shelf/" -d '{"status":"x"}'
# 他人商品 → 404（乙操作甲商品 / 甲操作乙商品）
req "乙操作甲商品 404" 404 "$OUT/sh5.json" "${BBUTH[@]}" -X PUT "$BASE/api/merchant/products/$PID_pa/shelf/" -d '{"status":"on_sale"}'
req "甲操作乙商品 404" 404 "$OUT/sh6.json" "${BAUTH[@]}" -X PUT "$BASE/api/merchant/products/$PID_pc/shelf/" -d '{"status":"on_sale"}'
# 买家无 shelf 键 → 403
req "买家上架 403" 403 "$OUT/sh7.json" "${UAUTH[@]}" -X PUT "$BASE/api/merchant/products/$PID_pa/shelf/" -d '{"status":"on_sale"}'

echo "== 5. 我的订单 =="
RECEIVER='{"name":"张三","phone":"13800000000","province":"北京市","city":"北京市","district":"朝阳区","detail":"望京SOHO T1","postal_code":"100102"}'

# compute buy_order 输出文件 商品ID SKU ID 数量 备注 → 返回 OID_/ONO_
buy_order(){
  local file=$1 pid=$2 sku=$3 qty=$4 note=$5
  local body oid ono
  body=$(printf '{"items":[{"product_id":%s,"sku_id":%s,"quantity":%s}],"receiver":%s,"channel_code":"mall","order_type":"product","payment_method":"alipay","notes":"P4E5E %s"}' "$pid" "$sku" "$qty" "$RECEIVER" "$note")
  req "买家创建订单($note)" 201 "$OUT/o_$file.json" "${UAUTH[@]}" -X POST "$BASE/api/orders/create/" -d "$body"
  oid=$(jget "$OUT/o_$file.json" "['id']")
  ono=$(jget "$OUT/o_$file.json" "['order_number']")
  eval "OID_$file=$oid"
  eval "ONO_$file=$ono"
}

buy_order oa "$PID_pa" "$SKU_pa" 1 OA1
# 单商家订单自动归属甲（P4-3 拆单规则）
req "订单归属甲" 200 "$OUT/o_oa_d.json" "${AUTH[@]}" "$BASE/api/orders/$OID_oa/"
ast_eq "order.merchant=甲" "True" "$(jhas "$OUT/o_oa_d.json" 'P4E5E 甲入驻商')"

req "甲订单列表" 200 "$OUT/mo_a.json" "${BAUTH[@]}" "$BASE/api/merchant/orders/?page_size=50"
ast_eq "甲订单 count=1" "1" "$(jget "$OUT/mo_a.json" "['count']")"
ast_eq "含OA1" "True" "$(jhas "$OUT/mo_a.json" "$ONO_oa")"
req "乙订单列表" 200 "$OUT/mo_b.json" "${BBUTH[@]}" "$BASE/api/merchant/orders/?page_size=50"
ast_eq "乙订单 count=0" "0" "$(jget "$OUT/mo_b.json" "['count']")"

# 跨商户确认 → 404
req "乙确认甲订单 404" 404 "$OUT/mo_bc.json" "${BBUTH[@]}" -X POST "$BASE/api/merchant/orders/$OID_oa/confirm/"
# 甲确认 → confirmed；重复确认 → 400
req "甲确认OA1" 200 "$OUT/mo_c1.json" "${BAUTH[@]}" -X POST "$BASE/api/merchant/orders/$OID_oa/confirm/"
ast_eq "OA1 confirmed" "confirmed" "$(jget "$OUT/mo_c1.json" "['status']")"
req "甲重复确认 400" 400 "$OUT/mo_c2.json" "${BAUTH[@]}" -X POST "$BASE/api/merchant/orders/$OID_oa/confirm/"
# 甲发货 → shipped
req "甲发货OA1" 200 "$OUT/mo_s1.json" "${BAUTH[@]}" -X POST "$BASE/api/merchant/orders/$OID_oa/ship/" -d '{"remark":"E2E 发货"}'
ast_eq "OA1 shipped" "shipped" "$(jget "$OUT/mo_s1.json" "['status']")"
# 买家确认收货 → delivered（履约链路闭环，触发结算台账）
req "买家收货OA1" 200 "$OUT/mo_d1.json" "${UAUTH[@]}" -X PUT "$BASE/api/orders/$OID_oa/complete/" -d '{}'
ast_eq "OA1 delivered" "delivered" "$(jget "$OUT/mo_d1.json" "['status']")"

# 订单行级加固：主理/买家可读，他商 404，无平台键且非归属者流转 403
req "甲读平台订单 200" 200 "$OUT/mo_ra.json" "${BAUTH[@]}" "$BASE/api/orders/$OID_oa/"
req "乙读甲订单 404" 404 "$OUT/mo_rb.json" "${BBUTH[@]}" "$BASE/api/orders/$OID_oa/"
req "买家读自己订单 200" 200 "$OUT/mo_ru.json" "${UAUTH[@]}" "$BASE/api/orders/$OID_oa/"
req "乙对甲订单流转 403" 403 "$OUT/mo_tb.json" "${BBUTH[@]}" -X PUT "$BASE/api/orders/$OID_oa/transition/" -d '{"status":"refunded"}'

# 停用商户：读 200 / 写 403
buy_order oc "$PID_pd" "$SKU_pd" 1 OC1
req "停用前丙读订单 200" 200 "$OUT/mo_c0.json" "${CAUTH[@]}" "$BASE/api/merchant/orders/"
ast_eq "丙订单 count=1" "1" "$(jget "$OUT/mo_c0.json" "['count']")"
req "停用丙" 200 "$OUT/m3s.json" "${AUTH[@]}" -X POST "$BASE/api/merchants/$M3_ID/suspend/" -d '{}'
req "停用后丙读订单 200" 200 "$OUT/mo_c1l.json" "${CAUTH[@]}" "$BASE/api/merchant/orders/"
req "停用后丙确认 403" 403 "$OUT/mo_cc.json" "${CAUTH[@]}" -X POST "$BASE/api/merchant/orders/$OID_oc/confirm/"
ast_eq "报停用不可操作" "True" "$(jhas "$OUT/mo_cc.json" '不可操作')"

echo "== 6. 我的结算单 =="
BODY=$(printf '{"merchant_id":%s,"period_start":"%s","period_end":"%s","notes":"E2E P4E5E 甲"}' "$M1_ID" "$TODAY" "$TODAY")
req "生成甲结算单" 201 "$OUT/st1.json" "${AUTH[@]}" -X POST "$BASE/api/settlement/settlements/generate/" -d "$BODY"
ST1_ID=$(jget "$OUT/st1.json" "['id']")
ST1_NO=$(jget "$OUT/st1.json" "['number']")
ast_eq "甲销售额 40.00" "40.00" "$(jget "$OUT/st1.json" "['total_sales']")"
ast_eq "甲台账 1 条(收货留痕)" "1" "$("$PY" -c "import json;print(len(json.load(open('$OUT/st1.json'))['entries']))" 2>/dev/null)"

req "甲结算单列表" 200 "$OUT/ms_a.json" "${BAUTH[@]}" "$BASE/api/merchant/settlements/?page_size=50"
ast_eq "甲结算 count=1" "1" "$(jget "$OUT/ms_a.json" "['count']")"
ast_eq "含单号" "True" "$(jhas "$OUT/ms_a.json" "$ST1_NO")"
req "甲结算详情" 200 "$OUT/ms_ad.json" "${BAUTH[@]}" "$BASE/api/merchant/settlements/$ST1_ID/"
ast_eq "详情单号一致" "$ST1_NO" "$(jget "$OUT/ms_ad.json" "['number']")"
ast_eq "详情台账=OA1" "True" "$("$PY" -c "
import json
d = json.load(open('$OUT/ms_ad.json'))
print(d['entries'][0]['order_number'] == '$ONO_oa' and d['entries'][0]['type'] == 'sale')" 2>/dev/null)"
req "乙结算列表 count=0" 200 "$OUT/ms_b.json" "${BBUTH[@]}" "$BASE/api/merchant/settlements/"
ast_eq "乙结算 count=0" "0" "$(jget "$OUT/ms_b.json" "['count']")"
req "乙查甲结算详情 404" 404 "$OUT/ms_bd.json" "${BBUTH[@]}" "$BASE/api/merchant/settlements/$ST1_ID/"

echo "== 7. 终清理与核验 =="
cleanup_all
REMAIN=$("$PY" "$BACK_DIR/manage.py" shell -c "
from django.contrib.auth import get_user_model
from merchants.models import Merchant
from settlement.models import Settlement, SettlementEntry
from products.models import Product
from orders.models import Order
n = (get_user_model().objects.filter(username__startswith='p4e5e').count()
     + Merchant.objects.filter(name__startswith='P4E5E').count()
     + Settlement.objects.filter(merchant__name__startswith='P4E5E').count()
     + SettlementEntry.objects.filter(merchant__name__startswith='P4E5E').count()
     + Product.objects.filter(slug__startswith='p4e5e').count()
     + Order.objects.filter(notes__contains='P4E5E').count())
print('REMAIN %d' % n)
" 2>&1 | grep REMAIN | tail -1)
ast_eq "测试数据已清空" "REMAIN 0" "$REMAIN"

echo
echo "========================================"
echo "P4-5 E2E 结果：PASS=$PASS FAIL=$FAIL"
echo "========================================"
[ "$FAIL" -eq 0 ]
