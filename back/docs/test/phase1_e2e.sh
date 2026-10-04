#!/bin/bash
# Phase 1 全链路回归 E2E（任务 #23：统一编号 → SKU 粒度 → 库存流水账 → 订单渠道化 → 商城主链路）
#
# 覆盖 10 组场景：
#   1  登录租户 #1 与 CSRF
#   2  商品与 SKU：创建(无规格+价) → D20 自动编码 → 详情价格/库存 → 编辑(免价格) → 状态可见性(staff/匿名)
#   3  仓库：库存调整 +20 → 流水快照 → 订单侧库存日志
#   4  商城链路：购物车(sku_id) → 订单预览 → 下单(receiver，锁定 sale_lock)
#   5  订单主链：确认 → 发货 → 完成（delivered）
#   6  取消释放：第二单取消（sale_unlock）
#   7  支付出库：第三单支付（sale_out）与重复支付/已付取消守卫
#   8  售后回库：第四单 完成 → 售后申请 → 审核 → 确认退货（refund_in → refunded）
#   9  SKU 改价 / 渠道列表 / 订单列表 channel / 边界守卫（缺 receiver、非法渠道、删除被引用）
#  10  清理（购物车/订单/商品删除核验，可重复执行）
#
# 用法（密码只从环境变量读取，不写入仓库）：
#   export T1_PWD=...   # 租户 #1 管理员 admin
#   bash back/docs/test/phase1_e2e.sh
#
# 前置：后端运行于 127.0.0.1:8020（back/.venv/bin/python manage.py runserver 8020）
# 说明：脚本对租户 #1（localhost）执行；开始与结束各清理一次 “P1E2E-” 前缀测试数据，
#       中途失败可重跑（重跑自动清掉上次残留）。
# 兼容：macOS 自带 bash 3.2——请求体先写入变量，命令替换内不嵌套转义引号。

set -u

