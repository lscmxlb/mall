#!/bin/bash
# P4-3 订单自动拆单全链路 E2E（D8：多商家购物车下单 → 主单容器 + 按商家子单履约）
#
# 覆盖 10 组场景（共 80+ 断言）：
#   0  预清理 + 用户/优惠券重建（P4S3E2E 前缀：超管 + 买家，可重复执行）
#   1  登录（超管 / 买家）
#   2  夹具：2 入驻商 + 3 商品（自营/甲/乙，含默认 SKU 与库存）+ 归属分配
#   3  单商家订单不拆单：创建（sale_lock）→ 取消释放（sale_unlock）
#   4  多商家订单自动拆单：3 组子单 + 优惠券按组比例分摊（末组吸尾差）
#   5  详情/列表契约：主单详情拍平商品 + sub_orders；C 端只见主单，管理端可见子单
#   6  支付主单级联：子单一并确认出库（sale_out）；子单禁单独支付/取消（400）
#   7  履约聚合：子单齐步 shipped/delivered → 主单聚合推进
#   8  取消主单连带子单（sale_unlock 按子单号落账）
#   9  退款主单连带子单（售后退货全链 → refund_in 按子单号落账）
#   10 终清理与核验（REMAIN 0）
#
# 用法（测试账号密码脚本内随机生成，只存变量、不落仓库）：
#   bash back/docs/test/p4_3_split_e2e.sh
#
# 前置：后端运行于 127.0.0.1:8020（租户 #1 = localhost）。
# 说明：开始与结束均清理 P4S3E2E 前缀数据；中途失败可重跑；连续两次运行结果一致（幂等）。
# 兼容：macOS 自带 bash 3.2——请求体先写入变量，命令替换内不嵌套转义引号。

set -u

