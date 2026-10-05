#!/bin/bash
# M2 商品浏览主链路 全链路 E2E（D23：首页/列表/详情/加购后端契约）
#
# 覆盖 5 组场景（共 42 断言）：
#   0  预清理 + 夹具重建（M2E2E 前缀：商品A(单SKU价10/库存5+销量7)/商品B(双SKU价20/30)/
#      分类/仓库/已确认订单/测试用户，可重复执行）
#   1  公开商品浏览：搜索 q → 排序 price/-sales/-id → 分页（匿名，无 Token）
#   2  商品详情与图片：A 单 SKU 价格/库存 → B 价格区间/双 SKU → 图片接口 → 404
#   3  分类树包含测试分类（下拉筛选数据源）
#   4  登录 + 加购：匿名 401 → 随机密码测试账号登录 → 加购 → count/items 核验
#   5  终清理与核验（REMAIN 0）
#
# 用法（测试账号密码脚本内随机生成，只存变量、不落仓库）：
#   bash back/docs/test/m2_product_e2e.sh
#
# 前置：后端运行于 127.0.0.1:8020（租户 #1 = localhost）。
# 说明：开始与结束均清理 M2E2E 前缀数据；中途失败可重跑；连续两次运行结果一致（幂等）。
# 兼容：macOS 自带 bash 3.2——请求体先写入变量，命令替换内不嵌套转义引号。

set -u

