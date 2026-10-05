#!/bin/bash
# M3 交易主链路 全链路 E2E（D23：购物车/结算/订单/确认式支付/地址簿后端契约）
#
# 覆盖 8 组场景（共 76 断言）：
#   0  预清理 + 夹具重建（M3E2E 前缀：仓库/商品(单SKU 价15/库存20)/测试用户，可重复执行）
#   1  地址簿：匿名 401 → 登录 → 空列表 → 新增(默认地址) → 更新 → 软删除
#   2  购物车 CRUD：加购 → 明细/件数 → 改数量 → 批量删 → 单项删 → 再加购
#   3  结算预览：总价/库存校验 → 数量 0/超库存负例 400
#   4  下单：receiver 收货快照 → pending 订单 → 库存锁定核验（DB）
#   5  确认式支付：pay(DEBUG mock) → pay/confirm → 状态 confirmed → 销售出库(DB) → 幂等 400
#   6  取消路径：二次下单 → cancel → 锁定释放(DB) → 重复取消/状态机 400
#   7  终清理与核验（REMAIN 0）
#
# 用法（测试账号密码脚本内随机生成，只存变量、不落仓库）：
#   bash back/docs/test/m3_order_e2e.sh
#
# 前置：后端运行于 127.0.0.1:8020（租户 #1 = localhost）。
# 说明：开始与结束均清理 M3E2E 前缀数据；中途失败可重跑；连续两次运行结果一致（幂等）。
# 兼容：macOS 自带 bash 3.2——请求体先写入变量，命令替换内不嵌套转义引号。

set -u

