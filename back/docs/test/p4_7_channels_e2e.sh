#!/bin/bash
# P4-7 视频号 + 小红书渠道商品全链路 E2E（D15：渠道类插件复用 service_plugins 协议 + 两条 listing）
#
# 覆盖 8 组场景（共 120+ 断言）：
#   0  预清理 + 用户夹具（P4E7E 前缀：无权限用户，可重复执行）
#   1  [控制台] 视频号/小红书插件开通链路：申请/审核/缺配置启用 400/保存配置/启用/详情分类
#   2  [租户] 超管登录 + 两渠道菜单种子（/channels/wechat-channels、/channels/xiaohongshu
#      + media:wechat_channels:* / media:xiaohongshu:* 六键）+ 角色种子核验（各 3 行/merchant 零泄漏）
#   3  权限门控：匿名 401 / 无权限用户八端点 403 / 无权限菜单与键隔离
#   4  同步链路（双渠道）：草稿拒绝 400 / 无 SKU 拒绝 400（sync_message 落库）/发布后同步 mock
#      （mock_wxch_/mock_xhs_ 各自前缀）/重复同步幂等/序列化器键/不存在商品 404/两表互不串数据
#   5  上下架（双渠道）：未同步 400 / 上架 / 幂等 / 下架 / 幂等 / 不存在商品 404 / 平台状态快照落库
#   6  列表筛选（双渠道）：search / synced=1|0 / status / 分页键
#   7  停用插件门禁（双渠道）：停用后同步 400「未开通插件」/上架 400/同状态 no-op 200/存量列表可查
#   8  终清理与核验（REMAIN 0：商品/SKU/两表 listing/库存/用户/两条开通记录全零）
#
# 用法（密码只从环境变量读取，不写入仓库）：
#   export PLATFORM_PWD=...   # 平台超管 platform_admin
#   export T1_PWD=...         # 租户 #1 超管 admin
#   bash back/docs/test/p4_7_channels_e2e.sh
#
# 前置：后端运行于 127.0.0.1:8020（租户 #1 = localhost，DEBUG=True 走确定性 mock）。
# 说明：开始与结尾清理全部测试数据；中途失败可重跑（重跑自动清残留）；连续两次运行结果一致（幂等）。
# 兼容：macOS 自带 bash 3.2——请求体先写入变量/文件，命令替换内不嵌套转义引号。

set -u

