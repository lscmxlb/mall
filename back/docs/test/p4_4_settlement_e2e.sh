#!/bin/bash
# P4-4 类目抽佣与结算单全链路 E2E（D8：费率解析 → 台账留痕 → 结算单聚合 → 状态机）
#
# 覆盖 9 组场景（159 断言；种子环境含默认规则复用与还原校验）：
#   0  预清理 + 用户重建（P4E4E 前缀：超管 + 买家，可重复执行）
#   1  登录 + 权限门控（匿名 401 / 普通买家 403）
#   2  抽佣规则 CRUD：种子默认规则复用（临时 2%，结束还原）、冲突 400、父/子类目规则、非法费率 400、更新、删除
#   3  夹具：类目树（父/子）+ 4 入驻商 + 5 商品（甲乙丁自营）+ 归属 + 库存
#   4  订单履约 → 台账留痕：类目链费率（子 5% / 父 10%）、商家覆盖费率（12%）、
#      自营与未送达不计账；台账金额/佣金/费率快照契约
#   5  退款冲销：售后全链 → 负向台账（金额 -40 / 佣金 -2）
#   6  结算单生成：单商家聚合口径（90-5-40=45）、重复 400、批量生成跳过语义
#   7  状态机：确认 → 打款；非法流转 400
#   8  台账筛选/搜索 + 结算单附着（settled 过滤、settlement_number）+ 删除守卫
#   9  终清理与核验（REMAIN 0）
#
# 用法（测试账号密码脚本内随机生成，只存变量、不落仓库）：
#   bash back/docs/test/p4_4_settlement_e2e.sh
#
# 前置：后端运行于 127.0.0.1:8020（租户 #1 = localhost）。
# 说明：开始与结束均清理 P4E4E 前缀数据；中途失败可重跑；连续两次运行结果一致（幂等）。
# 兼容：macOS 自带 bash 3.2——请求体先写入变量，命令替换内不嵌套转义引号。

set -u