BASE=${BASE:-http://127.0.0.1:8020}
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
BACK_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
PY="$BACK_DIR/.venv/bin/python"
OUT=${OUT:-/tmp/phase1_e2e_out}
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

cleanup_prefix(){
  "$PY" "$BACK_DIR/manage.py" shell -c "
from orders.models import Order, OrderItem
from products.models import Product
prefix = 'P1E2E-'
order_ids = list(OrderItem.objects.filter(product_name__startswith=prefix).values_list('order_id', flat=True))
no, _ = Order.objects.filter(id__in=order_ids).delete()
np, _ = Product.objects.filter(title__startswith=prefix).delete()
print('CLEANUP orders=%d products=%d' % (no, np))
" 2>&1 | grep CLEANUP | tail -1
}

echo "== 0. 预清理（上次失败残留） =="
cleanup_prefix

echo "== 1. 登录租户 #1 =="
BODY=$(printf '{"username":"%s","password":"%s"}' "$T1_USER" "$T1_PWD")
req "租户登录" 200 "$OUT/login.json" -X POST "$BASE/api/auth/login/" -H "$H" -H "$J" -c "$OUT/cookie.txt" -d "$BODY"
CSRF=$(awk '$6=="csrftoken"{print $7}' "$OUT/cookie.txt")
[ -n "$CSRF" ] && ok "CSRF token 提取" "ok" || bad "CSRF token 提取" "非空" "空"
C=( -H "$H" -b "$OUT/cookie.txt" -H "$J" -H "X-CSRFToken: $CSRF" )

STAMP=$(date +%s)
TITLE="P1E2E-商品-$STAMP"

echo "== 2. 商品与 SKU（D20） =="
BODY=$(printf '{"title":"%s","summary":"e2e","content":"<p>e2e</p>","status":"published","material_type":"finished","has_specs":false,"price":"88.50","categories":[],"tags":[],"min_order_quantity":1,"max_purchase_quantity":0}' "$TITLE")
req "创建无规格商品(price=88.50)" 201 "$OUT/p_create.json" "${C[@]}" -X POST "$BASE/api/products/create/" -d "$BODY"
PID=$(jget "$OUT/p_create.json" "['id']")
ast_ne "商品 id" "" "$PID"
ast_eq "创建响应 price_min" "88.50" "$(jget "$OUT/p_create.json" "['price_min']")"
ast_eq "创建响应 material_type_display" "成品" "$(jget "$OUT/p_create.json" "['material_type_display']")"

req "商品详情" 200 "$OUT/p_detail.json" "${C[@]}" "$BASE/api/products/$PID/"
SKUID=$(jget "$OUT/p_detail.json" "['skus'][0]['id']")
ast_ne "默认 SKU 已生成" "" "$SKUID"
ast_eq "默认 SKU 价格" "88.50" "$(jget "$OUT/p_detail.json" "['skus'][0]['price']")"
SKUCODE=$(jget "$OUT/p_detail.json" "['skus'][0]['code']")
ast_eq "默认 SKU 自动编码前缀" "SKU" "$(echo "$SKUCODE" | cut -c1-3)"

BODY=$(printf '{"title":"%s v2","status":"published"}' "$TITLE")
req "编辑商品(不带 price)" 200 "$OUT/p_update.json" "${C[@]}" -X PUT "$BASE/api/products/$PID/update/" -d "$BODY"
ast_eq "编辑后标题" "$TITLE v2" "$(jget "$OUT/p_update.json" "['title']")"

BODY='{"status":"draft"}'
req "改为草稿" 200 "$OUT/p_draft.json" "${C[@]}" -X PUT "$BASE/api/products/$PID/update/" -d "$BODY"
req "staff 商品列表" 200 "$OUT/p_list_admin.json" "${C[@]}" "$BASE/api/products/?page_size=100"
HAS_DRAFT=$(jpy 'import json,sys;d=json.load(open(sys.argv[1]));print(any(x["id"]==int(sys.argv[2]) and x["status"]=="draft" for x in d["results"]))' "$OUT/p_list_admin.json" "$PID")
ast_eq "staff 可见草稿" "True" "$HAS_DRAFT"
req "匿名商品列表" 200 "$OUT/p_list_anon.json" -H "$H" "$BASE/api/products/?page_size=100"
ANON_BAD=$(jpy 'import json,sys;d=json.load(open(sys.argv[1]));print(sum(1 for x in d["results"] if x["status"]!="published"))' "$OUT/p_list_anon.json")
ast_eq "匿名列表仅 published" "0" "$ANON_BAD"
req "改回已发布" 200 "$OUT/p_pub.json" "${C[@]}" -X PUT "$BASE/api/products/$PID/update/" -d '{"status":"published"}'

echo "== 3. 仓库调整与流水 =="
req "仓库列表" 200 "$OUT/wh.json" "${C[@]}" "$BASE/api/warehouse/list/"
WHID=$(jget "$OUT/wh.json" "['results'][0]['id']")
BODY=$(printf '{"sku_id":%s,"warehouse_id":%s,"change_quantity":20,"remark":"P1E2E 期初"}' "$SKUID" "$WHID")
req "库存调整 +20" 200 "$OUT/adjust.json" "${C[@]}" -X POST "$BASE/api/warehouse/goods/adjust/" -d "$BODY"
ast_eq "调整后库存" "20" "$(jget "$OUT/adjust.json" "['quantity']")"
req "流水列表(sku)" 200 "$OUT/mv1.json" "${C[@]}" "$BASE/api/warehouse/movements/?sku_id=$SKUID"
ast_eq "流水1 biz_type" "adjust" "$(jget "$OUT/mv1.json" "['results'][0]['biz_type']")"
ast_eq "流水1 quantity" "20" "$(jget "$OUT/mv1.json" "['results'][0]['quantity']")"
ast_eq "流水1 after_quantity" "20" "$(jget "$OUT/mv1.json" "['results'][0]['after_quantity']")"
req "订单侧库存日志" 200 "$OUT/invlog.json" "${C[@]}" "$BASE/api/orders/inventory-logs/?product_id=$PID&biz_type=adjust"
ast_eq "库存日志 count>=1" "True" "$(jget "$OUT/invlog.json" "['count']>=1")"

echo "== 4. 商城链路：购物车 → 预览 → 下单锁定 =="
BODY=$(printf '{"product_id":%s,"sku_id":%s,"quantity":2}' "$PID" "$SKUID")
req "购物车加入(sku_id)" 200 "$OUT/cart_add.json" "${C[@]}" -X POST "$BASE/api/cart/add/" -d "$BODY"
req "购物车列表" 200 "$OUT/cart.json" "${C[@]}" "$BASE/api/cart/items/"
CID=$(jget "$OUT/cart.json" "['results'][0]['id']")
ast_eq "购物车行 sku_id" "$SKUID" "$(jget "$OUT/cart.json" "['results'][0]['sku_id']")"
BODY=$(printf '{"items":[{"product_id":%s,"sku_id":%s,"quantity":2}]}' "$PID" "$SKUID")
req "订单预览" 200 "$OUT/preview.json" "${C[@]}" -X POST "$BASE/api/orders/preview/" -d "$BODY"
PVAL=$(jpy 'import json,sys;print(float(json.load(open(sys.argv[1]))["total_amount"]))' "$OUT/preview.json")
ast_eq "预览总额=177.0" "177.0" "$PVAL"

RECEIVER='{"name":"张三","phone":"13800000000","province":"北京市","city":"北京市","district":"朝阳区","detail":"望京SOHO T1","postal_code":"100102"}'
BODY=$(printf '{"items":[{"product_id":%s,"sku_id":%s,"quantity":2}],"receiver":%s,"channel_code":"mall","order_type":"product","payment_method":"wechat","notes":"P1E2E"}' "$PID" "$SKUID" "$RECEIVER")
req "下单(mall+receiver)" 201 "$OUT/o1_create.json" "${C[@]}" -X POST "$BASE/api/orders/create/" -d "$BODY"
OID=$(jget "$OUT/o1_create.json" "['id']")
ONO=$(jget "$OUT/o1_create.json" "['order_number']")
ast_eq "订单号 SO 前缀" "SO" "$(echo "$ONO" | cut -c1-2)"
ast_eq "订单状态 pending" "pending" "$(jget "$OUT/o1_create.json" "['status']")"
ast_eq "receiver.name" "张三" "$(jget "$OUT/o1_create.json" "['receiver']['name']")"
ast_eq "receiver.full_address" "北京市 北京市 朝阳区 望京SOHO T1" "$(jget "$OUT/o1_create.json" "['receiver']['full_address']")"
ast_eq "item.sku_code" "$SKUCODE" "$(jget "$OUT/o1_create.json" "['items'][0]['sku_code']")"
req "锁定后流水" 200 "$OUT/mv2.json" "${C[@]}" "$BASE/api/warehouse/movements/?sku_id=$SKUID"
ast_eq "流水2 biz_type" "sale_lock" "$(jget "$OUT/mv2.json" "['results'][0]['biz_type']")"
ast_eq "流水2 locked+2" "2" "$(jget "$OUT/mv2.json" "['results'][0]['after_locked']")"
ast_eq "流水2 biz_ref=订单号" "$ONO" "$(jget "$OUT/mv2.json" "['results'][0]['biz_ref']")"

echo "== 5. 订单主链：确认 → 发货 → 完成 =="
req "确认订单(PUT)" 200 "$OUT/o1_confirm.json" "${C[@]}" -X PUT "$BASE/api/orders/$OID/confirm/" -d '{}'
ast_eq "确认后状态" "confirmed" "$(jget "$OUT/o1_confirm.json" "['status']")"
req "流转 shipped" 200 "$OUT/o1_ship.json" "${C[@]}" -X PUT "$BASE/api/orders/$OID/transition/" -d '{"status":"shipped","reason":"E2E 发货"}'
req "完成订单(PUT)" 200 "$OUT/o1_complete.json" "${C[@]}" -X PUT "$BASE/api/orders/$OID/complete/" -d '{}'
req "完成后详情" 200 "$OUT/o1_detail.json" "${C[@]}" "$BASE/api/orders/$OID/"
ast_eq "最终状态 delivered" "delivered" "$(jget "$OUT/o1_detail.json" "['status']")"

echo "== 6. 取消释放（sale_unlock） =="
BODY=$(printf '{"items":[{"product_id":%s,"sku_id":%s,"quantity":1}],"receiver":%s,"channel_code":"mall","order_type":"product","payment_method":"wechat"}' "$PID" "$SKUID" "$RECEIVER")
req "第二单" 201 "$OUT/o2_create.json" "${C[@]}" -X POST "$BASE/api/orders/create/" -d "$BODY"
OID2=$(jget "$OUT/o2_create.json" "['id']")
req "取消订单(PUT)" 200 "$OUT/o2_cancel.json" "${C[@]}" -X PUT "$BASE/api/orders/$OID2/cancel/" -d '{"reason":"E2E 取消"}'
ast_eq "取消后状态" "cancelled" "$(jget "$OUT/o2_cancel.json" "['status']")"
req "取消后流水" 200 "$OUT/mv3.json" "${C[@]}" "$BASE/api/warehouse/movements/?sku_id=$SKUID"
ast_eq "流水3 biz_type" "sale_unlock" "$(jget "$OUT/mv3.json" "['results'][0]['biz_type']")"
ast_eq "流水3 locked-1" "-1" "$(jget "$OUT/mv3.json" "['results'][0]['locked_quantity']")"
ast_eq "流水3 after_locked(含首单2)" "2" "$(jget "$OUT/mv3.json" "['results'][0]['after_locked']")"

echo "== 7. 支付出库（sale_out）与守卫 =="
BODY=$(printf '{"items":[{"product_id":%s,"sku_id":%s,"quantity":2}],"receiver":%s,"channel_code":"mall","order_type":"product","payment_method":"alipay"}' "$PID" "$SKUID" "$RECEIVER")
req "第三单" 201 "$OUT/o3_create.json" "${C[@]}" -X POST "$BASE/api/orders/create/" -d "$BODY"
OID3=$(jget "$OUT/o3_create.json" "['id']")
req "支付(POST pay)" 200 "$OUT/o3_pay.json" "${C[@]}" -X POST "$BASE/api/orders/$OID3/pay/" -d '{"payment_method":"alipay"}'
ast_eq "支付后状态" "confirmed" "$(jget "$OUT/o3_pay.json" "['status']")"
req "支付后流水" 200 "$OUT/mv4.json" "${C[@]}" "$BASE/api/warehouse/movements/?sku_id=$SKUID"
ast_eq "流水4 biz_type" "sale_out" "$(jget "$OUT/mv4.json" "['results'][0]['biz_type']")"
ast_eq "流水4 quantity-2" "-2" "$(jget "$OUT/mv4.json" "['results'][0]['quantity']")"
ast_eq "流水4 after_quantity=18" "18" "$(jget "$OUT/mv4.json" "['results'][0]['after_quantity']")"
req "重复支付→400" 400 "$OUT/o3_pay2.json" "${C[@]}" -X POST "$BASE/api/orders/$OID3/pay/" -d '{"payment_method":"alipay"}'
req "已付取消→400" 400 "$OUT/o3_cancel.json" "${C[@]}" -X PUT "$BASE/api/orders/$OID3/cancel/" -d '{}'

echo "== 8. 售后回库（refund_in → refunded） =="
req "流转 shipped" 200 "$OUT/o3_ship.json" "${C[@]}" -X PUT "$BASE/api/orders/$OID3/transition/" -d '{"status":"shipped"}'
req "流转 delivered" 200 "$OUT/o3_deliv.json" "${C[@]}" -X PUT "$BASE/api/orders/$OID3/transition/" -d '{"status":"delivered"}'
BODY=$(printf '{"order_id":%s,"type":"return_refund","amount":177,"reason":"E2E 退货"}' "$OID3")
req "售后申请" 201 "$OUT/as_apply.json" "${C[@]}" -X POST "$BASE/api/aftersale/apply/" -d "$BODY"
AID=$(jget "$OUT/as_apply.json" "['id']")
BODY=$(printf '{"aftersale_id":%s,"action":"approve"}' "$AID")
req "售后审核通过" 200 "$OUT/as_audit.json" "${C[@]}" -X POST "$BASE/api/admin/aftersale/audit/" -d "$BODY"
ast_eq "审核后状态" "waiting_return" "$(jget "$OUT/as_audit.json" "['status']")"
BODY=$(printf '{"aftersale_id":%s}' "$AID")
req "确认退货" 200 "$OUT/as_return.json" "${C[@]}" -X POST "$BASE/api/admin/aftersale/confirm_return/" -d "$BODY"
req "订单终态退款" 200 "$OUT/o3_detail.json" "${C[@]}" "$BASE/api/orders/$OID3/"
ast_eq "订单 refunded" "refunded" "$(jget "$OUT/o3_detail.json" "['status']")"
req "回库流水" 200 "$OUT/mv5.json" "${C[@]}" "$BASE/api/warehouse/movements/?sku_id=$SKUID"
ast_eq "流水5 biz_type" "refund_in" "$(jget "$OUT/mv5.json" "['results'][0]['biz_type']")"
ast_eq "流水5 quantity+2" "2" "$(jget "$OUT/mv5.json" "['results'][0]['quantity']")"

echo "== 9. SKU 改价 / 渠道 / 列表字段 / 边界 =="
BODY=$(printf '{"id":%s,"price":"99.90","is_active":true,"code":"","spec_ids":[]}' "$SKUID")
req "SKU 保存(改价 99.90)" 200 "$OUT/sku_save.json" "${C[@]}" -X POST "$BASE/api/products/$PID/skus/save/" -d "$BODY"
req "改价后详情" 200 "$OUT/p_detail2.json" "${C[@]}" "$BASE/api/products/$PID/"
ast_eq "price_min=99.90" "99.90" "$(jget "$OUT/p_detail2.json" "['price_min']")"

req "渠道列表" 200 "$OUT/channels.json" "${C[@]}" "$BASE/api/orders/channels/"
HASMALL=$(jpy 'import json,sys;d=json.load(open(sys.argv[1]));print(any(c["code"]=="mall" for c in d["results"]))' "$OUT/channels.json")
ast_eq "含 mall 渠道" "True" "$HASMALL"
req "订单列表" 200 "$OUT/o_list.json" "${C[@]}" "$BASE/api/orders/?page_size=5"
OCH=$(jpy 'import json,sys;d=json.load(open(sys.argv[1]));r=d["results"];print("channel_code" in r[0] if r else "EMPTY")' "$OUT/o_list.json")
ast_eq "列表首行含 channel_code" "True" "$OCH"

BODY=$(printf '{"items":[{"product_id":%s,"sku_id":%s,"quantity":2}],"channel_code":"mall","order_type":"product","payment_method":"wechat"}' "$PID" "$SKUID")
req "mall 缺 receiver→400" 400 "$OUT/g_norecv.json" "${C[@]}" -X POST "$BASE/api/orders/create/" -d "$BODY"
BODY=$(printf '{"items":[{"product_id":%s,"sku_id":%s,"quantity":1}],"receiver":%s,"channel_code":"nope","order_type":"product"}' "$PID" "$SKUID" "$RECEIVER")
req "未知渠道→400" 400 "$OUT/g_channel.json" "${C[@]}" -X POST "$BASE/api/orders/create/" -d "$BODY"
req "删除被引用商品→400" 400 "$OUT/p_del.json" "${C[@]}" -X DELETE "$BASE/api/products/$PID/delete/"
ast_ne "删除失败提示" "" "$(jget "$OUT/p_del.json" "['error']")"

echo "== 10. 清理 =="
BODY=$(printf '{"item_id":%s}' "$CID")
curl -s -o /dev/null "${C[@]}" -X POST "$BASE/api/cart/remove/" -d "$BODY"
cleanup_prefix
req "商品已删除(404)" 404 "$OUT/p_gone.json" "${C[@]}" "$BASE/api/products/$PID/"

echo
echo "结果：PASS=$PASS FAIL=$FAIL"
[ "$FAIL" -eq 0 ]
