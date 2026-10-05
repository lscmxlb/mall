#!/bin/bash
# P4-6 自媒体渠道底座与抖音全链路 E2E（D15：渠道类插件复用 service_plugins 协议 + DouyinListing）
#
# 覆盖 9 组场景（共 90+ 断言）：
#   0  预清理 + 用户夹具（P4E6E 前缀：无权限用户，可重复执行）
#   1  [控制台] 抖音插件开通链路：申请（tenant_own）/重复申请 400/审核/缺配置启用 400
#      /保存配置（密文落库 + 掩码回显）/启用/目录核验
#   2  [租户] 超管登录 + 菜单种子下发（/channels/douyin + media:douyin:* 键）+ 角色种子核验
#      （tenant_admin 三键齐全、merchant_owner 零泄漏）
#   3  权限门控：匿名 401 / 无权限用户四端点 403 / 超管通行 / 无权限用户菜单与键隔离
#   4  同步链路：草稿拒绝 400 / 无 SKU 拒绝 400（sync_message 落库）/发布后同步 mock
#      （external_id= mock_douyin_<id>）/重复同步幂等/序列化器键/不存在商品 404
#   5  上下架：未同步 400 / 上架 / 幂等 / 下架 / 幂等 / 不存在商品 404 / 平台状态快照落库
#   6  列表筛选：search / synced=1|0 / status / 无匹配 / 分页键
#   7  停用插件门禁：停用后同步 400「未开通插件」/上架 400/同状态下架 no-op 200/存量列表可查
#   8  终清理与核验（REMAIN 0：商品/SKU/listing/库存/用户/开通记录全零）
#
# 用法（密码只从环境变量读取，不写入仓库）：
#   export PLATFORM_PWD=...   # 平台超管 platform_admin
#   export T1_PWD=...         # 租户 #1 超管 admin
#   bash back/docs/test/p4_6_douyin_e2e.sh
#
# 前置：后端运行于 127.0.0.1:8020（租户 #1 = localhost，DEBUG=True 走确定性 mock）。
# 说明：开始与结尾清理全部测试数据；中途失败可重跑（重跑自动清残留）；连续两次运行结果一致（幂等）。
# 兼容：macOS 自带 bash 3.2——请求体先写入变量/文件，命令替换内不嵌套转义引号。

set -u

BASE=${BASE:-http://127.0.0.1:8020}
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
BACK_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
PY="$BACK_DIR/.venv/bin/python"
OUT=${OUT:-/tmp/p4_6_e2e_out}
rm -rf "$OUT" && mkdir -p "$OUT"

: "${PLATFORM_PWD:?请先 export PLATFORM_PWD（平台超管 platform_admin 密码）}"
: "${T1_PWD:?请先 export T1_PWD（租户超管 admin 密码）}"
PLATFORM_USER=${PLATFORM_USER:-platform_admin}
STAFF_USER=${STAFF_USER:-admin}
TENANT=local

E2E_USER=p4e6e_user
E2E_PWD=$("$PY" -c 'import secrets;print(secrets.token_urlsafe(12))')
export P4E6E_PWD="$E2E_PWD"

H='Host: localhost'
J='Content-Type: application/json'
PASS=0; FAIL=0
ok(){ PASS=$((PASS+1)); echo "  [PASS] $1 = $2"; }
bad(){ FAIL=$((FAIL+1)); echo "  [FAIL] $1: 期望 $2，实际 $3"; }
ast_eq(){ if [ "$2" = "$3" ]; then ok "$1" "$3"; else bad "$1" "$2" "$3"; fi; }
ast_ne(){ if [ "$2" != "$3" ]; then ok "$1" "$3"; else bad "$1" "!= $2" "$3"; fi; }
ast_has(){ case "$3" in *"$2"*) ok "$1" "$3";; *) bad "$1" "包含 $2" "$3";; esac; }
jget(){ "$PY" -c "import json;d=json.load(open('$1'));print(d$2)" 2>/dev/null || true; }