BASE=${BASE:-http://127.0.0.1:8020}
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
BACK_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
PY="$BACK_DIR/.venv/bin/python"
OUT=${OUT:-/tmp/p4_4_e2e_out}
rm -rf "$OUT" && mkdir -p "$OUT"

E2E_ADMIN=p4e4e_admin
E2E_USER=p4e4e_user
E2E_PWD=$("$PY" -c 'import secrets;print(secrets.token_urlsafe(12))')
export P4E4E_PWD="$E2E_PWD"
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

# 清理 P4E4E 前缀数据（租户平面=default；订单先删，类目/商品有级联与 PROTECT 约束）
cleanup_all(){
  "$PY" "$BACK_DIR/manage.py" shell -c "
from django.contrib.auth import get_user_model
from merchants.models import Merchant
from content.models import Category
from settlement.models import CommissionRule, Settlement, SettlementEntry
from products.models import Product
from orders.models import Order, OrderItem
from warehouse.models import StockMovement, WarehouseGoods
ids = set(Order.objects.filter(notes__contains='P4E4E').values_list('id', flat=True))
ids |= set(OrderItem.objects.filter(product__slug__startswith='p4e4e').values_list('order_id', flat=True))
ids |= set(Order.objects.filter(parent_order_id__in=ids).values_list('id', flat=True))
no, _ = Order.objects.filter(id__in=ids).delete()
nr, _ = CommissionRule.objects.filter(name__startswith='P4E4E').delete()
nm, _ = Merchant.objects.filter(name__startswith='P4E4E').delete()
ng, _ = StockMovement.objects.filter(sku__product__slug__startswith='p4e4e').delete()
nw, _ = WarehouseGoods.objects.filter(product__slug__startswith='p4e4e').delete()
np, _ = Product.objects.filter(slug__startswith='p4e4e').delete()
nc, _ = Category.objects.filter(name__startswith='P4E4E').delete()
nu, _ = get_user_model().objects.filter(username__in=['p4e4e_admin', 'p4e4e_user']).delete()
print('CLEANUP orders=%d rules=%d merchants=%d movements=%d goods=%d products=%d categories=%d users=%d' % (no, nr, nm, ng, nw, np, nc, nu))
" 2>&1 | grep CLEANUP | tail -1
}

# 重建用户（超管 + 买家，随机密码）
create_fixtures(){
  "$PY" "$BACK_DIR/manage.py" shell -c "
import os
from django.contrib.auth import get_user_model
U = get_user_model()
for name, is_super in (('p4e4e_admin', True), ('p4e4e_user', False)):
    u = U.objects.filter(username=name).first()
    if u is None:
        u = U.objects.create_user(username=name, password=os.environ['P4E4E_PWD'])
    else:
        u.set_password(os.environ['P4E4E_PWD'])
    u.is_superuser = is_super
    u.is_staff = is_super
    u.save()
print('FIXTURES ok')
" 2>&1 | grep FIXTURES | tail -1
}

# 全链履约：创建 → 支付 → 发货 → 完成（返回 OID_/ONO_ 变量）
run_order(){ # file product_id sku_id qty
  local file=$1 pid=$2 sku=$3 qty=$4
  local body oid ono
  body=$(printf '{"items":[{"product_id":%s,"sku_id":%s,"quantity":%s}],"receiver":%s,"channel_code":"mall","order_type":"product","payment_method":"alipay","notes":"P4E4E %s"}' "$pid" "$sku" "$qty" "$RECEIVER" "$file")
  req "创建订单($file)" 201 "$OUT/o_$file.json" "${UAUTH[@]}" -X POST "$BASE/api/orders/create/" -d "$body"
  oid=$(jget "$OUT/o_$file.json" "['id']")
  ono=$(jget "$OUT/o_$file.json" "['order_number']")
  req "支付订单($file)" 200 "$OUT/o_${file}_p.json" "${UAUTH[@]}" -X POST "$BASE/api/orders/$oid/pay/" -d '{"payment_method":"alipay"}'
  req "发货($file)" 200 "$OUT/o_${file}_s.json" "${AUTH[@]}" -X PUT "$BASE/api/orders/$oid/transition/" -d '{"status":"shipped","reason":"E2E 发货"}'
  req "完成($file)" 200 "$OUT/o_${file}_c.json" "${UAUTH[@]}" -X PUT "$BASE/api/orders/$oid/complete/" -d '{}'
  ast_eq "订单终态($file)" "delivered" "$(jget "$OUT/o_${file}_c.json" "['status']")"
  eval "OID_$file=$oid"
  eval "ONO_$file=$ono"
}

echo "== 0. 预清理 + 用户重建 =="
cleanup_all
FIXTURES=$(create_fixtures)
echo "  $FIXTURES"
ast_eq "用户重建" "FIXTURES ok" "$FIXTURES"

echo "== 1. 登录 + 权限门控 =="
# 匿名访问 401
req "匿名访问结算单 401" 401 "$OUT/anon.json" "$BASE/api/settlement/settlements/" -H "$H"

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

# 普通买家无 finance 权限 → 403
req "买家访问结算单 403" 403 "$OUT/u_settle.json" "${UAUTH[@]}" "$BASE/api/settlement/settlements/"
req "买家访问台账 403" 403 "$OUT/u_txn.json" "${UAUTH[@]}" "$BASE/api/settlement/transactions/"
req "买家建规则 403" 403 "$OUT/u_rule.json" "${UAUTH[@]}" -X POST "$BASE/api/settlement/commission-rules/" -d '{"name":"x","rate":"0.01"}'

echo "== 2. 抽佣规则 CRUD =="
# 默认规则（无类目）：种子里已有「种子·全场默认 5%」时复用之（临时改 2%，退出时还原原费率），无种子时新建
req "预检规则列表" 200 "$OUT/rule_pre.json" "${AUTH[@]}" "$BASE/api/settlement/commission-rules/"
DEFAULT_RULE=$("$PY" -c "
import json
rows = json.load(open('$OUT/rule_pre.json'))
d = next((r for r in rows if r.get('category') is None), None)
print('%s|%s|%s' % (d['id'], d['name'], d['rate']) if d else '')
" 2>/dev/null)
if [ -n "$DEFAULT_RULE" ]; then
  R0_REUSED=1
  R0_ID=${DEFAULT_RULE%%|*}
  R0_REST=${DEFAULT_RULE#*|}
  R0_NAME=${R0_REST%%|*}
  R0_RATE=${R0_REST##*|}
  R0_BODY=$("$PY" -c 'import json,sys;print(json.dumps({"name":sys.argv[1],"rate":"0.02"}))' "$R0_NAME")
  req "复用种子默认规则(临时 2%)" 200 "$OUT/rule0.json" "${AUTH[@]}" -X PUT "$BASE/api/settlement/commission-rules/$R0_ID/" -d "$R0_BODY"
  # 退出时还原种子默认规则（正常结束与中途失败都还原；cleanup 删除测试用户后 token 失效，
  # 故成功路径在 §9 cleanup 之前调用，trap 只兜底异常退出）
  restore_default_rule(){
    if [ "${R0_RESTORED:-0}" = "1" ]; then
      return 0
    fi
    "$PY" -c 'import json,sys;print(json.dumps({"name":sys.argv[1],"rate":sys.argv[2]}))' "$R0_NAME" "$R0_RATE" > "$OUT/rule0_restore.json" 2>/dev/null
    curl -s -o /dev/null -X PUT "$BASE/api/settlement/commission-rules/$R0_ID/" \
      -H "$H" -H "Authorization: Token $ATOKEN" -H "$J" -d @"$OUT/rule0_restore.json" || true
    R0_RESTORED=1
    :
  }
  trap restore_default_rule EXIT
else
  R0_REUSED=0
  req "创建默认规则" 201 "$OUT/rule0.json" "${AUTH[@]}" -X POST "$BASE/api/settlement/commission-rules/" -d '{"name":"P4E4E 默认规则","rate":"0.02"}'
  R0_ID=$(jget "$OUT/rule0.json" "['id']")
fi
ast_eq "默认规则 category 空" "None" "$(jget "$OUT/rule0.json" "['category']")"
ast_eq "默认规则费率 0.02" "0.0200" "$(jget "$OUT/rule0.json" "['rate']")"
# 重复默认规则 → 400
req "重复默认规则 400" 400 "$OUT/rule0d.json" "${AUTH[@]}" -X POST "$BASE/api/settlement/commission-rules/" -d '{"name":"P4E4E 默认规则2","rate":"0.03"}'
ast_eq "报默认规则已存在" "True" "$(jhas "$OUT/rule0d.json" '默认')"
# 非法费率
req "非法费率 1.5 → 400" 400 "$OUT/ruleX.json" "${AUTH[@]}" -X POST "$BASE/api/settlement/commission-rules/" -d '{"name":"P4E4E 非法","rate":"1.5"}'

echo "== 3. 夹具：类目树 + 入驻商 + 商品 + 库存 =="
# 类目树：父 → 子（slug 显式指定：slugify 会把中英混合名归并为同一 slug）
req "创建父类目" 201 "$OUT/catp.json" "${AUTH[@]}" -X POST "$BASE/api/content/categories/create/" -d '{"name":"P4E4E 父类目","slug":"p4e4e-catp"}'
CATP_ID=$(jget "$OUT/catp.json" "['id']")
BODY=$(printf '{"name":"P4E4E 子类目","slug":"p4e4e-catc","parent_id":%s}' "$CATP_ID")
req "创建子类目" 201 "$OUT/catc.json" "${AUTH[@]}" -X POST "$BASE/api/content/categories/create/" -d "$BODY"
CATC_ID=$(jget "$OUT/catc.json" "['id']")
ast_ne "类目树 ID" "" "$CATC_ID"
# 临时类目（删除规则用）
req "创建临时类目" 201 "$OUT/catt.json" "${AUTH[@]}" -X POST "$BASE/api/content/categories/create/" -d '{"name":"P4E4E 临时类目","slug":"p4e4e-catt"}'
CATT_ID=$(jget "$OUT/catt.json" "['id']")

# 父/子类目规则（父先 0.08 再更新 0.10，覆盖 update 路径）
BODY=$(printf '{"name":"P4E4E 父类目规则","rate":"0.08","category":%s}' "$CATP_ID")
req "创建父类目规则" 201 "$OUT/rule1.json" "${AUTH[@]}" -X POST "$BASE/api/settlement/commission-rules/" -d "$BODY"
R1_ID=$(jget "$OUT/rule1.json" "['id']")
BODY=$(printf '{"name":"P4E4E 父类目规则","rate":"0.10","category":%s}' "$CATP_ID")
req "更新父类目规则费率" 200 "$OUT/rule1u.json" "${AUTH[@]}" -X PUT "$BASE/api/settlement/commission-rules/$R1_ID/" -d "$BODY"
ast_eq "父规则费率 0.10" "0.1000" "$(jget "$OUT/rule1u.json" "['rate']")"
BODY=$(printf '{"name":"P4E4E 子类目规则","rate":"0.05","category":%s}' "$CATC_ID")
req "创建子类目规则" 201 "$OUT/rule2.json" "${AUTH[@]}" -X POST "$BASE/api/settlement/commission-rules/" -d "$BODY"
R2_ID=$(jget "$OUT/rule2.json" "['id']")
BODY=$(printf '{"name":"P4E4E 子类目规则2","rate":"0.06","category":%s}' "$CATC_ID")
req "重复子类目规则 400" 400 "$OUT/rule2d.json" "${AUTH[@]}" -X POST "$BASE/api/settlement/commission-rules/" -d "$BODY"
# 临时规则创建后删除
BODY=$(printf '{"name":"P4E4E 临时规则","rate":"0.01","category":%s}' "$CATT_ID")
req "创建临时规则" 201 "$OUT/rule3.json" "${AUTH[@]}" -X POST "$BASE/api/settlement/commission-rules/" -d "$BODY"
R3_ID=$(jget "$OUT/rule3.json" "['id']")
req "删除临时规则" 200 "$OUT/rule3d.json" "${AUTH[@]}" -X DELETE "$BASE/api/settlement/commission-rules/$R3_ID/"
ast_eq "删除提示" "True" "$(jhas "$OUT/rule3d.json" '已删除')"
req "规则列表" 200 "$OUT/rulel.json" "${AUTH[@]}" "$BASE/api/settlement/commission-rules/"
RULE_CHK=$("$PY" -c "
import json
ids = [r['id'] for r in json.load(open('$OUT/rulel.json'))]
print('%s|%s' % (sum(1 for i in ($R0_ID, $R1_ID, $R2_ID) if i in ids), $R3_ID not in ids))
" 2>/dev/null)
ast_eq "列表含3条+临时已删" "3|True" "$RULE_CHK"

# 入驻商：甲（规则计佣）/ 乙（商家覆盖 0.12）/ 丁（默认 2%）/ 丙（无台账，批量跳过）
BODY='{"name":"P4E4E 甲入驻商","contact_name":"张三","phone":"13800000001"}'
req "创建甲" 201 "$OUT/m1.json" "${AUTH[@]}" -X POST "$BASE/api/merchants/create/" -d "$BODY"
M1_ID=$(jget "$OUT/m1.json" "['id']")
req "通过甲" 200 "$OUT/m1a.json" "${AUTH[@]}" -X POST "$BASE/api/merchants/$M1_ID/approve/" -d '{}'
BODY='{"name":"P4E4E 乙入驻商","contact_name":"李四","phone":"13800000002","commission_rate":"0.12"}'
req "创建乙(覆盖 12%)" 201 "$OUT/m2.json" "${AUTH[@]}" -X POST "$BASE/api/merchants/create/" -d "$BODY"
M2_ID=$(jget "$OUT/m2.json" "['id']")
req "通过乙" 200 "$OUT/m2a.json" "${AUTH[@]}" -X POST "$BASE/api/merchants/$M2_ID/approve/" -d '{}'
BODY='{"name":"P4E4E 丙入驻商","contact_name":"王五","phone":"13800000003"}'
req "创建丙" 201 "$OUT/m3.json" "${AUTH[@]}" -X POST "$BASE/api/merchants/create/" -d "$BODY"
M3_ID=$(jget "$OUT/m3.json" "['id']")
req "通过丙" 200 "$OUT/m3a.json" "${AUTH[@]}" -X POST "$BASE/api/merchants/$M3_ID/approve/" -d '{}'
BODY='{"name":"P4E4E 丁入驻商","contact_name":"赵六","phone":"13800000004"}'
req "创建丁" 201 "$OUT/m4.json" "${AUTH[@]}" -X POST "$BASE/api/merchants/create/" -d "$BODY"
M4_ID=$(jget "$OUT/m4.json" "['id']")
req "通过丁" 200 "$OUT/m4a.json" "${AUTH[@]}" -X POST "$BASE/api/merchants/$M4_ID/approve/" -d '{}'

WID=$("$PY" "$BACK_DIR/manage.py" shell -c "
from warehouse.models import Warehouse
print(Warehouse.objects.filter(is_active=True).order_by('-is_default','id').first().id)" 2>&1 | tail -1)
ast_ne "默认仓库ID" "" "$WID"

# create_product 名称 标题 价格 输出前缀 [类目ID]
create_product(){
  local name=$1 title=$2 price=$3 file=$4 cat=$5
  local body
  if [ -n "$cat" ]; then
    body=$(printf '{"title":"%s","content":"<p>E2E</p>","status":"published","price":"%s","categories":[%s]}' "$title" "$price" "$cat")
  else
    body=$(printf '{"title":"%s","content":"<p>E2E</p>","status":"published","price":"%s"}' "$title" "$price")
  fi
  req "$name" 201 "$OUT/$file.json" "${AUTH[@]}" -X POST "$BASE/api/products/create/" -d "$body"
  local pid sid sbody q
  pid=$(jget "$OUT/$file.json" "['id']")
  req "$name 详情" 200 "$OUT/$file-d.json" "${AUTH[@]}" "$BASE/api/products/$pid/"
  sid=$(jget "$OUT/$file-d.json" "['skus'][0]['id']")
  sbody=$(printf '{"sku_id":%s,"warehouse_id":%s,"change_quantity":100,"remark":"P4E4E 期初"}' "$sid" "$WID")
  req "$name 库存100" 200 "$OUT/$file-st.json" "${AUTH[@]}" -X POST "$BASE/api/warehouse/goods/adjust/" -d "$sbody"
  q=$(jget "$OUT/$file-st.json" "['quantity']")
  ast_eq "$name 库存落账" "100" "$q"
  eval "PID_$file=$pid"
  eval "SKU_$file=$sid"
}

create_product "创建甲商品A(子类目)" "P4E4E-MA 甲商品A" "40.00" pa "$CATC_ID"
create_product "创建甲商品B(父类目)" "P4E4E-MA 甲商品B" "50.00" pb "$CATP_ID"
create_product "创建乙商品(无类目)" "P4E4E-MB 乙商品" "30.00" pc ""
create_product "创建自营商品" "P4E4E Self Product 自营商品" "15.00" ps ""
create_product "创建丁商品(无类目)" "P4E4E-MD 丁商品" "30.00" pd ""

assign_merchant(){
  local pid=$1 mid=$2 name=$3 file=$4
  local body
  body=$(printf '{"product_ids":[%s],"merchant_id":%s}' "$pid" "$mid")
  req "$name" 200 "$OUT/$file.json" "${AUTH[@]}" -X POST "$BASE/api/merchants/assign-products/" -d "$body"
}
assign_merchant "$PID_pa" "$M1_ID" "甲商品A归甲" as1
assign_merchant "$PID_pb" "$M1_ID" "甲商品B归甲" as2
assign_merchant "$PID_pc" "$M2_ID" "乙商品归乙" as3
assign_merchant "$PID_pd" "$M4_ID" "丁商品归丁" as4

RECEIVER='{"name":"张三","phone":"13800000000","province":"北京市","city":"北京市","district":"朝阳区","detail":"望京SOHO T1","postal_code":"100102"}'

echo "== 4. 订单履约 → 台账留痕 =="
run_order oa "$PID_pa" "$SKU_pa" 1
run_order ob "$PID_pb" "$SKU_pb" 1
run_order oc "$PID_pc" "$SKU_pc" 1
run_order os "$PID_ps" "$SKU_ps" 1
run_order od "$PID_pd" "$SKU_pd" 1

req "台账-甲 2 条" 200 "$OUT/tx_m1.json" "${AUTH[@]}" "$BASE/api/settlement/transactions/?merchant=$M1_ID&page_size=50"
ast_eq "甲台账 count=2" "2" "$(jget "$OUT/tx_m1.json" "['count']")"
TX_A=$("$PY" -c "
import json
d = json.load(open('$OUT/tx_m1.json'))['results']
row = [r for r in d if r['order_number']=='$ONO_oa' and r['type']=='sale'][0]
print('%s|%s|%s' % (row['amount'], row['commission'], row['rate_snapshot']))
" 2>/dev/null)
ast_eq "甲A销售台账 40/2/0.05" "40.00|2.00|0.0500" "$TX_A"
TX_B=$("$PY" -c "
import json
d = json.load(open('$OUT/tx_m1.json'))['results']
row = [r for r in d if r['order_number']=='$ONO_ob' and r['type']=='sale'][0]
print('%s|%s|%s' % (row['amount'], row['commission'], row['rate_snapshot']))
" 2>/dev/null)
ast_eq "甲B销售台账 50/5/0.10(沿父链)" "50.00|5.00|0.1000" "$TX_B"

req "台账-乙 1 条" 200 "$OUT/tx_m2.json" "${AUTH[@]}" "$BASE/api/settlement/transactions/?merchant=$M2_ID&page_size=50"
TX_C=$("$PY" -c "
import json
d = json.load(open('$OUT/tx_m2.json'))['results']
row = d[0]
print('%s|%s|%s' % (row['amount'], row['commission'], row['rate_snapshot']))
" 2>/dev/null)
ast_eq "乙销售台账 30/3.6/0.12(商家覆盖)" "30.00|3.60|0.1200" "$TX_C"

req "台账-丁 1 条" 200 "$OUT/tx_m4.json" "${AUTH[@]}" "$BASE/api/settlement/transactions/?merchant=$M4_ID&page_size=50"
ast_eq "丁销售台账 count=1" "1" "$(jget "$OUT/tx_m4.json" "['count']")"
TX_D=$("$PY" -c "
import json
d = json.load(open('$OUT/tx_m4.json'))['results']
row = d[0]
print('%s|%s|%s' % (row['amount'], row['commission'], row['rate_snapshot']))
" 2>/dev/null)
ast_eq "丁销售台账 30/0.6/0.02(默认规则)" "30.00|0.60|0.0200" "$TX_D"

# 自营不记账（默认规则不适用于自营履约单元）
req "自营无台账" 200 "$OUT/tx_self.json" "${AUTH[@]}" "$BASE/api/settlement/transactions/?order_number=$ONO_os"
ast_eq "自营台账 count=0" "0" "$(jget "$OUT/tx_self.json" "['count']")"

echo "== 5. 退款冲销 =="
BODY=$(printf '{"order_id":%s,"type":"return_refund","amount":40,"reason":"E2E 退货"}' "$OID_oa")
req "售后申请 201" 201 "$OUT/as_apply.json" "${UAUTH[@]}" -X POST "$BASE/api/aftersale/apply/" -d "$BODY"
AID=$(jget "$OUT/as_apply.json" "['id']")
BODY=$(printf '{"aftersale_id":%s,"action":"approve"}' "$AID")
req "售后审核通过" 200 "$OUT/as_audit.json" "${AUTH[@]}" -X POST "$BASE/api/admin/aftersale/audit/" -d "$BODY"
ast_eq "待退货" "waiting_return" "$(jget "$OUT/as_audit.json" "['status']")"
BODY=$(printf '{"aftersale_id":%s}' "$AID")
req "确认退货" 200 "$OUT/as_return.json" "${AUTH[@]}" -X POST "$BASE/api/admin/aftersale/confirm_return/" -d "$BODY"
req "订单A终态" 200 "$OUT/oa_r.json" "${UAUTH[@]}" "$BASE/api/orders/$OID_oa/"
ast_eq "订单A refunded" "refunded" "$(jget "$OUT/oa_r.json" "['status']")"

req "台账-甲 3 条" 200 "$OUT/tx_m1b.json" "${AUTH[@]}" "$BASE/api/settlement/transactions/?merchant=$M1_ID&page_size=50"
ast_eq "甲台账 count=3" "3" "$(jget "$OUT/tx_m1b.json" "['count']")"
TX_R=$("$PY" -c "
import json
d = json.load(open('$OUT/tx_m1b.json'))['results']
row = [r for r in d if r['order_number']=='$ONO_oa' and r['type']=='refund'][0]
print('%s|%s|%s' % (row['amount'], row['commission'], row['rate_snapshot']))
" 2>/dev/null)
ast_eq "退款冲销 -40/-2/0.05" "-40.00|-2.00|0.0500" "$TX_R"

echo "== 6. 结算单生成 =="
# 单商家生成（甲）：90 - 5 - 40 = 45
BODY=$(printf '{"merchant_id":%s,"period_start":"%s","period_end":"%s","notes":"E2E 甲"}' "$M1_ID" "$TODAY" "$TODAY")
req "生成甲结算单 201" 201 "$OUT/st1.json" "${AUTH[@]}" -X POST "$BASE/api/settlement/settlements/generate/" -d "$BODY"
ST1_ID=$(jget "$OUT/st1.json" "['id']")
ST1_NO=$(jget "$OUT/st1.json" "['number']")
ast_eq "结算单号 ST 前缀" "True" "$("$PY" -c "import json;print(json.load(open('$OUT/st1.json'))['number'].startswith('ST'))" 2>/dev/null)"
ast_eq "甲销售额 90.00" "90.00" "$(jget "$OUT/st1.json" "['total_sales']")"
ast_eq "甲抽佣净额 5.00" "5.00" "$(jget "$OUT/st1.json" "['platform_commission']")"
ast_eq "甲退款 40.00" "40.00" "$(jget "$OUT/st1.json" "['refund_amount']")"
ast_eq "甲结算金额 45.00" "45.00" "$(jget "$OUT/st1.json" "['settlement_amount']")"
ast_eq "甲结算单 3 条明细" "3" "$("$PY" -c "import json;print(len(json.load(open('$OUT/st1.json'))['entries']))" 2>/dev/null)"
ast_eq "甲状态 pending" "pending" "$(jget "$OUT/st1.json" "['status']")"
# 重复生成 → 400
req "甲重复生成 400" 400 "$OUT/st1d.json" "${AUTH[@]}" -X POST "$BASE/api/settlement/settlements/generate/" -d "$BODY"
ast_eq "报已存在结算单" "True" "$(jhas "$OUT/st1d.json" '已存在结算单')"
# 台账已附着：settled=true 4 条 / settled=false 0 条
req "甲已结算 3 条" 200 "$OUT/tx_m1s.json" "${AUTH[@]}" "$BASE/api/settlement/transactions/?merchant=$M1_ID&settled=true&page_size=50"
ast_eq "settled=true count=3" "3" "$(jget "$OUT/tx_m1s.json" "['count']")"
req "甲未结算 0 条" 200 "$OUT/tx_m1u.json" "${AUTH[@]}" "$BASE/api/settlement/transactions/?merchant=$M1_ID&settled=false&page_size=50"
ast_eq "settled=false count=0" "0" "$(jget "$OUT/tx_m1u.json" "['count']")"

# 批量生成（不传 merchant_id）：乙生成、甲/丙跳过
BODY=$(printf '{"period_start":"%s","period_end":"%s"}' "$TODAY" "$TODAY")
req "批量生成" 201 "$OUT/stb.json" "${AUTH[@]}" -X POST "$BASE/api/settlement/settlements/generate/" -d "$BODY"
ast_eq "批量含乙结算" "True" "$("$PY" -c "
import json
d = json.load(open('$OUT/stb.json'))
print(any(c['merchant']==$M2_ID for c in d['created']))" 2>/dev/null)"
ast_eq "批量跳过甲(已存在)" "True" "$("$PY" -c "
import json
d = json.load(open('$OUT/stb.json'))
print(any(s['reason'] and '已存在结算单' in s['reason'] for s in d['skipped']))" 2>/dev/null)"
ast_eq "批量跳过丙(无台账)" "True" "$("$PY" -c "
import json
d = json.load(open('$OUT/stb.json'))
print(any('没有未结算台账' in s['reason'] for s in d['skipped']))" 2>/dev/null)"
ST2_ID=$("$PY" -c "
import json
d = json.load(open('$OUT/stb.json'))
print([c['id'] for c in d['created'] if c['merchant']==$M2_ID][0])" 2>/dev/null)
# 丁也参与了批量（台账存在且未结算）——批量是「全部已通过入驻商」语义
req "乙结算详情" 200 "$OUT/st2.json" "${AUTH[@]}" "$BASE/api/settlement/settlements/$ST2_ID/"
ast_eq "乙销售额 30.00" "30.00" "$(jget "$OUT/st2.json" "['total_sales']")"
ast_eq "乙抽佣 3.60" "3.60" "$(jget "$OUT/st2.json" "['platform_commission']")"
ast_eq "乙结算金额 26.40" "26.40" "$(jget "$OUT/st2.json" "['settlement_amount']")"

echo "== 7. 状态机（确认 → 打款） =="
req "乙未确认先打款 400" 400 "$OUT/st2p.json" "${AUTH[@]}" -X PUT "$BASE/api/settlement/settlements/$ST2_ID/pay/"
ast_eq "报须先确认" "True" "$(jhas "$OUT/st2p.json" '只有已确认')"
req "甲确认" 200 "$OUT/st1c.json" "${AUTH[@]}" -X PUT "$BASE/api/settlement/settlements/$ST1_ID/confirm/"
ast_eq "甲已确认" "confirmed" "$(jget "$OUT/st1c.json" "['status']")"
ast_ne "确认时间落值" "None" "$(jget "$OUT/st1c.json" "['confirmed_at']")"
req "甲重复确认 400" 400 "$OUT/st1c2.json" "${AUTH[@]}" -X PUT "$BASE/api/settlement/settlements/$ST1_ID/confirm/"
ast_eq "报只有待确认" "True" "$(jhas "$OUT/st1c2.json" '只有待确认')"
req "甲打款" 200 "$OUT/st1p.json" "${AUTH[@]}" -X PUT "$BASE/api/settlement/settlements/$ST1_ID/pay/"
ast_eq "甲已打款" "paid" "$(jget "$OUT/st1p.json" "['status']")"
ast_ne "打款时间落值" "None" "$(jget "$OUT/st1p.json" "['paid_at']")"
req "结算单列表" 200 "$OUT/stl.json" "${AUTH[@]}" "$BASE/api/settlement/settlements/?page_size=50"
ast_eq "列表含甲单号" "True" "$("$PY" -c "
import json
d = json.load(open('$OUT/stl.json'))
print(any(r['number']=='$ST1_NO' and r['status']=='paid' for r in d['results']))" 2>/dev/null)"

echo "== 8. 台账筛选/搜索 + 删除守卫 =="
req "退款筛选" 200 "$OUT/tx_r.json" "${AUTH[@]}" "$BASE/api/settlement/transactions/?merchant=$M1_ID&type=refund"
ast_eq "退款 count=1" "1" "$(jget "$OUT/tx_r.json" "['count']")"
ast_eq "退款含结算单号" "$ST1_NO" "$(jget "$OUT/tx_r.json" "['results'][0]['settlement_number']")"
req "订单号搜索" 200 "$OUT/tx_q.json" "${AUTH[@]}" "$BASE/api/settlement/transactions/?order_number=$ONO_ob"
ast_eq "搜索命中 1" "1" "$(jget "$OUT/tx_q.json" "['count']")"
req "丁已结算 1 条" 200 "$OUT/tx_ds.json" "${AUTH[@]}" "$BASE/api/settlement/transactions/?merchant=$M4_ID&settled=true"
ast_eq "丁 settled=true 1" "1" "$(jget "$OUT/tx_ds.json" "['count']")"

# 删除守卫：甲有订单 → 订单守卫；戊（仅结算单+台账）→ 结算单守卫；己（仅台账）→ 台账守卫
GX=$("$PY" "$BACK_DIR/manage.py" shell -c "
from datetime import date
from decimal import Decimal
from merchants.models import Merchant
from settlement.models import SettlementEntry
from settlement.services import generate_settlement
for name, code in (('P4E4E 戊入驻商', 'P4E4E-WU'), ('P4E4E 己入驻商', 'P4E4E-JI')):
    m = Merchant.objects.create(name=name, code=code, status='approved')
    SettlementEntry.objects.create(
        merchant=m, order_number='P4E4E-GUARD',
        type='sale', amount=Decimal('10.00'), commission=Decimal('1.00'),
        rate_snapshot=Decimal('0.1000'))
    if name.endswith('戊入驻商'):
        generate_settlement(m, date.today(), date.today())
print('GUARD OK')" 2>&1 | grep GUARD | tail -1)
ast_eq "守卫夹具创建" "GUARD OK" "$GX"
M5_ID=$("$PY" "$BACK_DIR/manage.py" shell -c "
from merchants.models import Merchant
print(Merchant.objects.get(name='P4E4E 戊入驻商').id)" 2>&1 | tail -1)
M6_ID=$("$PY" "$BACK_DIR/manage.py" shell -c "
from merchants.models import Merchant
print(Merchant.objects.get(name='P4E4E 己入驻商').id)" 2>&1 | tail -1)

req "删除甲 400(订单)" 400 "$OUT/d_m1.json" "${AUTH[@]}" -X DELETE "$BASE/api/merchants/$M1_ID/delete/"
ast_eq "报关联订单" "True" "$(jhas "$OUT/d_m1.json" '关联订单')"
req "删除戊 400(结算单)" 400 "$OUT/d_m5.json" "${AUTH[@]}" -X DELETE "$BASE/api/merchants/$M5_ID/delete/"
ast_eq "报存在结算单" "True" "$(jhas "$OUT/d_m5.json" '结算单')"
req "删除己 400(台账)" 400 "$OUT/d_m6.json" "${AUTH[@]}" -X DELETE "$BASE/api/merchants/$M6_ID/delete/"
ast_eq "报存在台账" "True" "$(jhas "$OUT/d_m6.json" '结算台账')"

echo "== 9. 终清理与核验 =="
# 先还原种子默认规则（此时超管 token 仍有效；cleanup 会删除测试用户使 token 失效）
if [ "${R0_REUSED:-0}" = "1" ]; then
  restore_default_rule
  req "种子默认规则回读" 200 "$OUT/rule0_restore_check.json" "${AUTH[@]}" "$BASE/api/settlement/commission-rules/$R0_ID/"
  ast_eq "种子默认规则费率已还原" "$R0_RATE" "$(jget "$OUT/rule0_restore_check.json" "['rate']")"
fi
cleanup_all
REMAIN=$("$PY" "$BACK_DIR/manage.py" shell -c "
from django.contrib.auth import get_user_model
from merchants.models import Merchant
from content.models import Category
from settlement.models import CommissionRule, Settlement, SettlementEntry
from products.models import Product
from orders.models import Order
n = (get_user_model().objects.filter(username__in=['p4e4e_admin', 'p4e4e_user']).count()
     + Merchant.objects.filter(name__startswith='P4E4E').count()
     + Category.objects.filter(name__startswith='P4E4E').count()
     + CommissionRule.objects.filter(name__startswith='P4E4E').count()
     + Settlement.objects.filter(merchant__name__startswith='P4E4E').count()
     + SettlementEntry.objects.filter(merchant__name__startswith='P4E4E').count()
     + Product.objects.filter(slug__startswith='p4e4e').count()
     + Order.objects.filter(notes__contains='P4E4E').count())
print('REMAIN %d' % n)
" 2>&1 | grep REMAIN | tail -1)
ast_eq "测试数据已清空" "REMAIN 0" "$REMAIN"

echo
echo "========================================"
echo "P4-4 E2E 结果：PASS=$PASS FAIL=$FAIL"
echo "========================================"
[ "$FAIL" -eq 0 ]