BASE=${BASE:-http://127.0.0.1:8020}
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
BACK_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
PY="$BACK_DIR/.venv/bin/python"
OUT=${OUT:-/tmp/m2_e2e_out}
rm -rf "$OUT" && mkdir -p "$OUT"

E2E_USER=m2e2e_user
E2E_PWD=$("$PY" -c 'import secrets;print(secrets.token_urlsafe(12))')
export M2E2E_PWD="$E2E_PWD"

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

# 清理 M2E2E 前缀数据（订单先删以解除 SKU/商品 PROTECT；租户平面=default）
cleanup_all(){
  "$PY" "$BACK_DIR/manage.py" shell -c "
from django.contrib.auth import get_user_model
from orders.models import Order
from products.models import Product, Sku
from content.models import Category
from warehouse.models import StockMovement, WarehouseGoods, Warehouse
no, _ = Order.objects.filter(order_number__startswith='M2E2E').delete()
nm, _ = StockMovement.objects.filter(sku__code__startswith='M2E2E').delete()
nw, _ = WarehouseGoods.objects.filter(sku__code__startswith='M2E2E').delete()
ns, _ = Sku.objects.filter(code__startswith='M2E2E').delete()
np, _ = Product.objects.filter(slug__startswith='m2e2e-').delete()
nwh, _ = Warehouse.objects.filter(code='M2E2E-WH').delete()
nc, _ = Category.objects.filter(slug__startswith='m2e2e-').delete()
nu, _ = get_user_model().objects.filter(username='m2e2e_user').delete()
print('CLEANUP orders=%d movements=%d wg=%d skus=%d products=%d wh=%d cats=%d users=%d'
      % (no, nm, nw, ns, np, nwh, nc, nu))
" 2>&1 | grep CLEANUP | tail -1
}

# 重建夹具并回传 ID（商品A：单SKU 价10 库存5，另有 7 件已确认销量；商品B：双SKU 价20/30）
create_fixtures(){
  "$PY" "$BACK_DIR/manage.py" shell -c "
import os
from decimal import Decimal
from django.contrib.auth import get_user_model
from content.models import Category
from orders.models import Channel, Order, OrderItem
from products.models import Product, Sku
from warehouse.models import Warehouse
from warehouse.services import record_movement

wh, _ = Warehouse.objects.get_or_create(code='M2E2E-WH', defaults={'name': 'M2E2E 仓库', 'is_active': True})
cat, _ = Category.objects.get_or_create(slug='m2e2e-cat', defaults={'name': 'M2E2E分类'})

pa = Product.objects.create(title='M2E2E 商品A', slug='m2e2e-a', status='published',
                            summary='单规格商品', content='<p>M2E2E A</p>', has_specs=False,
                            material_type='finished')
pa.categories.add(cat)
pb = Product.objects.create(title='M2E2E 商品B', slug='m2e2e-b', status='published',
                            summary='双规格商品', content='<p>M2E2E B</p>', has_specs=True,
                            material_type='finished')
pb.categories.add(cat)

sa = Sku.objects.create(product=pa, code='M2E2E-A-S1', price=Decimal('10.00'), is_active=True)
sb1 = Sku.objects.create(product=pb, code='M2E2E-B-S1', price=Decimal('30.00'), is_active=True)
sb2 = Sku.objects.create(product=pb, code='M2E2E-B-S2', price=Decimal('20.00'), is_active=True)
record_movement(sa, wh, 'adjust', quantity=5, remark='M2E2E 期初')
record_movement(sb1, wh, 'adjust', quantity=3, remark='M2E2E 期初')
record_movement(sb2, wh, 'adjust', quantity=3, remark='M2E2E 期初')

ch, _ = Channel.objects.get_or_create(code='mall', defaults={'name': '商城'})
o = Order.objects.create(channel=ch, order_number='M2E2E-SALES-1', status='confirmed',
                         total_amount=Decimal('70.00'), final_amount=Decimal('70.00'),
                         payment_method='confirm')
OrderItem.objects.create(order=o, product=pa, sku=sa, quantity=7,
                         unit_price=Decimal('10.00'), total_price=Decimal('70.00'),
                         sku_code=sa.code, product_name=pa.title)

U = get_user_model()
u = U.objects.filter(username='m2e2e_user').first()
if u:
    u.set_password(os.environ['M2E2E_PWD'])
    u.save()
else:
    U.objects.create_user(username='m2e2e_user', password=os.environ['M2E2E_PWD'])

print('FIXLINE PA=%d PB=%d SKUA=%d SKUB1=%d SKUB2=%d CAT=%d' % (pa.id, pb.id, sa.id, sb1.id, sb2.id, cat.id))
" 2>&1 | grep '^FIXLINE ' | tail -1
}

echo "== 0. 预清理 + 夹具重建 =="
cleanup_all
FIXLINE=$(create_fixtures)
eval "${FIXLINE#FIXLINE }"
echo "  夹具: PA=$PA PB=$PB SKUA=$SKUA SKUB1=$SKUB1 SKUB2=$SKUB2 CAT=$CAT"

echo "== 1. 公开商品浏览（匿名） =="
req "搜索 q=M2E2E" 200 "$OUT/s1.json" -H "$H" "$BASE/api/products/?q=M2E2E&page_size=20"
ast_eq "搜索命中 count>=2" "True" "$(jget "$OUT/s1.json" "['count']>=2")"
HIT_A=$("$PY" -c "
import json
titles = [r['title'] for r in json.load(open('$OUT/s1.json'))['results']]
print('YES' if 'M2E2E 商品A' in titles and 'M2E2E 商品B' in titles else 'NO')
" 2>/dev/null)
ast_eq "搜索命中 A/B 两商品" "YES" "$HIT_A"

req "按分类 category_id" 200 "$OUT/s2.json" -H "$H" "$BASE/api/products/?category_id=$CAT&page_size=20"
ast_eq "分类命中 count>=2" "True" "$(jget "$OUT/s2.json" "['count']>=2")"

req "排序 price(升)" 200 "$OUT/s3.json" -H "$H" "$BASE/api/products/?q=M2E2E&ordering=price"
ast_eq "price 升序首个=A" "M2E2E 商品A" "$(jget "$OUT/s3.json" "['results'][0]['title']")"

req "排序 -sales(销量)" 200 "$OUT/s4.json" -H "$H" "$BASE/api/products/?q=M2E2E&ordering=-sales"
ast_eq "销量降序首个=A(7件)" "M2E2E 商品A" "$(jget "$OUT/s4.json" "['results'][0]['title']")"

req "排序 -id(新品)" 200 "$OUT/s5.json" -H "$H" "$BASE/api/products/?q=M2E2E&ordering=-id"
ast_eq "新品排序首个=B(较新)" "M2E2E 商品B" "$(jget "$OUT/s5.json" "['results'][0]['title']")"

req "分页 page_size=1&page=2" 200 "$OUT/s6.json" -H "$H" "$BASE/api/products/?q=M2E2E&page_size=1&page=2"
P2LEN=$("$PY" -c "import json;print(len(json.load(open('$OUT/s6.json'))['results']))" 2>/dev/null)
ast_eq "第2页返回1条" "1" "$P2LEN"
ast_eq "页码回显" "2" "$(jget "$OUT/s6.json" "['page']")"

echo "== 2. 商品详情与图片（匿名） =="
req "详情A" 200 "$OUT/d1.json" -H "$H" "$BASE/api/products/$PA/"
ast_eq "A 起价" "10.00" "$(jget "$OUT/d1.json" "['price_min']")"
ast_eq "A 最高价" "10.00" "$(jget "$OUT/d1.json" "['price_max']")"
ast_eq "A 库存(SKU汇总)" "5" "$(jget "$OUT/d1.json" "['stock']")"
ALEN=$("$PY" -c "import json;print(len(json.load(open('$OUT/d1.json'))['skus']))" 2>/dev/null)
ast_eq "A 单SKU" "1" "$ALEN"
ast_eq "A sku 库存" "5" "$(jget "$OUT/d1.json" "['skus'][0]['stock']")"

req "详情B" 200 "$OUT/d2.json" -H "$H" "$BASE/api/products/$PB/"
ast_eq "B 起价" "20.00" "$(jget "$OUT/d2.json" "['price_min']")"
ast_eq "B 最高价" "30.00" "$(jget "$OUT/d2.json" "['price_max']")"
ast_eq "B 库存合计" "6" "$(jget "$OUT/d2.json" "['stock']")"
BLEN=$("$PY" -c "import json;print(len(json.load(open('$OUT/d2.json'))['skus']))" 2>/dev/null)
ast_eq "B 双SKU" "2" "$BLEN"

req "图片接口A" 200 "$OUT/img.json" -H "$H" "$BASE/api/products/$PA/images/"
IMGLIST=$("$PY" -c "
import json
print('YES' if isinstance(json.load(open('$OUT/img.json')), list) else 'NO')
" 2>/dev/null)
ast_eq "图片返回列表" "YES" "$IMGLIST"

req "详情不存在 404" 404 "$OUT/d404.json" -H "$H" "$BASE/api/products/999999/"

echo "== 3. 分类树 =="
req "分类树" 200 "$OUT/cats.json" -H "$H" "$BASE/api/products/categories/"
HASCAT=$("$PY" -c "
import json
def walk(nodes):
    for n in nodes:
        if n.get('name') == 'M2E2E分类':
            return True
        if walk(n.get('children') or []):
            return True
    return False
data = json.load(open('$OUT/cats.json'))
print('YES' if walk(data['results'] if isinstance(data, dict) else data) else 'NO')
" 2>/dev/null)
ast_eq "分类树含 M2E2E分类" "YES" "$HASCAT"

echo "== 4. 登录 + 加购（Token） =="
BODY=$(printf '{"product_id":%s,"sku_id":%s,"quantity":2}' "$PA" "$SKUA")
req "匿名加购 401" 401 "$OUT/canon.json" -X POST "$BASE/api/cart/add/" -H "$H" -H "$J" -d "$BODY"

BODY=$(printf '{"username":"%s","password":"%s"}' "$E2E_USER" "$E2E_PWD")
req "测试账号登录" 200 "$OUT/login.json" -X POST "$BASE/api/auth/login/" -H "$H" -H "$J" -d "$BODY"
TOKEN=$(jget "$OUT/login.json" "['token']")
ast_ne "登录签发 token" "" "$TOKEN"
AUTH=( -H "$H" -H "Authorization: Token $TOKEN" -H "$J" )

BODY=$(printf '{"product_id":%s,"sku_id":%s,"quantity":2}' "$PA" "$SKUA")
req "登录后加购" 200 "$OUT/add.json" "${AUTH[@]}" -X POST "$BASE/api/cart/add/" -d "$BODY"
ast_ne "加购返回 item_id" "" "$(jget "$OUT/add.json" "['item_id']")"

req "购物车件数" 200 "$OUT/cnt.json" "${AUTH[@]}" "$BASE/api/cart/count/"
ast_eq "count=2" "2" "$(jget "$OUT/cnt.json" "['count']")"

req "购物车明细" 200 "$OUT/items.json" "${AUTH[@]}" "$BASE/api/cart/items/"
ast_eq "明细行 sku_id" "$SKUA" "$(jget "$OUT/items.json" "['results'][0]['sku_id']")"
ast_eq "明细行数量" "2" "$(jget "$OUT/items.json" "['results'][0]['quantity']")"
ast_eq "明细行单价" "10.00" "$(jget "$OUT/items.json" "['results'][0]['price']")"

echo "== 5. 终清理与核验 =="
cleanup_all
REMAIN=$("$PY" "$BACK_DIR/manage.py" shell -c "
from django.contrib.auth import get_user_model
from orders.models import Order
from products.models import Product, Sku
from content.models import Category
from warehouse.models import Warehouse
n = (Product.objects.filter(slug__startswith='m2e2e-').count()
     + Sku.objects.filter(code__startswith='M2E2E').count()
     + Order.objects.filter(order_number__startswith='M2E2E').count()
     + Category.objects.filter(slug__startswith='m2e2e-').count()
     + Warehouse.objects.filter(code='M2E2E-WH').count()
     + get_user_model().objects.filter(username='m2e2e_user').count())
print('REMAIN %d' % n)
" 2>&1 | grep REMAIN | tail -1)
ast_eq "测试数据已清空" "REMAIN 0" "$REMAIN"

echo
echo "========================================"
echo "M2 E2E 结果：PASS=$PASS FAIL=$FAIL"
echo "========================================"
[ "$FAIL" -eq 0 ]