BASE=${BASE:-http://127.0.0.1:8020}
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
BACK_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
PY="$BACK_DIR/.venv/bin/python"
OUT=${OUT:-/tmp/m3_e2e_out}
rm -rf "$OUT" && mkdir -p "$OUT"

E2E_USER=m3e2e_user
E2E_PWD=$("$PY" -c 'import secrets;print(secrets.token_urlsafe(12))')
export M3E2E_PWD="$E2E_PWD"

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

# dbsh "python 代码"：在租户库执行并回显 DB 行（grep 出标记行）
dbsh(){
  "$PY" "$BACK_DIR/manage.py" shell -c "$1" 2>&1 | grep '^DB' | tail -1 || true
}

# 清理 M3E2E 前缀数据（订单先删以解除 SKU PROTECT；API 下单为 SO 号，故按测试用户+前缀双条件）
cleanup_all(){
  "$PY" "$BACK_DIR/manage.py" shell -c "
from django.contrib.auth import get_user_model
from orders.models import Order
from products.models import Product, Sku
from users.models_p1 import UserAddress
from warehouse.models import StockMovement, WarehouseGoods, Warehouse
no1, _ = Order.objects.filter(order_number__startswith='M3E2E').delete()
no2, _ = Order.objects.filter(user__username='m3e2e_user').delete()
no = no1 + no2
na, _ = UserAddress.objects.filter(user__username='m3e2e_user').delete()
nm, _ = StockMovement.objects.filter(sku__code__startswith='M3E2E').delete()
nw, _ = WarehouseGoods.objects.filter(sku__code__startswith='M3E2E').delete()
ns, _ = Sku.objects.filter(code__startswith='M3E2E').delete()
np, _ = Product.objects.filter(slug__startswith='m3e2e-').delete()
nwh, _ = Warehouse.objects.filter(code='M3E2E-WH').delete()
nu, _ = get_user_model().objects.filter(username='m3e2e_user').delete()
print('CLEANUP orders=%d addrs=%d movements=%d wg=%d skus=%d products=%d wh=%d users=%d'
      % (no, na, nm, nw, ns, np, nwh, nu))
" 2>&1 | grep CLEANUP | tail -1
}

# 重建夹具并回传 ID（商品：单 SKU 价 15.00 / 库存 20；入库到订单默认仓）
create_fixtures(){
  "$PY" "$BACK_DIR/manage.py" shell -c "
import os
from decimal import Decimal
from django.contrib.auth import get_user_model
from products.models import Product, Sku
from warehouse.models import Warehouse
from warehouse.services import record_movement

# 与 orders.services._default_warehouse 同一选取逻辑（下单锁定/支付出库/取消释放都在这里操作）
wh = Warehouse.objects.filter(is_active=True).order_by('-is_default', 'id').first()
if wh is None:
    wh = Warehouse.objects.create(code='M3E2E-WH', name='M3E2E 仓库', is_active=True)

p = Product.objects.create(title='M3E2E 商品', slug='m3e2e-goods', status='published',
                           summary='交易链路测试商品', content='<p>M3E2E</p>', has_specs=False,
                           material_type='finished')
s = Sku.objects.create(product=p, code='M3E2E-G-S1', price=Decimal('15.00'), is_active=True)
record_movement(s, wh, 'adjust', quantity=20, remark='M3E2E 期初')

U = get_user_model()
u = U.objects.filter(username='m3e2e_user').first()
if u:
    u.set_password(os.environ['M3E2E_PWD'])
    u.save()
else:
    U.objects.create_user(username='m3e2e_user', password=os.environ['M3E2E_PWD'])

print('FIXLINE P=%d SKU=%d WH=%d' % (p.id, s.id, wh.id))
" 2>&1 | grep '^FIXLINE ' | tail -1
}

echo "== 0. 预清理 + 夹具重建 =="
cleanup_all
FIXLINE=$(create_fixtures)
eval "${FIXLINE#FIXLINE }"
echo "  夹具: P=$P SKU=$SKU WH=$WH"

echo "== 1. 地址簿（Token） =="
req "匿名地址列表 401" 401 "$OUT/a0.json" -H "$H" "$BASE/api/users/addresses/"

BODY=$(printf '{"username":"%s","password":"%s"}' "$E2E_USER" "$E2E_PWD")
req "测试账号登录" 200 "$OUT/login.json" -X POST "$BASE/api/auth/login/" -H "$H" -H "$J" -d "$BODY"
TOKEN=$(jget "$OUT/login.json" "['token']")
ast_ne "登录签发 token" "" "$TOKEN"
AUTH=( -H "$H" -H "Authorization: Token $TOKEN" -H "$J" )

req "初始地址为空" 200 "$OUT/a1.json" "${AUTH[@]}" "$BASE/api/users/addresses/"
ALEN=$("$PY" -c "import json;print(len(json.load(open('$OUT/a1.json'))['results']))" 2>/dev/null)
ast_eq "初始 0 条" "0" "$ALEN"

BODY='{"name":"M3E2E 张三","phone":"13800000001","province":"广东省","city":"深圳市","district":"南山区","detail":"测试路 1 号","is_default":true}'
req "新增默认地址" 201 "$OUT/a2.json" "${AUTH[@]}" -X POST "$BASE/api/users/address/create/" -d "$BODY"
ADDR_ID=$(jget "$OUT/a2.json" "['id']")
ast_ne "返回地址 ID" "" "$ADDR_ID"

req "地址列表 1 条" 200 "$OUT/a3.json" "${AUTH[@]}" "$BASE/api/users/addresses/"
ALEN=$("$PY" -c "import json;print(len(json.load(open('$OUT/a3.json'))['results']))" 2>/dev/null)
ast_eq "地址件数" "1" "$ALEN"
ast_eq "默认地址标记" "True" "$(jget "$OUT/a3.json" "['results'][0]['is_default']")"

BODY='{"name":"M3E2E 李四"}'
req "更新收货人" 200 "$OUT/a4.json" "${AUTH[@]}" -X PUT "$BASE/api/users/address/$ADDR_ID/update/" -d "$BODY"
req "更新生效" 200 "$OUT/a5.json" "${AUTH[@]}" "$BASE/api/users/addresses/"
ast_eq "收货人=李四" "M3E2E 李四" "$(jget "$OUT/a5.json" "['results'][0]['name']")"

BODY='{"name":"M3E2E 王五","phone":"13800000002","province":"北京市","city":"北京市","district":"朝阳区","detail":"测试路 2 号"}'
req "新增第二地址" 201 "$OUT/a6.json" "${AUTH[@]}" -X POST "$BASE/api/users/address/create/" -d "$BODY"
ADDR2_ID=$(jget "$OUT/a6.json" "['id']")
req "删除第二地址" 200 "$OUT/a7.json" "${AUTH[@]}" -X DELETE "$BASE/api/users/address/$ADDR2_ID/delete/"
req "删除后仅 1 条" 200 "$OUT/a8.json" "${AUTH[@]}" "$BASE/api/users/addresses/"
ALEN=$("$PY" -c "import json;print(len(json.load(open('$OUT/a8.json'))['results']))" 2>/dev/null)
ast_eq "软删除后剩 1 条" "1" "$ALEN"

echo "== 2. 购物车 CRUD（Token） =="
BODY=$(printf '{"product_id":%s,"sku_id":%s,"quantity":2}' "$P" "$SKU")
req "匿名加购 401" 401 "$OUT/c0.json" -X POST "$BASE/api/cart/add/" -H "$H" -H "$J" -d "$BODY"

req "登录后加购 qty2" 200 "$OUT/c1.json" "${AUTH[@]}" -X POST "$BASE/api/cart/add/" -d "$BODY"
ITEM_ID=$(jget "$OUT/c1.json" "['item_id']")
ast_ne "加购返回 item_id" "" "$ITEM_ID"

req "购物车明细" 200 "$OUT/c2.json" "${AUTH[@]}" "$BASE/api/cart/items/"
ast_eq "明细 sku_id" "$SKU" "$(jget "$OUT/c2.json" "['results'][0]['sku_id']")"
ast_eq "明细单价" "15.00" "$(jget "$OUT/c2.json" "['results'][0]['price']")"
ast_eq "明细小计" "30.00" "$(jget "$OUT/c2.json" "['results'][0]['subtotal']")"

req "购物车件数" 200 "$OUT/c3.json" "${AUTH[@]}" "$BASE/api/cart/count/"
ast_eq "count=2" "2" "$(jget "$OUT/c3.json" "['count']")"

BODY=$(printf '{"item_id":%s,"quantity":3}' "$ITEM_ID")
req "改数量为 3" 200 "$OUT/c4.json" "${AUTH[@]}" -X POST "$BASE/api/cart/update/" -d "$BODY"
ast_eq "返回新数量" "3" "$(jget "$OUT/c4.json" "['quantity']")"
req "件数同步 3" 200 "$OUT/c5.json" "${AUTH[@]}" "$BASE/api/cart/count/"
ast_eq "count=3" "3" "$(jget "$OUT/c5.json" "['count']")"

BODY=$(printf '{"quantity":0,"item_id":%s}' "$ITEM_ID")
req "数量 0 拒绝 400" 400 "$OUT/c6.json" "${AUTH[@]}" -X POST "$BASE/api/cart/update/" -d "$BODY"

BODY=$(printf '{"item_ids":[%s]}' "$ITEM_ID")
req "批量删除" 200 "$OUT/c7.json" "${AUTH[@]}" -X POST "$BASE/api/cart/remove_batch/" -d "$BODY"
req "批量删后件数 0" 200 "$OUT/c8.json" "${AUTH[@]}" "$BASE/api/cart/count/"
ast_eq "count=0" "0" "$(jget "$OUT/c8.json" "['count']")"

BODY=$(printf '{"product_id":%s,"sku_id":%s,"quantity":1}' "$P" "$SKU")
req "再次加购 qty1" 200 "$OUT/c9.json" "${AUTH[@]}" -X POST "$BASE/api/cart/add/" -d "$BODY"
ITEM_ID=$(jget "$OUT/c9.json" "['item_id']")
BODY=$(printf '{"item_id":%s}' "$ITEM_ID")
req "单项删除" 200 "$OUT/c10.json" "${AUTH[@]}" -X POST "$BASE/api/cart/remove/" -d "$BODY"
req "单项删后件数 0" 200 "$OUT/c11.json" "${AUTH[@]}" "$BASE/api/cart/count/"
ast_eq "count=0" "0" "$(jget "$OUT/c11.json" "['count']")"

BODY=$(printf '{"product_id":%s,"sku_id":%s,"quantity":2}' "$P" "$SKU")
req "为结算加购 qty2" 200 "$OUT/c12.json" "${AUTH[@]}" -X POST "$BASE/api/cart/add/" -d "$BODY"
ITEM_ID=$(jget "$OUT/c12.json" "['item_id']")

echo "== 3. 结算预览 =="
BODY=$(printf '{"items":[{"product_id":%s,"sku_id":%s,"quantity":2}]}' "$P" "$SKU")
req "预览 200" 200 "$OUT/p1.json" "${AUTH[@]}" -X POST "$BASE/api/orders/preview/" -d "$BODY"
ast_eq "商品总额 30.00" "30.0" "$(jget "$OUT/p1.json" "['total_amount']")"
ast_eq "应付 30.00" "30.0" "$(jget "$OUT/p1.json" "['final_amount']")"
ast_eq "可用库存 20" "20" "$(jget "$OUT/p1.json" "['items'][0]['stock']")"

BODY=$(printf '{"items":[{"product_id":%s,"sku_id":%s,"quantity":999}]}' "$P" "$SKU")
req "超库存 400" 400 "$OUT/p2.json" "${AUTH[@]}" -X POST "$BASE/api/orders/preview/" -d "$BODY"
BODY=$(printf '{"items":[{"product_id":%s,"sku_id":%s,"quantity":0}]}' "$P" "$SKU")
req "数量 0 预览 400" 400 "$OUT/p3.json" "${AUTH[@]}" -X POST "$BASE/api/orders/preview/" -d "$BODY"

echo "== 4. 下单（库存锁定） =="
BODY=$(printf '{"order_type":"product","payment_method":"wechat","receiver":{"name":"M3E2E 李四","phone":"13800000001","province":"广东省","city":"深圳市","district":"南山区","detail":"测试路 1 号"},"items":[{"product_id":%s,"sku_id":%s,"quantity":2}]}' "$P" "$SKU")
req "创建订单 201" 201 "$OUT/o1.json" "${AUTH[@]}" -X POST "$BASE/api/orders/create/" -d "$BODY"
ORDER_ID=$(jget "$OUT/o1.json" "['id']")
ORDER_NO=$(jget "$OUT/o1.json" "['order_number']")
ast_ne "订单号非空" "" "$ORDER_NO"
ast_eq "初始状态 pending" "pending" "$(jget "$OUT/o1.json" "['status']")"
ast_eq "实付 30.00" "30.00" "$(jget "$OUT/o1.json" "['final_amount']")"
ast_eq "收货快照姓名" "M3E2E 李四" "$(jget "$OUT/o1.json" "['receiver']['name']")"
ast_ne "收货全地址非空" "" "$(jget "$OUT/o1.json" "['receiver']['full_address']")"
ast_eq "订单项数量 2" "2" "$(jget "$OUT/o1.json" "['items'][0]['quantity']")"
ast_eq "订单项 sku_code" "M3E2E-G-S1" "$(jget "$OUT/o1.json" "['items'][0]['sku_code']")"

DBGW=$(dbsh "
from warehouse.models import WarehouseGoods
wg = WarehouseGoods.objects.get(sku__code='M3E2E-G-S1')
print('DBGW quantity=%d locked=%d' % (wg.quantity, wg.locked_quantity))
")
ast_eq "下单后库存锁定 2" "DBGW quantity=20 locked=2" "$DBGW"

req "订单列表按状态" 200 "$OUT/o2.json" "${AUTH[@]}" "$BASE/api/orders/?status=pending&page_size=50"
HASORDER=$("$PY" -c "
import json
data = json.load(open('$OUT/o2.json'))
print('YES' if any(r['order_number'] == '$ORDER_NO' for r in data['results']) else 'NO')
" 2>/dev/null)
ast_eq "列表命中新订单" "YES" "$HASORDER"

req "订单详情" 200 "$OUT/o3.json" "${AUTH[@]}" "$BASE/api/orders/$ORDER_ID/"
ast_eq "详情收货电话" "13800000001" "$(jget "$OUT/o3.json" "['receiver']['phone']")"
ast_eq "详情订单项数" "1" "$("$PY" -c "import json;print(len(json.load(open('$OUT/o3.json'))['items']))" 2>/dev/null)"

echo "== 5. 确认式支付（pending → confirmed，销售出库） =="
BODY='{"payment_method":"wechat"}'
req "发起支付 200" 200 "$OUT/pay1.json" "${AUTH[@]}" -X POST "$BASE/api/orders/$ORDER_ID/pay/" -d "$BODY"
ast_eq "DEBUG 模拟支付" "True" "$(jget "$OUT/pay1.json" "['debug']")"
ast_ne "返回 pay_params" "" "$("$PY" -c "import json;print(len(json.load(open('$OUT/pay1.json'))['pay_params']))" 2>/dev/null)"

req "确认支付完成" 200 "$OUT/pay2.json" "${AUTH[@]}" -X POST "$BASE/api/orders/$ORDER_ID/pay/confirm/" -d '{}'
ast_eq "返回状态 confirmed" "confirmed" "$(jget "$OUT/pay2.json" "['status']")"
ast_ne "返回 payment_id" "" "$(jget "$OUT/pay2.json" "['payment_id']")"

req "详情已确认" 200 "$OUT/pay3.json" "${AUTH[@]}" "$BASE/api/orders/$ORDER_ID/"
ast_eq "订单状态 confirmed" "confirmed" "$(jget "$OUT/pay3.json" "['status']")"

DBPAY=$(dbsh "
from warehouse.models import StockMovement, WarehouseGoods
wg = WarehouseGoods.objects.get(sku__code='M3E2E-G-S1')
n = StockMovement.objects.filter(sku__code='M3E2E-G-S1', biz_type='sale_out').count()
print('DBPAY quantity=%d locked=%d sale_out=%d' % (wg.quantity, wg.locked_quantity, n))
")
ast_eq "支付出库后 18/0 且流水" "DBPAY quantity=18 locked=0 sale_out=1" "$DBPAY"

req "重复确认 400" 400 "$OUT/pay4.json" "${AUTH[@]}" -X POST "$BASE/api/orders/$ORDER_ID/pay/confirm/" -d '{}'

echo "== 6. 取消订单（锁定释放） =="
BODY=$(printf '{"order_type":"product","payment_method":"wechat","receiver":{"name":"M3E2E 李四","phone":"13800000001","province":"广东省","city":"深圳市","district":"南山区","detail":"测试路 1 号"},"items":[{"product_id":%s,"sku_id":%s,"quantity":1}]}' "$P" "$SKU")
req "二次下单 201" 201 "$OUT/o4.json" "${AUTH[@]}" -X POST "$BASE/api/orders/create/" -d "$BODY"
ORDER2_ID=$(jget "$OUT/o4.json" "['id']")

req "取消订单" 200 "$OUT/o5.json" "${AUTH[@]}" -X PUT "$BASE/api/orders/$ORDER2_ID/cancel/"
ast_eq "取消后状态" "cancelled" "$(jget "$OUT/o5.json" "['status']")"

DBCAN=$(dbsh "
from warehouse.models import WarehouseGoods
wg = WarehouseGoods.objects.get(sku__code='M3E2E-G-S1')
print('DBCAN quantity=%d locked=%d' % (wg.quantity, wg.locked_quantity))
")
ast_eq "取消释放锁定" "DBCAN quantity=18 locked=0" "$DBCAN"

req "重复取消 400" 400 "$OUT/o6.json" "${AUTH[@]}" -X PUT "$BASE/api/orders/$ORDER2_ID/cancel/"
req "已取消不可完成 400" 400 "$OUT/o7.json" "${AUTH[@]}" -X PUT "$BASE/api/orders/$ORDER2_ID/complete/"

echo "== 7. 终清理与核验 =="
cleanup_all
REMAIN=$("$PY" "$BACK_DIR/manage.py" shell -c "
from django.contrib.auth import get_user_model
from django.db.models import Q
from orders.models import Order, Payment
from products.models import Product, Sku
from users.models_p1 import UserAddress
from warehouse.models import Warehouse
n = (Product.objects.filter(slug__startswith='m3e2e-').count()
     + Sku.objects.filter(code__startswith='M3E2E').count()
     + Order.objects.filter(Q(order_number__startswith='M3E2E') | Q(user__username='m3e2e_user')).count()
     + Payment.objects.filter(Q(order__order_number__startswith='M3E2E') | Q(order__user__username='m3e2e_user')).count()
     + UserAddress.objects.filter(user__username='m3e2e_user').count()
     + Warehouse.objects.filter(code='M3E2E-WH').count()
     + get_user_model().objects.filter(username='m3e2e_user').count())
print('REMAIN %d' % n)
" 2>&1 | grep REMAIN | tail -1)
ast_eq "测试数据已清空" "REMAIN 0" "$REMAIN"

echo
echo "========================================"
echo "M3 E2E 结果：PASS=$PASS FAIL=$FAIL"
echo "========================================"
[ "$FAIL" -eq 0 ]