req(){
  local name=$1 expected=$2 file=$3; shift 3
  local code
  code=$(curl -s -o "$file" -w '%{http_code}' "$@")
  ast_eq "$name" "$expected" "$code"
}

# dbsh "python 代码"：过滤 manage.py shell 横幅后回显
dbsh(){
  "$PY" "$BACK_DIR/manage.py" shell -c "$1" 2>/dev/null | grep -v 'objects imported automatically' | sed '/^$/d'
}

# 清理 P4E6E 前缀数据（租户平面=default；库存/GD 先删再删商品，最后删用户与插件开通记录）
cleanup_all(){
  "$PY" "$BACK_DIR/manage.py" shell -c "
from django.db.models import Q
from django.contrib.auth import get_user_model
from listings.models import DouyinListing
from products.models import Product, Sku
from service_plugins.models import TenantPlugin
from warehouse.models import StockMovement, WarehouseGoods
U = get_user_model()
nm, _ = StockMovement.objects.filter(sku__code__startswith='P4E6E').delete()
nw, _ = WarehouseGoods.objects.filter(product__slug__startswith='p4e6e').delete()
nsku, _ = Sku.objects.filter(Q(code__startswith='P4E6E') | Q(product__slug__startswith='p4e6e')).delete()
np, _ = Product.objects.filter(Q(slug__startswith='p4e6e') | Q(title__startswith='P4E6E')).delete()
ndl, _ = DouyinListing.objects.filter(product__slug__startswith='p4e6e').delete()
nu, _ = U.objects.filter(username__startswith='p4e6e').delete()
nt, _ = TenantPlugin.objects.filter(tenant__code='$TENANT', plugin__code='douyin').delete()
remain = 'prod=%d sku=%d dl=%d goods=%d mov=%d user=%d tp=%d' % (
    Product.objects.filter(Q(slug__startswith='p4e6e') | Q(title__startswith='P4E6E')).count(),
    Sku.objects.filter(Q(code__startswith='P4E6E') | Q(product__slug__startswith='p4e6e')).count(),
    DouyinListing.objects.filter(product__slug__startswith='p4e6e').count(),
    WarehouseGoods.objects.filter(product__slug__startswith='p4e6e').count(),
    StockMovement.objects.filter(sku__code__startswith='P4E6E').count(),
    U.objects.filter(username__startswith='p4e6e').count(),
    TenantPlugin.objects.filter(tenant__code='$TENANT', plugin__code='douyin').count(),
)
print('DB CLEANUP mov=%d wg=%d sku=%d prod=%d dl=%d user=%d tp=%d' % (nm, nw, nsku, np, ndl, nu, nt))
print('DB REMAIN ' + remain)
" 2>&1 | grep '^DB REMAIN' | tail -1
}