BASE=${BASE:-http://127.0.0.1:8020}
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
BACK_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
PY="$BACK_DIR/.venv/bin/python"
OUT=${OUT:-/tmp/p4_7_e2e_out}
rm -rf "$OUT" && mkdir -p "$OUT"

: "${PLATFORM_PWD:?请先 export PLATFORM_PWD（平台超管 platform_admin 密码）}"
: "${T1_PWD:?请先 export T1_PWD（租户超管 admin 密码）}"
PLATFORM_USER=${PLATFORM_USER:-platform_admin}
STAFF_USER=${STAFF_USER:-admin}
TENANT=local

E2E_USER=p4e7e_user
E2E_PWD=$("$PY" -c 'import secrets;print(secrets.token_urlsafe(12))')
export P4E7E_PWD="$E2E_PWD"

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

# 渠道清单：code|URL 前缀|mock 前缀|展示名（空格分隔，bash 3.2 友好）
CHANNELS="wechat_channels|wechat-channels|mock_wxch_|视频号 xiaohongshu|xiaohongshu|mock_xhs_|小红书"

# 清理 P4E7E 前缀数据（租户平面=default；库存/GD 先删再删商品，最后删用户与两条开通记录）
cleanup_all(){
  "$PY" "$BACK_DIR/manage.py" shell -c "
from django.db.models import Q
from django.contrib.auth import get_user_model
from listings.models import WechatChannelsListing, XiaohongshuListing
from products.models import Product, Sku
from service_plugins.models import TenantPlugin
from warehouse.models import StockMovement, WarehouseGoods
U = get_user_model()
nm, _ = StockMovement.objects.filter(sku__code__startswith='P4E7E').delete()
nw, _ = WarehouseGoods.objects.filter(product__slug__startswith='p4e7e').delete()
nsku, _ = Sku.objects.filter(Q(code__startswith='P4E7E') | Q(product__slug__startswith='p4e7e')).delete()
np, _ = Product.objects.filter(Q(slug__startswith='p4e7e') | Q(title__startswith='P4E7E')).delete()
nwcl, _ = WechatChannelsListing.objects.filter(product__slug__startswith='p4e7e').delete()
nxhs, _ = XiaohongshuListing.objects.filter(product__slug__startswith='p4e7e').delete()
nu, _ = U.objects.filter(username__startswith='p4e7e').delete()
nt, _ = TenantPlugin.objects.filter(tenant__code='$TENANT', plugin__code__in=['wechat_channels','xiaohongshu']).delete()
remain = 'prod=%d sku=%d wcl=%d xhs=%d goods=%d mov=%d user=%d tp=%d' % (
    Product.objects.filter(Q(slug__startswith='p4e7e') | Q(title__startswith='P4E7E')).count(),
    Sku.objects.filter(Q(code__startswith='P4E7E') | Q(product__slug__startswith='p4e7e')).count(),
    WechatChannelsListing.objects.filter(product__slug__startswith='p4e7e').count(),
    XiaohongshuListing.objects.filter(product__slug__startswith='p4e7e').count(),
    WarehouseGoods.objects.filter(product__slug__startswith='p4e7e').count(),
    StockMovement.objects.filter(sku__code__startswith='P4E7E').count(),
    U.objects.filter(username__startswith='p4e7e').count(),
    TenantPlugin.objects.filter(tenant__code='$TENANT', plugin__code__in=['wechat_channels','xiaohongshu']).count(),
)
print('DB CLEANUP mov=%d wg=%d sku=%d prod=%d wcl=%d xhs=%d user=%d tp=%d' % (nm, nw, nsku, np, nwcl, nxhs, nu, nt))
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
    u = U.objects.create_user(username='$E2E_USER', password=os.environ['P4E7E_PWD'])
else:
    u.set_password(os.environ['P4E7E_PWD'])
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

echo "== 1. [控制台] 视频号/小红书插件开通链路 =="
"$PY" -c "import json,os;print(json.dumps({'username':os.environ.get('PLATFORM_USER','platform_admin'),'password':os.environ['PLATFORM_PWD']}))" > "$OUT/login_body.json"
req "控制台登录" 200 "$OUT/login.json" -X POST -H "$J" --data-binary @"$OUT/login_body.json" "$BASE/console/api/auth/login/"
PTOKEN=$(jget "$OUT/login.json" "['token']")
ast_ne "控制台 Token 非空" "" "$PTOKEN"
PAUTH=( -H "Authorization: Token $PTOKEN" -H "$J" )

for LINE in $CHANNELS; do
  CODE=${LINE%%|*}; REST=${LINE#*|}; URLP=${REST%%|*}; REST=${REST#*|}; MOCKP=${REST%%|*}; LABEL=${REST#*|}
  S="$OUT/plg_$CODE"; mkdir -p "$S"

  req "[$LABEL] 申请（tenant_own）" 200 "$S/a1.json" -X POST "${PAUTH[@]}" -d "{\"plugin\":\"$CODE\",\"action\":\"apply\",\"credential_mode\":\"tenant_own\",\"note\":\"P4E7E\"}" "$BASE/console/api/tenants/$TENANT/service-plugins/action/"
  ast_eq "[$LABEL] 申请后状态" "applied|待审核|tenant_own" "$(jget "$S/a1.json" "['status']")|$(jget "$S/a1.json" "['status_label']")|$(jget "$S/a1.json" "['credential_mode']")"
  req "[$LABEL] 待审核直接启用 → 400" 400 "$S/a2.json" -X POST "${PAUTH[@]}" -d "{\"plugin\":\"$CODE\",\"action\":\"enable\"}" "$BASE/console/api/tenants/$TENANT/service-plugins/action/"
  ast_has "[$LABEL] 启用门禁提示" "需审核通过后方可启用" "$(jget "$S/a2.json" "['detail']")"
  req "[$LABEL] 审核通过" 200 "$S/a3.json" -X POST "${PAUTH[@]}" -d "{\"plugin\":\"$CODE\",\"action\":\"approve\",\"note\":\"P4E7E 通过\"}" "$BASE/console/api/tenants/$TENANT/service-plugins/action/"
  req "[$LABEL] 缺配置启用 → 400" 400 "$S/a4.json" -X POST "${PAUTH[@]}" -d "{\"plugin\":\"$CODE\",\"action\":\"enable\"}" "$BASE/console/api/tenants/$TENANT/service-plugins/action/"
  ast_has "[$LABEL] 缺配置提示" "配置未完成" "$(jget "$S/a4.json" "['detail']")"
  req "[$LABEL] 保存租户配置" 200 "$S/c1.json" -X POST "${PAUTH[@]}" -d "{\"plugin\":\"$CODE\",\"config\":{\"shop_id\":\"P4E7E-SHOP-$CODE\",\"app_key\":\"p4e7e-ak-$CODE\",\"app_secret\":\"p4e7e-as-$CODE\"}}" "$BASE/console/api/tenants/$TENANT/service-plugins/config/"
  CFG=$("$PY" -c "
import json
d = json.load(open('$S/c1.json'))
print('%s|%s|%s|%s' % (d['config']['shop_id'], d['config']['app_secret'], d['config_ready'], len(d['missing_config_keys'])))")
  ast_eq "[$LABEL] 配置回显（明文/掩码/就绪）" "P4E7E-SHOP-$CODE|******|True|0" "$CFG"
  req "[$LABEL] 配置就绪后启用" 200 "$S/a5.json" -X POST "${PAUTH[@]}" -d "{\"plugin\":\"$CODE\",\"action\":\"enable\"}" "$BASE/console/api/tenants/$TENANT/service-plugins/action/"
  ast_eq "[$LABEL] 启用后状态" "enabled|已启用" "$(jget "$S/a5.json" "['status']")|$(jget "$S/a5.json" "['status_label']")"
  req "[$LABEL] 插件详情（分类/就绪/启用）" 200 "$S/detail.json" "${PAUTH[@]}" "$BASE/console/api/service-plugins/$CODE/"
  ast_eq "[$LABEL] 详情口径" "channel|渠道|True|enabled" "$(jget "$S/detail.json" "['plugin']['category']")|$(jget "$S/detail.json" "['plugin']['category_label']")|$(jget "$S/detail.json" "['tenants'][0]['config_ready']")|$(jget "$S/detail.json" "['tenants'][0]['status']")"
done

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
need = ['media:wechat_channels:view','media:wechat_channels:sync','media:wechat_channels:shelf',
        'media:xiaohongshu:view','media:xiaohongshu:sync','media:xiaohongshu:shelf']
print('%s|%s|%s|%s|%s' % (
    '/channels/wechat-channels' in routes,
    '/channels/xiaohongshu' in routes,
    all(k in keys for k in need),
    sorted(k for k in keys if k.startswith('media:wechat_channels:') or k.startswith('media:xiaohongshu:')) == sorted(need),
    d['data_scope']))" 2>/dev/null)
ast_eq "菜单/键/范围（两路由 + 六键 + all）" "True|True|True|True|all" "$MENU_CHK"

ROLES=$(dbsh "
from roles.models import Role, RoleMenu
r = Role.objects.get(role_code='tenant_admin')
wrows = list(RoleMenu.objects.filter(role=r, menu__permission_key__startswith='media:wechat_channels:').select_related('menu'))
xrows = list(RoleMenu.objects.filter(role=r, menu__permission_key__startswith='media:xiaohongshu:').select_related('menu'))
wkeys = {rm.menu.permission_key for rm in wrows}
xkeys = {rm.menu.permission_key for rm in xrows}
m = Role.objects.filter(role_code='merchant_owner').first()
n = RoleMenu.objects.filter(role=m, menu__permission_key__regex=r'^media:(wechat_channels|xiaohongshu):').count() if m else -1
print('W=%d WOK=%s X=%d XOK=%s MO=%d' % (len(wrows), wkeys == {'media:wechat_channels:view','media:wechat_channels:sync','media:wechat_channels:shelf'},
                                           len(xrows), xkeys == {'media:xiaohongshu:view','media:xiaohongshu:sync','media:xiaohongshu:shelf'}, n))
")
ast_eq "tenant_admin 各三键/merchant_owner 零泄漏" "W=3 WOK=True X=3 XOK=True MO=0" "$ROLES"

echo "== 3. 权限门控 =="
for LINE in $CHANNELS; do
  CODE=${LINE%%|*}; REST=${LINE#*|}; URLP=${REST%%|*}; REST=${REST#*|}; MOCKP=${REST%%|*}; LABEL=${REST#*|}
  req "[$LABEL] 匿名列表 → 401" 401 "$OUT/an_$CODE.json" -H "$H" "$BASE/api/media/$URLP/listings/"
  req "[$LABEL] 匿名同步 → 401" 401 "$OUT/an2_$CODE.json" -H "$H" -X POST "$BASE/api/media/$URLP/listings/1/sync/"
done

BODY=$(printf '{"username":"%s","password":"%s"}' "$E2E_USER" "$E2E_PWD")
req "无权限用户登录" 200 "$OUT/ulogin.json" -H "$H" -X POST -H "$J" -d "$BODY" "$BASE/api/auth/login/"
UTOKEN=$(jget "$OUT/ulogin.json" "['token']")
ast_ne "无权限用户 Token 非空" "" "$UTOKEN"
UAUTH=( -H "$H" -H "Authorization: Token $UTOKEN" -H "$J" )
for LINE in $CHANNELS; do
  CODE=${LINE%%|*}; REST=${LINE#*|}; URLP=${REST%%|*}; REST=${REST#*|}; MOCKP=${REST%%|*}; LABEL=${REST#*|}
  req "[$LABEL] 无权限列表 → 403" 403 "$OUT/u1_$CODE.json" "${UAUTH[@]}" "$BASE/api/media/$URLP/listings/"
  req "[$LABEL] 无权限同步 → 403" 403 "$OUT/u2_$CODE.json" "${UAUTH[@]}" -X POST "$BASE/api/media/$URLP/listings/1/sync/"
  req "[$LABEL] 无权限上架 → 403" 403 "$OUT/u3_$CODE.json" "${UAUTH[@]}" -X POST "$BASE/api/media/$URLP/listings/1/on-sale/"
  req "[$LABEL] 无权限下架 → 403" 403 "$OUT/u4_$CODE.json" "${UAUTH[@]}" -X POST "$BASE/api/media/$URLP/listings/1/off-sale/"
done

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
    '/channels/wechat-channels' not in routes and '/channels/xiaohongshu' not in routes,
    not any(k.startswith(('media:wechat_channels:','media:xiaohongshu:')) for k in keys),
    d['data_scope']))" 2>/dev/null)
ast_eq "无权限菜单/键/范围（两路由不可见/渠道键隔离/self）" "True|True|self" "$UMENU"

echo "== 4. 同步链路（双渠道） =="
req "超管列表基线（视频号）" 200 "$OUT/l0.json" "${SAUTH[@]}" "$BASE/api/media/wechat-channels/listings/?search=P4E7E"
ast_eq "基线 count=0" "0" "$(jget "$OUT/l0.json" "['count']")"
req "超管列表基线（小红书）" 200 "$OUT/l0x.json" "${SAUTH[@]}" "$BASE/api/media/xiaohongshu/listings/?search=P4E7E"
ast_eq "基线 count=0（小红书）" "0" "$(jget "$OUT/l0x.json" "['count']")"

BODY='{"title":"P4E7E 渠道甲商品","content":"<p>P4E7E</p>","status":"draft","price":"88.00"}'
req "创建草稿商品" 201 "$OUT/p1.json" "${SAUTH[@]}" -X POST "$BASE/api/products/create/" -d "$BODY"
PID1=$(jget "$OUT/p1.json" "['id']")
ast_ne "甲商品 ID 非空" "" "$PID1"

PID2=$(dbsh "
from products.models import Product
p = Product.objects.create(title='P4E7E 无SKU商品', content='P4E7E 无 SKU', status='published')
print('PID2=%d' % p.pk)
" | grep PID2= | sed 's/PID2=//')
ast_ne "无SKU商品 ID 非空" "" "$PID2"

for LINE in $CHANNELS; do
  CODE=${LINE%%|*}; REST=${LINE#*|}; URLP=${REST%%|*}; REST=${REST#*|}; MOCKP=${REST%%|*}; LABEL=${REST#*|}
  S="$OUT/api_$CODE"; mkdir -p "$S"
  req "[$LABEL] 草稿同步 → 400" 400 "$S/n1.json" "${SAUTH[@]}" -X POST "$BASE/api/media/$URLP/listings/$PID1/sync/"
  ast_has "[$LABEL] 草稿提示" "商品未发布" "$(jget "$S/n1.json" "['error']")"
  req "[$LABEL] 无有效 SKU 同步 → 400" 400 "$S/n2.json" "${SAUTH[@]}" -X POST "$BASE/api/media/$URLP/listings/$PID2/sync/"
  ast_has "[$LABEL] 无 SKU 提示" "商品无有效 SKU" "$(jget "$S/n2.json" "['error']")"
  req "[$LABEL] 不存在商品同步 → 404" 404 "$S/n3.json" "${SAUTH[@]}" -X POST "$BASE/api/media/$URLP/listings/99999999/sync/"
  ast_eq "[$LABEL] 404 提示" "商品不存在" "$(jget "$S/n3.json" "['error']")"
done

N2MSG=$(dbsh "
from listings.models import WechatChannelsListing, XiaohongshuListing
def stat(M):
    l = M.objects.get(product_id=$PID2)
    return 'MSG_OK=%s EXT_EMPTY=%s' % ('无有效 SKU' in l.sync_message, l.external_id == '')
print(stat(WechatChannelsListing) + ' | ' + stat(XiaohongshuListing))
")
ast_eq "失败原因落库 sync_message（两表）" "MSG_OK=True EXT_EMPTY=True | MSG_OK=True EXT_EMPTY=True" "$N2MSG"

req "发布商品" 200 "$OUT/p2.json" "${SAUTH[@]}" -X PATCH "$BASE/api/products/$PID1/update/" -d '{"status":"published"}'

for LINE in $CHANNELS; do
  CODE=${LINE%%|*}; REST=${LINE#*|}; URLP=${REST%%|*}; REST=${REST#*|}; MOCKP=${REST%%|*}; LABEL=${REST#*|}
  S="$OUT/api_$CODE"
  req "[$LABEL] 同步商品（mock）" 200 "$S/sy1.json" "${SAUTH[@]}" -X POST "$BASE/api/media/$URLP/listings/$PID1/sync/"
  ast_eq "[$LABEL] mock external_id" "${MOCKP}$PID1" "$(jget "$S/sy1.json" "['listing']['external_id']")"
  ast_eq "[$LABEL] 平台状态快照" "approved" "$(jget "$S/sy1.json" "['listing']['external_status']")"
  ast_eq "[$LABEL] 同步后本地状态 off_sale" "off_sale" "$(jget "$S/sy1.json" "['listing']['status']")"
  ast_ne "[$LABEL] 最近同步时间非空" "" "$(jget "$S/sy1.json" "['listing']['last_synced_at']")"
  SER=$("$PY" -c "
import json
d = json.load(open('$S/sy1.json'))['listing']
ks = set(d)
print('%s|%s|%s' % (d['product_title'], d['price_min'],
      {'product_id','product_title','price_min','image_url','status','external_id','external_status','last_synced_at','sync_message'} <= ks))")
  ast_eq "[$LABEL] 序列化器键与价格" "P4E7E 渠道甲商品|88.00|True" "$SER"
  req "[$LABEL] 重复同步幂等" 200 "$S/sy2.json" "${SAUTH[@]}" -X POST "$BASE/api/media/$URLP/listings/$PID1/sync/"
  ast_eq "[$LABEL] 重复同步 external_id 不变" "${MOCKP}$PID1" "$(jget "$S/sy2.json" "['listing']['external_id']")"
  ast_has "[$LABEL] 同步成功信息" "模拟同步成功" "$(jget "$S/sy2.json" "['listing']['sync_message']")"
done

echo "== 5. 上下架（双渠道） =="
for LINE in $CHANNELS; do
  CODE=${LINE%%|*}; REST=${LINE#*|}; URLP=${REST%%|*}; REST=${REST#*|}; MOCKP=${REST%%|*}; LABEL=${REST#*|}
  S="$OUT/api_$CODE"
  req "[$LABEL] 未同步直接上架 → 400" 400 "$S/sh0.json" "${SAUTH[@]}" -X POST "$BASE/api/media/$URLP/listings/$PID2/on-sale/"
  ast_has "[$LABEL] 先同步提示" "请先将商品同步到$LABEL" "$(jget "$S/sh0.json" "['error']")"
  req "[$LABEL] 上架" 200 "$S/sh1.json" "${SAUTH[@]}" -X POST "$BASE/api/media/$URLP/listings/$PID1/on-sale/"
  ast_eq "[$LABEL] 上架后状态/提示" "on_sale|商品已在$LABEL上架" "$(jget "$S/sh1.json" "['status']")|$(jget "$S/sh1.json" "['message']")"
  req "[$LABEL] 重复上架幂等" 200 "$S/sh2.json" "${SAUTH[@]}" -X POST "$BASE/api/media/$URLP/listings/$PID1/on-sale/"
  ast_eq "[$LABEL] 重复上架状态" "on_sale" "$(jget "$S/sh2.json" "['status']")"
  req "[$LABEL] 下架" 200 "$S/sh3.json" "${SAUTH[@]}" -X POST "$BASE/api/media/$URLP/listings/$PID1/off-sale/"
  ast_eq "[$LABEL] 下架后状态/提示" "off_sale|商品已在$LABEL下架" "$(jget "$S/sh3.json" "['status']")|$(jget "$S/sh3.json" "['message']")"
  req "[$LABEL] 重复下架幂等" 200 "$S/sh4.json" "${SAUTH[@]}" -X POST "$BASE/api/media/$URLP/listings/$PID1/off-sale/"
  ast_eq "[$LABEL] 重复下架状态" "off_sale" "$(jget "$S/sh4.json" "['status']")"
  req "[$LABEL] 不存在商品上架 → 404" 404 "$S/sh5.json" "${SAUTH[@]}" -X POST "$BASE/api/media/$URLP/listings/99999999/on-sale/"
  req "[$LABEL] 不存在商品下架 → 404" 404 "$S/sh6.json" "${SAUTH[@]}" -X POST "$BASE/api/media/$URLP/listings/99999999/off-sale/"
done

EXT_CHK=$(dbsh "
from listings.models import WechatChannelsListing, XiaohongshuListing
def stat(M):
    l = M.objects.get(product_id=$PID1)
    return 'EXT=%s SYNC=%s' % (l.external_status, l.sync_message)
print(stat(WechatChannelsListing) + ' | ' + stat(XiaohongshuListing))
")
ast_eq "平台快照落库（两表 off_sale/下架成功）" "EXT=off_sale SYNC=下架成功 | EXT=off_sale SYNC=下架成功" "$EXT_CHK"

ISO=$(dbsh "
from listings.models import WechatChannelsListing, XiaohongshuListing
w = WechatChannelsListing.objects.get(product_id=$PID1)
x = XiaohongshuListing.objects.get(product_id=$PID1)
print('ISO=%s WEXT=%s XEXT=%s' % (w.external_id != x.external_id and w.external_id.startswith('mock_wxch_') and x.external_id.startswith('mock_xhs_'), w.external_id, x.external_id))
")
ast_has "两表 external_id 前缀隔离" "ISO=True" "$ISO"

echo "== 6. 列表筛选（双渠道） =="
for LINE in $CHANNELS; do
  CODE=${LINE%%|*}; REST=${LINE#*|}; URLP=${REST%%|*}; REST=${REST#*|}; MOCKP=${REST%%|*}; LABEL=${REST#*|}
  S="$OUT/api_$CODE"
  req "[$LABEL] search 全部" 200 "$S/f1.json" "${SAUTH[@]}" "$BASE/api/media/$URLP/listings/?search=P4E7E"
  F1LEN=$("$PY" -c "import json;print(len(json.load(open('$S/f1.json'))['results']))" 2>/dev/null)
  ast_eq "[$LABEL] search count=2 与分页键" "2|1|20|2" "$(jget "$S/f1.json" "['count']")|$(jget "$S/f1.json" "['page']")|$(jget "$S/f1.json" "['page_size']")|$F1LEN"
  req "[$LABEL] synced=1" 200 "$S/f2.json" "${SAUTH[@]}" "$BASE/api/media/$URLP/listings/?search=P4E7E&synced=1"
  ast_eq "[$LABEL] 已同步 count=1 与标题/ID" "1|P4E7E 渠道甲商品|${MOCKP}$PID1" "$(jget "$S/f2.json" "['count']")|$(jget "$S/f2.json" "['results'][0]['product_title']")|$(jget "$S/f2.json" "['results'][0]['external_id']")"
  req "[$LABEL] synced=0" 200 "$S/f3.json" "${SAUTH[@]}" "$BASE/api/media/$URLP/listings/?search=P4E7E&synced=0"
  ast_eq "[$LABEL] 未同步 count=1 与标题" "1|P4E7E 无SKU商品" "$(jget "$S/f3.json" "['count']")|$(jget "$S/f3.json" "['results'][0]['product_title']")"
  req "[$LABEL] status=off_sale" 200 "$S/f4.json" "${SAUTH[@]}" "$BASE/api/media/$URLP/listings/?search=P4E7E&status=off_sale"
  ast_eq "[$LABEL] 下架筛选 count=2" "2" "$(jget "$S/f4.json" "['count']")"
  req "[$LABEL] status=on_sale" 200 "$S/f5.json" "${SAUTH[@]}" "$BASE/api/media/$URLP/listings/?search=P4E7E&status=on_sale"
  ast_eq "[$LABEL] 上架筛选 count=0" "0" "$(jget "$S/f5.json" "['count']")"
done

echo "== 7. 停用插件门禁（双渠道） =="
for LINE in $CHANNELS; do
  CODE=${LINE%%|*}; REST=${LINE#*|}; URLP=${REST%%|*}; REST=${REST#*|}; MOCKP=${REST%%|*}; LABEL=${REST#*|}
  S="$OUT/api_$CODE"
  req "[$LABEL] 停用插件" 200 "$S/a6.json" -X POST "${PAUTH[@]}" -d "{\"plugin\":\"$CODE\",\"action\":\"disable\"}" "$BASE/console/api/tenants/$TENANT/service-plugins/action/"
  ast_eq "[$LABEL] 停用后状态" "disabled|已停用" "$(jget "$S/a6.json" "['status']")|$(jget "$S/a6.json" "['status_label']")"
  req "[$LABEL] 停用后同步 → 400" 400 "$S/dn1.json" "${SAUTH[@]}" -X POST "$BASE/api/media/$URLP/listings/$PID1/sync/"
  ast_has "[$LABEL] 未开通提示（同步）" "未开通插件" "$(jget "$S/dn1.json" "['error']")"
  req "[$LABEL] 停用后上架 → 400" 400 "$S/dn2.json" "${SAUTH[@]}" -X POST "$BASE/api/media/$URLP/listings/$PID1/on-sale/"
  ast_has "[$LABEL] 未开通提示（上架）" "未开通插件" "$(jget "$S/dn2.json" "['error']")"
  req "[$LABEL] 停用后同状态下架 no-op → 200" 200 "$S/dn3.json" "${SAUTH[@]}" -X POST "$BASE/api/media/$URLP/listings/$PID1/off-sale/"
  ast_eq "[$LABEL] no-op 不触达插件" "off_sale" "$(jget "$S/dn3.json" "['status']")"
  req "[$LABEL] 停用后存量列表可查" 200 "$S/dn4.json" "${SAUTH[@]}" "$BASE/api/media/$URLP/listings/?search=P4E7E"
  ast_eq "[$LABEL] 存量 count=2" "2" "$(jget "$S/dn4.json" "['count']")"
done

echo "== 8. 终清理与核验 =="
req "删除甲商品" 204 "$OUT/p9.json" "${SAUTH[@]}" -X DELETE "$BASE/api/products/$PID1/delete/"
DONE=$(cleanup_all)
ast_has "清理输出" "DB REMAIN" "$DONE"
ZERO_OK=$(echo "$DONE" | "$PY" -c "
import re, sys
pairs = dict(re.findall(r'(\w+)=(\d+)', sys.stdin.read()))
print('YES' if pairs and all(v == '0' for v in pairs.values()) else 'NO:' + str(pairs))
")
ast_eq "终态残留归零（含两条插件开通记录）" "YES" "$ZERO_OK"

echo
echo "===== P4-7 渠道 E2E 结果：PASS=$PASS FAIL=$FAIL ====="
[ "$FAIL" -eq 0 ] || exit 1