BASE=${BASE:-http://127.0.0.1:8020}
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
BACK_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
PY="$BACK_DIR/.venv/bin/python"
OUT=${OUT:-/tmp/p4_3_e2e_out}
rm -rf "$OUT" && mkdir -p "$OUT"

E2E_ADMIN=p4s3e2e_admin
E2E_USER=p4s3e2e_user
E2E_PWD=$("$PY" -c 'import secrets;print(secrets.token_urlsafe(12))')
export P4S3E2E_PWD="$E2E_PWD"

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

# 清理 P4S3E2E 前缀数据（租户平面=default；订单先删，商品有 PROTECT 约束）
cleanup_all(){
  "$PY" "$BACK_DIR/manage.py" shell -c "
from django.contrib.auth import get_user_model
from merchants.models import Merchant
from products.models import Product
from orders.models import Order, OrderItem
from warehouse.models import StockMovement, WarehouseGoods
from coupon.models import Coupon
ids = set(Order.objects.filter(notes__contains='P4S3E2E').values_list('id', flat=True))
ids |= set(OrderItem.objects.filter(product__slug__startswith='p4s3e2e').values_list('order_id', flat=True))
ids |= set(Order.objects.filter(parent_order_id__in=ids).values_list('id', flat=True))
no, _ = Order.objects.filter(id__in=ids).delete()
nm, _ = Merchant.objects.filter(name__startswith='P4S3E2E').delete()
ng, _ = StockMovement.objects.filter(sku__product__slug__startswith='p4s3e2e').delete()
nw, _ = WarehouseGoods.objects.filter(product__slug__startswith='p4s3e2e').delete()
nc, _ = Coupon.objects.filter(code__startswith='P4S3E2E').delete()
np, _ = Product.objects.filter(slug__startswith='p4s3e2e').delete()
nu, _ = get_user_model().objects.filter(username__in=['p4s3e2e_admin', 'p4s3e2e_user']).delete()
print('CLEANUP orders=%d merchants=%d movements=%d goods=%d coupons=%d products=%d users=%d' % (no, nm, ng, nw, nc, np, nu))
" 2>&1 | grep CLEANUP | tail -1
}

# 重建用户（超管 + 买家，随机密码）+ 买家优惠券（满减 6 元，用于分摊校验）
create_fixtures(){
  "$PY" "$BACK_DIR/manage.py" shell -c "
import os
from decimal import Decimal
from datetime import timedelta
from django.utils import timezone
from django.contrib.auth import get_user_model
from coupon.models import Coupon, CouponUser
from warehouse.models import Warehouse
U = get_user_model()
users = {}
for name, is_super in (('p4s3e2e_admin', True), ('p4s3e2e_user', False)):
    u = U.objects.filter(username=name).first()
    if u is None:
        u = U.objects.create_user(username=name, password=os.environ['P4S3E2E_PWD'])
    else:
        u.set_password(os.environ['P4S3E2E_PWD'])
    u.is_superuser = is_super
    u.is_staff = is_super
    u.save()
    users[name] = u
now = timezone.now()
c = Coupon.objects.create(
    name='P4S3E2E 满减6元', code='P4S3E2E-C6', type='discount', value=Decimal('6.00'),
    min_order_amount=Decimal('0'), status='active',
    start_at=now - timedelta(days=1), end_at=now + timedelta(days=30))
cu = CouponUser.objects.create(user=users['p4s3e2e_user'], coupon=c)
wh = Warehouse.objects.filter(is_active=True).order_by('-is_default', 'id').first()
print('FIXTURES coupon=%d coupon_user=%d warehouse=%d' % (c.id, cu.id, wh.id))
" 2>&1 | grep FIXTURES | tail -1
}

echo "== 0. 预清理 + 用户/优惠券重建 =="
cleanup_all
FIXTURES=$(create_fixtures)
echo "  $FIXTURES"
COUPON_USER_ID=$(echo "$FIXTURES" | sed -n 's/.*coupon_user=\([0-9]*\).*/\1/p')
WID=$(echo "$FIXTURES" | sed -n 's/.*warehouse=\([0-9]*\).*/\1/p')
ast_ne "优惠券ID" "" "$COUPON_USER_ID"
ast_ne "默认仓库ID" "" "$WID"

echo "== 1. 登录 =="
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

echo "== 2. 夹具：入驻商 + 商品 + 归属 + 库存 =="
BODY='{"name":"P4S3E2E 甲入驻商","contact_name":"张三","phone":"13800000001"}'
req "创建入驻商甲" 201 "$OUT/m1.json" "${AUTH[@]}" -X POST "$BASE/api/merchants/create/" -d "$BODY"
M1_ID=$(jget "$OUT/m1.json" "['id']")
req "审核通过甲" 200 "$OUT/m1a.json" "${AUTH[@]}" -X POST "$BASE/api/merchants/$M1_ID/approve/" -d '{}'
ast_eq "甲状态 approved" "approved" "$(jget "$OUT/m1a.json" "['status']")"
BODY='{"name":"P4S3E2E 乙入驻商","contact_name":"李四","phone":"13800000002"}'
req "创建入驻商乙" 201 "$OUT/m2.json" "${AUTH[@]}" -X POST "$BASE/api/merchants/create/" -d "$BODY"
M2_ID=$(jget "$OUT/m2.json" "['id']")
req "审核通过乙" 200 "$OUT/m2a.json" "${AUTH[@]}" -X POST "$BASE/api/merchants/$M2_ID/approve/" -d '{}'

create_product(){
  local name=$1 title=$2 price=$3 file=$4
  local body
  body=$(printf '{"title":"%s","content":"<p>E2E</p>","status":"published","price":"%s"}' "$title" "$price")
  req "$name" 201 "$OUT/$file.json" "${AUTH[@]}" -X POST "$BASE/api/products/create/" -d "$body"
  local pid
  pid=$(jget "$OUT/$file.json" "['id']")
  req "$name 详情" 200 "$OUT/$file-d.json" "${AUTH[@]}" "$BASE/api/products/$pid/"
  local sid
  sid=$(jget "$OUT/$file-d.json" "['skus'][0]['id']")
  local sbody
  sbody=$(printf '{"sku_id":%s,"warehouse_id":%s,"change_quantity":100,"remark":"P4S3E2E 期初"}' "$sid" "$WID")
  req "$name 库存100" 200 "$OUT/$file-st.json" "${AUTH[@]}" -X POST "$BASE/api/warehouse/goods/adjust/" -d "$sbody"
  local q
  q=$(jget "$OUT/$file-st.json" "['quantity']")
  ast_eq "$name 库存落账" "100" "$q"
  eval "PID_$file=$pid; SKU_$file=$sid"
}

create_product "创建自营商品" "P4S3E2E Self Product 自营商品" "10.00" sp
create_product "创建甲商品" "P4S3E2E-MA 甲商品" "20.00" pa
create_product "创建乙商品" "P4S3E2E-MB 乙商品" "30.00" pb

BODY=$(printf '{"product_ids":[%s],"merchant_id":%s}' "$PID_pa" "$M1_ID")
req "甲商品归属甲" 200 "$OUT/as1.json" "${AUTH[@]}" -X POST "$BASE/api/merchants/assign-products/" -d "$BODY"
ast_eq "归属甲 changed=1" "1" "$(jget "$OUT/as1.json" "['changed']")"
BODY=$(printf '{"product_ids":[%s],"merchant_id":%s}' "$PID_pb" "$M2_ID")
req "乙商品归属乙" 200 "$OUT/as2.json" "${AUTH[@]}" -X POST "$BASE/api/merchants/assign-products/" -d "$BODY"
req "自营商品归属不变" 200 "$OUT/pd_sp.json" "${AUTH[@]}" "$BASE/api/products/$PID_sp/"
ast_eq "自营 merchant_name 空" "True" "$("$PY" -c "import json;print(json.load(open('$OUT/pd_sp.json'))['merchant_name'] is None)" 2>/dev/null)"

RECEIVER='{"name":"张三","phone":"13800000000","province":"北京市","city":"北京市","district":"朝阳区","detail":"望京SOHO T1","postal_code":"100102"}'

echo "== 3. 单商家订单不拆单 =="
BODY=$(printf '{"items":[{"product_id":%s,"sku_id":%s,"quantity":1}],"receiver":%s,"channel_code":"mall","order_type":"product","payment_method":"alipay","notes":"P4S3E2E 单商家"}' "$PID_pa" "$SKU_pa" "$RECEIVER")
req "创建单商家订单 201" 201 "$OUT/o_single.json" "${UAUTH[@]}" -X POST "$BASE/api/orders/create/" -d "$BODY"
OS_ID=$(jget "$OUT/o_single.json" "['id']")
OS_NO=$(jget "$OUT/o_single.json" "['order_number']")
ast_ne "订单号" "" "$OS_NO"
ast_eq "未拆单 sub_orders 空" "0" "$("$PY" -c "import json;print(len(json.load(open('$OUT/o_single.json'))['sub_orders']))" 2>/dev/null)"
ast_eq "未拆单 parent 空" "None" "$(jget "$OUT/o_single.json" "['parent_order_id']")"
ast_eq "商品未拍平(自有 items)" "1" "$("$PY" -c "import json;print(len(json.load(open('$OUT/o_single.json'))['items']))" 2>/dev/null)"
req "下单锁定流水" 200 "$OUT/mv_s1.json" "${AUTH[@]}" "$BASE/api/warehouse/movements/?sku_id=$SKU_pa"
ast_eq "lock biz_type" "sale_lock" "$(jget "$OUT/mv_s1.json" "['results'][0]['biz_type']")"
ast_eq "lock biz_ref=订单号" "$OS_NO" "$(jget "$OUT/mv_s1.json" "['results'][0]['biz_ref']")"
req "取消单商家订单" 200 "$OUT/o_single_c.json" "${UAUTH[@]}" -X PUT "$BASE/api/orders/$OS_ID/cancel/" -d '{"reason":"E2E"}'
ast_eq "取消后状态" "cancelled" "$(jget "$OUT/o_single_c.json" "['status']")"
req "取消释放流水" 200 "$OUT/mv_s2.json" "${AUTH[@]}" "$BASE/api/warehouse/movements/?sku_id=$SKU_pa"
ast_eq "unlock biz_type" "sale_unlock" "$(jget "$OUT/mv_s2.json" "['results'][0]['biz_type']")"
ast_eq "unlock biz_ref=订单号" "$OS_NO" "$(jget "$OUT/mv_s2.json" "['results'][0]['biz_ref']")"

echo "== 4. 多商家订单自动拆单（3 组 + 优惠券分摊） =="
BODY=$(printf '{"items":[{"product_id":%s,"sku_id":%s,"quantity":1},{"product_id":%s,"sku_id":%s,"quantity":1},{"product_id":%s,"sku_id":%s,"quantity":1}],"receiver":%s,"channel_code":"mall","order_type":"product","payment_method":"alipay","coupon_user_id":%s,"notes":"P4S3E2E 多商家"}' "$PID_sp" "$SKU_sp" "$PID_pa" "$SKU_pa" "$PID_pb" "$SKU_pb" "$RECEIVER" "$COUPON_USER_ID")
req "创建多商家订单 201" 201 "$OUT/o_split.json" "${UAUTH[@]}" -X POST "$BASE/api/orders/create/" -d "$BODY"
OM_ID=$(jget "$OUT/o_split.json" "['id']")
OM_NO=$(jget "$OUT/o_split.json" "['order_number']")
ast_ne "主单 ID" "" "$OM_ID"
ast_eq "主单总额 60.00" "60.00" "$(jget "$OUT/o_split.json" "['total_amount']")"
ast_eq "主单优惠 6.00" "6.00" "$(jget "$OUT/o_split.json" "['discount_amount']")"
ast_eq "主单应付 54.00" "54.00" "$(jget "$OUT/o_split.json" "['final_amount']")"
ast_eq "主单无归属(容器)" "True" "$("$PY" -c "import json;print(json.load(open('$OUT/o_split.json'))['merchant'] is None)" 2>/dev/null)"
ast_eq "子单数=3" "3" "$("$PY" -c "import json;print(len(json.load(open('$OUT/o_split.json'))['sub_orders']))" 2>/dev/null)"
ast_eq "子单1=自营" "自营" "$(jget "$OUT/o_split.json" "['sub_orders'][0]['merchant_name']")"
ast_eq "子单2=甲" "P4S3E2E 甲入驻商" "$(jget "$OUT/o_split.json" "['sub_orders'][1]['merchant_name']")"
ast_eq "子单3=乙" "P4S3E2E 乙入驻商" "$(jget "$OUT/o_split.json" "['sub_orders'][2]['merchant_name']")"
ast_eq "自营子单应付 9.00" "9.00" "$(jget "$OUT/o_split.json" "['sub_orders'][0]['final_amount']")"
ast_eq "甲子单应付 18.00" "18.00" "$(jget "$OUT/o_split.json" "['sub_orders'][1]['final_amount']")"
ast_eq "乙子单应付 27.00" "27.00" "$(jget "$OUT/o_split.json" "['sub_orders'][2]['final_amount']")"
ast_eq "自营子单折扣 1.00" "1.00" "$(jget "$OUT/o_split.json" "['sub_orders'][0]['discount_amount']")"
ast_eq "甲子单折扣 2.00" "2.00" "$(jget "$OUT/o_split.json" "['sub_orders'][1]['discount_amount']")"
ast_eq "乙子单折扣 3.00(吸尾差)" "3.00" "$(jget "$OUT/o_split.json" "['sub_orders'][2]['discount_amount']")"
ast_eq "拍平商品数=3" "3" "$("$PY" -c "import json;print(len(json.load(open('$OUT/o_split.json'))['items']))" 2>/dev/null)"
SUB_S_ID=$(jget "$OUT/o_split.json" "['sub_orders'][0]['id']")
SUB_A_ID=$(jget "$OUT/o_split.json" "['sub_orders'][1]['id']")
SUB_B_ID=$(jget "$OUT/o_split.json" "['sub_orders'][2]['id']")
SUB_S_NO=$(jget "$OUT/o_split.json" "['sub_orders'][0]['order_number']")
SUB_A_NO=$(jget "$OUT/o_split.json" "['sub_orders'][1]['order_number']")
SUB_B_NO=$(jget "$OUT/o_split.json" "['sub_orders'][2]['order_number']")
ast_ne "自营子单号" "" "$SUB_S_NO"
ast_ne "甲子单号" "" "$SUB_A_NO"
ast_ne "乙子单号" "" "$SUB_B_NO"
for tag in "sp:$SKU_sp:$SUB_S_NO" "pa:$SKU_pa:$SUB_A_NO" "pb:$SKU_pb:$SUB_B_NO"; do
  sku=$(echo "$tag" | cut -d: -f2); sref=$(echo "$tag" | cut -d: -f3)
  req "锁定流水($sku)" 200 "$OUT/mv_l_$sku.json" "${AUTH[@]}" "$BASE/api/warehouse/movements/?sku_id=$sku"
  ast_eq "lock biz_type($sku)" "sale_lock" "$(jget "$OUT/mv_l_$sku.json" "['results'][0]['biz_type']")"
  ast_eq "lock biz_ref=子单号($sku)" "$sref" "$(jget "$OUT/mv_l_$sku.json" "['results'][0]['biz_ref']")"
done

echo "== 5. 详情/列表可见性契约 =="
req "主单详情" 200 "$OUT/od.json" "${UAUTH[@]}" "$BASE/api/orders/$OM_ID/"
ast_eq "详情 sub_orders 子单1=自营" "自营" "$(jget "$OUT/od.json" "['sub_orders'][0]['merchant_name']")"
ast_eq "详情 items 拍平=3" "3" "$("$PY" -c "import json;print(len(json.load(open('$OUT/od.json'))['items']))" 2>/dev/null)"
ast_eq "详情 items[0] 自营商品" "P4S3E2E Self Product 自营商品" "$(jget "$OUT/od.json" "['items'][0]['product_name']")"
req "子单详情带 parent" 200 "$OUT/sd.json" "${UAUTH[@]}" "$BASE/api/orders/$SUB_A_ID/"
ast_eq "子单 parent_order_id" "$OM_ID" "$(jget "$OUT/sd.json" "['parent_order_id']")"
ast_eq "子单身份 merchant_id" "$M1_ID" "$(jget "$OUT/sd.json" "['merchant']['id']")"

req "C端订单列表" 200 "$OUT/ol_user.json" "${UAUTH[@]}" "$BASE/api/orders/?page_size=200"
ast_eq "C端含主单" "True" "$("$PY" -c "import json;d=json.load(open('$OUT/ol_user.json'));print(any(o['id']==$OM_ID for o in d['results']))" 2>/dev/null)"
ast_eq "C端不含子单" "False" "$("$PY" -c "import json;d=json.load(open('$OUT/ol_user.json'));print(any(o['id'] in ($SUB_S_ID,$SUB_A_ID,$SUB_B_ID) for o in d['results']))" 2>/dev/null)"
MAIN_ROW=$("$PY" -c "
import json
d = json.load(open('$OUT/ol_user.json'))
row = [o for o in d['results'] if o['id']==$OM_ID][0]
print('%s|%s|%s' % (row['sub_orders_count'], row['items_count'], row['is_sub_order']))
" 2>/dev/null)
ast_eq "主单行 3子单/3件/非子单" "3|3|False" "$MAIN_ROW"

req "管理端按甲筛选" 200 "$OUT/ol_ma.json" "${AUTH[@]}" "$BASE/api/orders/?merchant=$M1_ID&page_size=200"
ast_eq "管理端含甲子单" "True" "$("$PY" -c "import json;d=json.load(open('$OUT/ol_ma.json'));print(any(o['id']==$SUB_A_ID for o in d['results']))" 2>/dev/null)"
SUB_A_ROW=$("$PY" -c "
import json
d = json.load(open('$OUT/ol_ma.json'))
row = [o for o in d['results'] if o['id']==$SUB_A_ID][0]
print('%s|%s' % (row['parent_order_id'], row['is_sub_order']))
" 2>/dev/null)
ast_eq "甲子单行 parent/is_sub" "$OM_ID|True" "$SUB_A_ROW"

echo "== 6. 支付主单级联 + 子单守卫 =="
req "子单单独支付 400" 400 "$OUT/gp.json" "${UAUTH[@]}" -X POST "$BASE/api/orders/$SUB_A_ID/pay/" -d '{"payment_method":"alipay"}'
ast_eq "报子单不可单独支付" "True" "$("$PY" -c "import json;print('子订单不可单独支付' in json.load(open('$OUT/gp.json'))['message'])" 2>/dev/null)"
req "子单单独取消 400" 400 "$OUT/gc.json" "${UAUTH[@]}" -X PUT "$BASE/api/orders/$SUB_A_ID/cancel/" -d '{}'
ast_eq "报子单不可单独取消" "True" "$("$PY" -c "import json;print('子订单不可单独取消' in json.load(open('$OUT/gc.json'))['message'])" 2>/dev/null)"

req "支付主单" 200 "$OUT/op.json" "${UAUTH[@]}" -X POST "$BASE/api/orders/$OM_ID/pay/" -d '{"payment_method":"alipay"}'
ast_eq "主单已确认" "confirmed" "$(jget "$OUT/op.json" "['status']")"
req "主单重复支付 400" 400 "$OUT/op2.json" "${UAUTH[@]}" -X POST "$BASE/api/orders/$OM_ID/pay/" -d '{"payment_method":"alipay"}'
for tag in "自营:$SUB_S_ID:$SUB_S_NO:$SKU_sp" "甲:$SUB_A_ID:$SUB_A_NO:$SKU_pa" "乙:$SUB_B_ID:$SUB_B_NO:$SKU_pb"; do
  label=$(echo "$tag" | cut -d: -f1); sid=$(echo "$tag" | cut -d: -f2); sref=$(echo "$tag" | cut -d: -f3); sku=$(echo "$tag" | cut -d: -f4)
  req "子单确认($label)" 200 "$OUT/subd_$sid.json" "${UAUTH[@]}" "$BASE/api/orders/$sid/"
  ast_eq "子单状态($label)" "confirmed" "$(jget "$OUT/subd_$sid.json" "['status']")"
  req "出库流水($label)" 200 "$OUT/mv_o_$sku.json" "${AUTH[@]}" "$BASE/api/warehouse/movements/?sku_id=$sku"
  ast_eq "sale_out biz_ref=子单号($label)" "$sref" "$(jget "$OUT/mv_o_$sku.json" "['results'][0]['biz_ref']")"
  ast_eq "sale_out 数量-1($label)" "-1" "$(jget "$OUT/mv_o_$sku.json" "['results'][0]['quantity']")"
done

echo "== 7. 履约聚合（子单齐步 → 主单推进） =="
req "甲子单发货" 200 "$OUT/sh_a.json" "${AUTH[@]}" -X PUT "$BASE/api/orders/$SUB_A_ID/transition/" -d '{"status":"shipped","reason":"E2E 甲发货"}'
req "乙子单发货" 200 "$OUT/sh_b.json" "${AUTH[@]}" -X PUT "$BASE/api/orders/$SUB_B_ID/transition/" -d '{"status":"shipped","reason":"E2E 乙发货"}'
req "主单暂仍 confirmed" 200 "$OUT/om_stage1.json" "${UAUTH[@]}" "$BASE/api/orders/$OM_ID/"
ast_eq "两子单发货主单未推进" "confirmed" "$(jget "$OUT/om_stage1.json" "['status']")"
req "自营子单发货" 200 "$OUT/sh_s.json" "${AUTH[@]}" -X PUT "$BASE/api/orders/$SUB_S_ID/transition/" -d '{"status":"shipped","reason":"E2E 自营发货"}'
req "主单聚合 shipped" 200 "$OUT/om_stage2.json" "${UAUTH[@]}" "$BASE/api/orders/$OM_ID/"
ast_eq "三子单发货主单 shipped" "shipped" "$(jget "$OUT/om_stage2.json" "['status']")"
req "自营子单完成" 200 "$OUT/cp_s.json" "${AUTH[@]}" -X PUT "$BASE/api/orders/$SUB_S_ID/complete/" -d '{}'
req "甲子单完成" 200 "$OUT/cp_a.json" "${AUTH[@]}" -X PUT "$BASE/api/orders/$SUB_A_ID/complete/" -d '{}'
req "主单暂仍 shipped" 200 "$OUT/om_stage3.json" "${UAUTH[@]}" "$BASE/api/orders/$OM_ID/"
ast_eq "两子单完成主单未推进" "shipped" "$(jget "$OUT/om_stage3.json" "['status']")"
req "乙子单完成" 200 "$OUT/cp_b.json" "${AUTH[@]}" -X PUT "$BASE/api/orders/$SUB_B_ID/complete/" -d '{}'
req "主单聚合 delivered" 200 "$OUT/om_stage4.json" "${UAUTH[@]}" "$BASE/api/orders/$OM_ID/"
ast_eq "三子单完成主单 delivered" "delivered" "$(jget "$OUT/om_stage4.json" "['status']")"

echo "== 8. 取消主单连带子单 =="
BODY=$(printf '{"items":[{"product_id":%s,"sku_id":%s,"quantity":1},{"product_id":%s,"sku_id":%s,"quantity":1}],"receiver":%s,"channel_code":"mall","order_type":"product","payment_method":"alipay","notes":"P4S3E2E 取消连带"}' "$PID_sp" "$SKU_sp" "$PID_pa" "$SKU_pa" "$RECEIVER")
req "创建两商家订单 201" 201 "$OUT/o_cancel.json" "${UAUTH[@]}" -X POST "$BASE/api/orders/create/" -d "$BODY"
OC_ID=$(jget "$OUT/o_cancel.json" "['id']")
OC_S1=$(jget "$OUT/o_cancel.json" "['sub_orders'][0]['id']")
OC_S1_NO=$(jget "$OUT/o_cancel.json" "['sub_orders'][0]['order_number']")
OC_S2=$(jget "$OUT/o_cancel.json" "['sub_orders'][1]['id']")
OC_S2_NO=$(jget "$OUT/o_cancel.json" "['sub_orders'][1]['order_number']")
ast_eq "两商家拆 2 子单" "2" "$("$PY" -c "import json;print(len(json.load(open('$OUT/o_cancel.json'))['sub_orders']))" 2>/dev/null)"
req "取消主单" 200 "$OUT/oc.json" "${UAUTH[@]}" -X PUT "$BASE/api/orders/$OC_ID/cancel/" -d '{"reason":"E2E 取消"}'
ast_eq "主单 cancelled" "cancelled" "$(jget "$OUT/oc.json" "['status']")"
req "子单1详情" 200 "$OUT/oc_s1.json" "${UAUTH[@]}" "$BASE/api/orders/$OC_S1/"
ast_eq "子单1 cancelled" "cancelled" "$(jget "$OUT/oc_s1.json" "['status']")"
req "子单2详情" 200 "$OUT/oc_s2.json" "${UAUTH[@]}" "$BASE/api/orders/$OC_S2/"
ast_eq "子单2 cancelled" "cancelled" "$(jget "$OUT/oc_s2.json" "['status']")"
req "自营解锁流水" 200 "$OUT/mv_c1.json" "${AUTH[@]}" "$BASE/api/warehouse/movements/?sku_id=$SKU_sp"
ast_eq "unlock biz_ref=子单号1" "$OC_S1_NO" "$(jget "$OUT/mv_c1.json" "['results'][0]['biz_ref']")"
req "甲解锁流水" 200 "$OUT/mv_c2.json" "${AUTH[@]}" "$BASE/api/warehouse/movements/?sku_id=$SKU_pa"
ast_eq "unlock biz_ref=子单号2" "$OC_S2_NO" "$(jget "$OUT/mv_c2.json" "['results'][0]['biz_ref']")"

echo "== 9. 退款主单连带子单（售后退货全链） =="
BODY=$(printf '{"items":[{"product_id":%s,"sku_id":%s,"quantity":1},{"product_id":%s,"sku_id":%s,"quantity":1}],"receiver":%s,"channel_code":"mall","order_type":"product","payment_method":"alipay","notes":"P4S3E2E 退款连带"}' "$PID_pa" "$SKU_pa" "$PID_pb" "$SKU_pb" "$RECEIVER")
req "创建两商家订单 201" 201 "$OUT/o_refund.json" "${UAUTH[@]}" -X POST "$BASE/api/orders/create/" -d "$BODY"
OR_ID=$(jget "$OUT/o_refund.json" "['id']")
OR_S1_ID=$(jget "$OUT/o_refund.json" "['sub_orders'][0]['id']")
OR_S1_NO=$(jget "$OUT/o_refund.json" "['sub_orders'][0]['order_number']")
OR_S2_ID=$(jget "$OUT/o_refund.json" "['sub_orders'][1]['id']")
OR_S2_NO=$(jget "$OUT/o_refund.json" "['sub_orders'][1]['order_number']")
req "支付主单" 200 "$OUT/or_pay.json" "${UAUTH[@]}" -X POST "$BASE/api/orders/$OR_ID/pay/" -d '{"payment_method":"alipay"}'
BODY=$(printf '{"order_id":%s,"type":"return_refund","amount":50,"reason":"E2E 退货"}' "$OR_ID")
req "售后申请 201" 201 "$OUT/as_apply.json" "${UAUTH[@]}" -X POST "$BASE/api/aftersale/apply/" -d "$BODY"
AID=$(jget "$OUT/as_apply.json" "['id']")
BODY=$(printf '{"aftersale_id":%s,"action":"approve"}' "$AID")
req "售后审核通过" 200 "$OUT/as_audit.json" "${AUTH[@]}" -X POST "$BASE/api/admin/aftersale/audit/" -d "$BODY"
ast_eq "待退货" "waiting_return" "$(jget "$OUT/as_audit.json" "['status']")"
BODY=$(printf '{"aftersale_id":%s}' "$AID")
req "确认退货" 200 "$OUT/as_return.json" "${AUTH[@]}" -X POST "$BASE/api/admin/aftersale/confirm_return/" -d "$BODY"
req "主单终态" 200 "$OUT/or_d.json" "${UAUTH[@]}" "$BASE/api/orders/$OR_ID/"
ast_eq "主单 refunded" "refunded" "$(jget "$OUT/or_d.json" "['status']")"
req "甲子单终态" 200 "$OUT/or_s1.json" "${UAUTH[@]}" "$BASE/api/orders/$OR_S1_ID/"
ast_eq "甲子单 refunded" "refunded" "$(jget "$OUT/or_s1.json" "['status']")"
req "乙子单终态" 200 "$OUT/or_s2.json" "${UAUTH[@]}" "$BASE/api/orders/$OR_S2_ID/"
ast_eq "乙子单 refunded" "refunded" "$(jget "$OUT/or_s2.json" "['status']")"
req "甲回库流水" 200 "$OUT/mv_r1.json" "${AUTH[@]}" "$BASE/api/warehouse/movements/?sku_id=$SKU_pa"
ast_eq "refund_in biz_ref=甲子单号" "$OR_S1_NO" "$(jget "$OUT/mv_r1.json" "['results'][0]['biz_ref']")"
ast_eq "refund_in 数量+1" "1" "$(jget "$OUT/mv_r1.json" "['results'][0]['quantity']")"
req "乙回库流水" 200 "$OUT/mv_r2.json" "${AUTH[@]}" "$BASE/api/warehouse/movements/?sku_id=$SKU_pb"
ast_eq "refund_in biz_ref=乙子单号" "$OR_S2_NO" "$(jget "$OUT/mv_r2.json" "['results'][0]['biz_ref']")"

echo "== 10. 终清理与核验 =="
cleanup_all
REMAIN=$("$PY" "$BACK_DIR/manage.py" shell -c "
from django.contrib.auth import get_user_model
from merchants.models import Merchant
from products.models import Product
from orders.models import Order
from coupon.models import Coupon
n = (get_user_model().objects.filter(username__in=['p4s3e2e_admin', 'p4s3e2e_user']).count()
     + Merchant.objects.filter(name__startswith='P4S3E2E').count()
     + Product.objects.filter(slug__startswith='p4s3e2e').count()
     + Order.objects.filter(notes__contains='P4S3E2E').count()
     + Coupon.objects.filter(code__startswith='P4S3E2E').count())
print('REMAIN %d' % n)
" 2>&1 | grep REMAIN | tail -1)
ast_eq "测试数据已清空" "REMAIN 0" "$REMAIN"

echo
echo "========================================"
echo "P4-3 E2E 结果：PASS=$PASS FAIL=$FAIL"
echo "========================================"
[ "$FAIL" -eq 0 ]