# assert_clean "标签"：全域清理并断言残留全零
assert_clean(){
  local label=$1 DONE ZERO_OK
  DONE=$(cleanup_all)
  ast_has "$label 清理输出" "DB REMAIN" "$DONE"
  ZERO_OK=$(echo "$DONE" | "$PY" -c "
import re, sys
pairs = dict(re.findall(r'(\w+)=(\d+)', sys.stdin.read()))
print('YES' if pairs and all(v == '0' for v in pairs.values()) else 'NO:' + str(pairs))
")
  ast_eq "$label 残留为 0" "YES" "$ZERO_OK"
}

# 重建无权限用户夹具（随机密码，仅存环境变量）
create_fixtures(){
  "$PY" "$BACK_DIR/manage.py" shell -c "
import os
from django.contrib.auth import get_user_model
U = get_user_model()
u = U.objects.filter(username='$E2E_USER').first()
if u is None:
    u = U.objects.create_user(username='$E2E_USER', password=os.environ['P4E6E_PWD'])
else:
    u.set_password(os.environ['P4E6E_PWD'])
u.is_superuser = False
u.is_staff = False
u.save()
print('FIXTURES ok')
" 2>&1 | grep FIXTURES | tail -1
}

echo "== 0. 预清理 + 用户夹具 =="
assert_clean "预清理"
FIXTURES=$(create_fixtures)
ast_eq "用户夹具重建" "FIXTURES ok" "$FIXTURES"

echo "== 1. [控制台] 抖音插件开通链路 =="
"$PY" -c "import json,os;print(json.dumps({'username':os.environ.get('PLATFORM_USER','platform_admin'),'password':os.environ['PLATFORM_PWD']}))" > "$OUT/login_body.json"
req "控制台登录" 200 "$OUT/login.json" -X POST -H "$J" --data-binary @"$OUT/login_body.json" "$BASE/console/api/auth/login/"
PTOKEN=$(jget "$OUT/login.json" "['token']")
ast_ne "控制台 Token 非空" "" "$PTOKEN"
PAUTH=( -H "Authorization: Token $PTOKEN" -H "$J" )

req "申请（tenant_own）" 200 "$OUT/a1.json" -X POST "${PAUTH[@]}" -d '{"plugin":"douyin","action":"apply","credential_mode":"tenant_own","note":"P4E6E"}' "$BASE/console/api/tenants/$TENANT/service-plugins/action/"
ast_eq "申请后状态" "applied|待审核|tenant_own" "$(jget "$OUT/a1.json" "['status']")|$(jget "$OUT/a1.json" "['status_label']")|$(jget "$OUT/a1.json" "['credential_mode']")"
req "重复申请 → 400" 400 "$OUT/a2.json" -X POST "${PAUTH[@]}" -d '{"plugin":"douyin","action":"apply"}' "$BASE/console/api/tenants/$TENANT/service-plugins/action/"
ast_has "重复申请提示" "请勿重复申请" "$(jget "$OUT/a2.json" "['detail']")"
req "待审核直接启用 → 400" 400 "$OUT/a3.json" -X POST "${PAUTH[@]}" -d '{"plugin":"douyin","action":"enable"}' "$BASE/console/api/tenants/$TENANT/service-plugins/action/"
ast_has "启用门禁提示" "需审核通过后方可启用" "$(jget "$OUT/a3.json" "['detail']")"
req "审核通过" 200 "$OUT/a4.json" -X POST "${PAUTH[@]}" -d '{"plugin":"douyin","action":"approve","note":"P4E6E 通过"}' "$BASE/console/api/tenants/$TENANT/service-plugins/action/"
ast_eq "审核后状态" "approved|已通过" "$(jget "$OUT/a4.json" "['status']")|$(jget "$OUT/a4.json" "['status_label']")"
req "缺配置启用 → 400" 400 "$OUT/a5.json" -X POST "${PAUTH[@]}" -d '{"plugin":"douyin","action":"enable"}' "$BASE/console/api/tenants/$TENANT/service-plugins/action/"
ast_has "缺配置提示" "配置未完成" "$(jget "$OUT/a5.json" "['detail']")"

req "保存租户配置" 200 "$OUT/c1.json" -X POST "${PAUTH[@]}" -d '{"plugin":"douyin","config":{"shop_id":"P4E6E-SHOP","app_key":"p4e6e-ak","app_secret":"p4e6e-as"}}' "$BASE/console/api/tenants/$TENANT/service-plugins/config/"
C1=$("$PY" -c "
import json
d = json.load(open('$OUT/c1.json'))
print('%s|%s|%s|%s|%s' % (d['config']['shop_id'], d['config']['app_key'],
      d['config']['app_secret'], d['config_ready'], len(d['missing_config_keys'])))")
ast_eq "配置回显（明文/掩码/就绪）" "P4E6E-SHOP|p4e6e-ak|******|True|0" "$C1"
ENC=$(dbsh "
from service_plugins.models import TenantPlugin
from tenants.security import decrypt_secret
tp = TenantPlugin.objects.get(tenant__code='$TENANT', plugin__code='douyin')
raw = tp.config.get('app_secret', '')
print('RAW_OK' if raw.startswith('gAAAA') and raw != 'p4e6e-as' else 'RAW_BAD')
print('DEC=' + decrypt_secret(raw))
print('SHOP_PLAIN=' + str(tp.config.get('shop_id', '')))
")
ast_has "app_secret Fernet 密文落库" "RAW_OK" "$ENC"
ast_has "app_secret 可解密回原文" "DEC=p4e6e-as" "$ENC"
ast_has "shop_id 明文存储" "SHOP_PLAIN=P4E6E-SHOP" "$ENC"

req "配置就绪后启用" 200 "$OUT/a6.json" -X POST "${PAUTH[@]}" -d '{"plugin":"douyin","action":"enable"}' "$BASE/console/api/tenants/$TENANT/service-plugins/action/"
ast_eq "启用后状态" "enabled|已启用" "$(jget "$OUT/a6.json" "['status']")|$(jget "$OUT/a6.json" "['status_label']")"
req "插件详情租户清单" 200 "$OUT/detail.json" "${PAUTH[@]}" "$BASE/console/api/service-plugins/douyin/"
ast_eq "详情（channel 分类/就绪/enabled）" "channel|渠道|True|enabled" "$(jget "$OUT/detail.json" "['plugin']['category']")|$(jget "$OUT/detail.json" "['plugin']['category_label']")|$(jget "$OUT/detail.json" "['tenants'][0]['config_ready']")|$(jget "$OUT/detail.json" "['tenants'][0]['status']")"

echo "== 2. [租户] 超管登录 + 菜单/角色种子核验 =="
BODY=$(printf '{"username":"%s","password":"%s"}' "$STAFF_USER" "$T1_PWD")
req "租户超管登录" 200 "$OUT/slogin.json" -H "$H" -X POST -H "$J" -d "$BODY" "$BASE/api/auth/login/"
STOKEN=$(jget "$OUT/slogin.json" "['token']")
ast_ne "租户超管 Token 非空" "" "$STOKEN"
SAUTH=( -H "$H" -H "Authorization: Token $STOKEN" -H "$J" )

req "超管菜单树" 200 "$OUT/menu.json" "${SAUTH[@]}" "$BASE/api/roles/menus/mine/"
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
print('%s|%s|%s' % (
    '/channels/douyin' in routes,
    all(k in keys for k in ('media:douyin:view','media:douyin:sync','media:douyin:shelf')),
    d['data_scope']))" 2>/dev/null)
ast_eq "菜单/键/范围（/channels/douyin + 三键 + all）" "True|True|all" "$MENU_CHK"

ROLES=$(dbsh "
from roles.models import Role, RoleMenu
r = Role.objects.get(role_code='tenant_admin')
rows = list(RoleMenu.objects.filter(role=r, menu__permission_key__startswith='media:douyin:').select_related('menu'))
keys = {rm.menu.permission_key for rm in rows}
m = Role.objects.filter(role_code='merchant_owner').first()
n = RoleMenu.objects.filter(role=m, menu__permission_key__startswith='media:douyin:').count() if m else -1
print('ROWS=%d KEYS_OK=%s MOROWS=%d' % (len(rows), keys == {'media:douyin:view','media:douyin:sync','media:douyin:shelf'}, n))
")
ast_eq "tenant_admin 三键种子/merchant_owner 零泄漏" "ROWS=3 KEYS_OK=True MOROWS=0" "$ROLES"

echo "== 3. 权限门控 =="
req "匿名列表 → 401" 401 "$OUT/an1.json" -H "$H" "$BASE/api/media/douyin/listings/"
req "匿名同步 → 401" 401 "$OUT/an2.json" -H "$H" -X POST "$BASE/api/media/douyin/listings/1/sync/"

BODY=$(printf '{"username":"%s","password":"%s"}' "$E2E_USER" "$E2E_PWD")
req "无权限用户登录" 200 "$OUT/ulogin.json" -H "$H" -X POST -H "$J" -d "$BODY" "$BASE/api/auth/login/"
UTOKEN=$(jget "$OUT/ulogin.json" "['token']")
ast_ne "无权限用户 Token 非空" "" "$UTOKEN"
UAUTH=( -H "$H" -H "Authorization: Token $UTOKEN" -H "$J" )
req "无权限列表 → 403" 403 "$OUT/u1.json" "${UAUTH[@]}" "$BASE/api/media/douyin/listings/"
req "无权限同步 → 403" 403 "$OUT/u2.json" "${UAUTH[@]}" -X POST "$BASE/api/media/douyin/listings/1/sync/"
req "无权限上架 → 403" 403 "$OUT/u3.json" "${UAUTH[@]}" -X POST "$BASE/api/media/douyin/listings/1/on-sale/"
req "无权限下架 → 403" 403 "$OUT/u4.json" "${UAUTH[@]}" -X POST "$BASE/api/media/douyin/listings/1/off-sale/"

req "无权限用户菜单树" 200 "$OUT/umenu.json" "${UAUTH[@]}" "$BASE/api/roles/menus/mine/"
UMENU=$("$PY" -c "
import json
d = json.load(open('$OUT/umenu.json'))
routes = []
def walk(ns):
    for n in ns:
        routes.append(n['route_path'])
        walk(n.get('children') or [])
walk(d['results'])
keys = d['permission_keys']
print('%s|%s|%s' % (
    '/channels/douyin' not in routes,
    not any(k.startswith('media:') for k in keys),
    d['data_scope']))" 2>/dev/null)
ast_eq "无权限菜单/键/范围（无 /channels/douyin / 无 media: 键 / self）" "True|True|self" "$UMENU"

echo "== 4. 同步链路 =="
req "超管列表基线" 200 "$OUT/l0.json" "${SAUTH[@]}" "$BASE/api/media/douyin/listings/?search=P4E6E"
ast_eq "基线 count=0" "0" "$(jget "$OUT/l0.json" "['count']")"

BODY='{"title":"P4E6E 抖音甲商品","content":"<p>P4E6E</p>","status":"draft","price":"66.00"}'
req "创建草稿商品" 201 "$OUT/p1.json" "${SAUTH[@]}" -X POST "$BASE/api/products/create/" -d "$BODY"
PID1=$(jget "$OUT/p1.json" "['id']")
ast_ne "甲商品 ID 非空" "" "$PID1"
req "草稿同步 → 400" 400 "$OUT/n1.json" "${SAUTH[@]}" -X POST "$BASE/api/media/douyin/listings/$PID1/sync/"
ast_has "草稿提示" "商品未发布" "$(jget "$OUT/n1.json" "['error']")"
req "发布商品" 200 "$OUT/p2.json" "${SAUTH[@]}" -X PATCH "$BASE/api/products/$PID1/update/" -d '{"status":"published"}'

PID2=$(dbsh "
from products.models import Product
p = Product.objects.create(title='P4E6E 无SKU商品', content='P4E6E 无 SKU', status='published')
print('PID2=%d' % p.pk)
" | grep PID2= | sed 's/PID2=//')
ast_ne "无SKU商品 ID 非空" "" "$PID2"
req "无有效 SKU 同步 → 400" 400 "$OUT/n2.json" "${SAUTH[@]}" -X POST "$BASE/api/media/douyin/listings/$PID2/sync/"
ast_has "无 SKU 提示" "商品无有效 SKU" "$(jget "$OUT/n2.json" "['error']")"
N2MSG=$(dbsh "
from listings.models import DouyinListing
l = DouyinListing.objects.get(product_id=$PID2)
print('MSG_OK=%s EXT_EMPTY=%s' % ('无有效 SKU' in l.sync_message, l.external_id == ''))
")
ast_eq "失败原因落库 sync_message" "MSG_OK=True EXT_EMPTY=True" "$N2MSG"

req "同步商品（mock）" 200 "$OUT/sy1.json" "${SAUTH[@]}" -X POST "$BASE/api/media/douyin/listings/$PID1/sync/"
ast_eq "mock external_id" "mock_douyin_$PID1" "$(jget "$OUT/sy1.json" "['listing']['external_id']")"
ast_eq "平台状态快照" "approved" "$(jget "$OUT/sy1.json" "['listing']['external_status']")"
ast_eq "同步后本地状态 off_sale" "off_sale" "$(jget "$OUT/sy1.json" "['listing']['status']")"
ast_ne "最近同步时间非空" "" "$(jget "$OUT/sy1.json" "['listing']['last_synced_at']")"
SER=$("$PY" -c "
import json
d = json.load(open('$OUT/sy1.json'))['listing']
ks = set(d)
print('%s|%s|%s' % (d['product_title'], d['price_min'],
      {'product_id','product_title','price_min','image_url','status','external_id','external_status','last_synced_at','sync_message'} <= ks))")
ast_eq "序列化器键与价格" "P4E6E 抖音甲商品|66.00|True" "$SER"
req "重复同步幂等" 200 "$OUT/sy2.json" "${SAUTH[@]}" -X POST "$BASE/api/media/douyin/listings/$PID1/sync/"
ast_eq "重复同步 external_id 不变" "mock_douyin_$PID1" "$(jget "$OUT/sy2.json" "['listing']['external_id']")"
ast_has "同步成功信息" "模拟同步成功" "$(jget "$OUT/sy2.json" "['listing']['sync_message']")"
req "不存在商品同步 → 404" 404 "$OUT/n3.json" "${SAUTH[@]}" -X POST "$BASE/api/media/douyin/listings/99999999/sync/"
ast_eq "404 提示" "商品不存在" "$(jget "$OUT/n3.json" "['error']")"

echo "== 5. 上下架 =="
req "未同步直接上架 → 400" 400 "$OUT/sh0.json" "${SAUTH[@]}" -X POST "$BASE/api/media/douyin/listings/$PID2/on-sale/"
ast_has "先同步提示" "请先将商品同步到抖音" "$(jget "$OUT/sh0.json" "['error']")"
req "上架" 200 "$OUT/sh1.json" "${SAUTH[@]}" -X POST "$BASE/api/media/douyin/listings/$PID1/on-sale/"
ast_eq "上架后状态/提示" "on_sale|商品已在抖音上架" "$(jget "$OUT/sh1.json" "['status']")|$(jget "$OUT/sh1.json" "['message']")"
EXT1=$(dbsh "
from listings.models import DouyinListing
l = DouyinListing.objects.get(product_id=$PID1)
print('EXT=%s SYNC=%s' % (l.external_status, l.sync_message))
")
ast_eq "平台快照 on_sale/上架成功" "EXT=on_sale SYNC=上架成功" "$EXT1"
req "重复上架幂等" 200 "$OUT/sh2.json" "${SAUTH[@]}" -X POST "$BASE/api/media/douyin/listings/$PID1/on-sale/"
ast_eq "重复上架状态" "on_sale" "$(jget "$OUT/sh2.json" "['status']")"
req "下架" 200 "$OUT/sh3.json" "${SAUTH[@]}" -X POST "$BASE/api/media/douyin/listings/$PID1/off-sale/"
ast_eq "下架后状态/提示" "off_sale|商品已在抖音下架" "$(jget "$OUT/sh3.json" "['status']")|$(jget "$OUT/sh3.json" "['message']")"
req "重复下架幂等" 200 "$OUT/sh4.json" "${SAUTH[@]}" -X POST "$BASE/api/media/douyin/listings/$PID1/off-sale/"
ast_eq "重复下架状态" "off_sale" "$(jget "$OUT/sh4.json" "['status']")"
req "不存在商品上架 → 404" 404 "$OUT/sh5.json" "${SAUTH[@]}" -X POST "$BASE/api/media/douyin/listings/99999999/on-sale/"
req "不存在商品下架 → 404" 404 "$OUT/sh6.json" "${SAUTH[@]}" -X POST "$BASE/api/media/douyin/listings/99999999/off-sale/"

echo "== 6. 列表筛选 =="
req "search 全部" 200 "$OUT/f1.json" "${SAUTH[@]}" "$BASE/api/media/douyin/listings/?search=P4E6E"
F1LEN=$("$PY" -c "import json;print(len(json.load(open('$OUT/f1.json'))['results']))" 2>/dev/null)
ast_eq "search count=2 与分页键" "2|1|20|2" "$(jget "$OUT/f1.json" "['count']")|$(jget "$OUT/f1.json" "['page']")|$(jget "$OUT/f1.json" "['page_size']")|$F1LEN"
req "synced=1" 200 "$OUT/f2.json" "${SAUTH[@]}" "$BASE/api/media/douyin/listings/?search=P4E6E&synced=1"
ast_eq "已同步 count=1 与标题/ID" "1|P4E6E 抖音甲商品|mock_douyin_$PID1" "$(jget "$OUT/f2.json" "['count']")|$(jget "$OUT/f2.json" "['results'][0]['product_title']")|$(jget "$OUT/f2.json" "['results'][0]['external_id']")"
req "synced=0" 200 "$OUT/f3.json" "${SAUTH[@]}" "$BASE/api/media/douyin/listings/?search=P4E6E&synced=0"
ast_eq "未同步 count=1 与标题" "1|P4E6E 无SKU商品" "$(jget "$OUT/f3.json" "['count']")|$(jget "$OUT/f3.json" "['results'][0]['product_title']")"
req "status=off_sale" 200 "$OUT/f4.json" "${SAUTH[@]}" "$BASE/api/media/douyin/listings/?search=P4E6E&status=off_sale"
ast_eq "下架筛选 count=2" "2" "$(jget "$OUT/f4.json" "['count']")"
req "status=on_sale" 200 "$OUT/f5.json" "${SAUTH[@]}" "$BASE/api/media/douyin/listings/?search=P4E6E&status=on_sale"
ast_eq "上架筛选 count=0" "0" "$(jget "$OUT/f5.json" "['count']")"

echo "== 7. 停用插件门禁 =="
req "停用插件" 200 "$OUT/a7.json" -X POST "${PAUTH[@]}" -d '{"plugin":"douyin","action":"disable"}' "$BASE/console/api/tenants/$TENANT/service-plugins/action/"
ast_eq "停用后状态" "disabled|已停用" "$(jget "$OUT/a7.json" "['status']")|$(jget "$OUT/a7.json" "['status_label']")"
req "停用后同步 → 400" 400 "$OUT/dn1.json" "${SAUTH[@]}" -X POST "$BASE/api/media/douyin/listings/$PID1/sync/"
ast_has "未开通提示" "未开通插件" "$(jget "$OUT/dn1.json" "['error']")"
req "停用后上架 → 400" 400 "$OUT/dn2.json" "${SAUTH[@]}" -X POST "$BASE/api/media/douyin/listings/$PID1/on-sale/"
ast_has "未开通提示（上架）" "未开通插件" "$(jget "$OUT/dn2.json" "['error']")"
req "停用后同状态下架 no-op → 200" 200 "$OUT/dn3.json" "${SAUTH[@]}" -X POST "$BASE/api/media/douyin/listings/$PID1/off-sale/"
ast_eq "no-op 不触达插件" "off_sale" "$(jget "$OUT/dn3.json" "['status']")"
req "停用后存量列表可查" 200 "$OUT/dn4.json" "${SAUTH[@]}" "$BASE/api/media/douyin/listings/?search=P4E6E"
ast_eq "存量 count=2" "2" "$(jget "$OUT/dn4.json" "['count']")"

echo "== 8. 终清理与核验 =="
req "删除甲商品" 204 "$OUT/p9.json" "${SAUTH[@]}" -X DELETE "$BASE/api/products/$PID1/delete/"
DONE=$(cleanup_all)
ast_has "清理输出" "DB REMAIN" "$DONE"
ZERO_OK=$(echo "$DONE" | "$PY" -c "
import re, sys
pairs = dict(re.findall(r'(\w+)=(\d+)', sys.stdin.read()))
print('YES' if pairs and all(v == '0' for v in pairs.values()) else 'NO:' + str(pairs))
")
ast_eq "终态残留归零（含插件开通记录）" "YES" "$ZERO_OK"

echo
echo "===== P4-6 E2E 结果：PASS=$PASS FAIL=$FAIL ====="
[ "$FAIL" -eq 0 ] || exit 1
