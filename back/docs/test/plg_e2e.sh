#!/bin/bash
# 插件层 PLG-1~PLG-5 合并回归 E2E（骨架 / 微信支付 / 阿里云短信 / 阿里云 OSS / 银盛支付+大鸿签；注册表与终态口径含 P4-6 抖音、P4-7 视频号/小红书渠道插件）
#
# 覆盖 31 组场景（合并自 PLG-1~PLG-5 各阶段脚本，控制台与租户超管登录仅计一次，458 断言）：
#   0  预清理（八插件开通记录/平台凭证/回调留痕 + 各前缀业务数据全域复位，可重复执行）
#   1-6  [PLG-1 插件层骨架]：控制台登录与权限键（platform:plugin:view/update）→ 平台菜单 /platform/plugins
#        → 注册表（8 插件/八适配器已接入/无租户开通）→ 详情与目录基线 → 状态机门禁（404/400）
#        → 申请/重复申请/审核 → 配置加密（Fernet 落库可解回、掩码回显、****** 保持、clear_secrets）
#        → 启用统计 → 适配器 mock 调用 → 回调路由（非 dev 400/未注册 404/停用 404/未绑定域名 404）
#        → 回调留痕（3+1 条判定）→ 匿名 401 → 终清理
#   7-13 [PLG-2 微信支付]：开通链路（platform_provider）→ 夹具与用户登录 → 小程序下单 pay/sync 落账
#        （mock_prepay_/mock_wxtxn_、sale_out 流水、锁定库存）→ 幂等（重复 sync/已支付再 pay 400）
#        → H5 下单 → 回调（dev 载荷落账/重复幂等/金额不一致 400/订单不存在 400/REFUND 仅留痕）
#        → 退款（mock_refund_RF）→ 售后两路（同意退款/拒绝不退款）→ 停用回退旧通道（wx_mock_ 前缀、
#        WX 交易号、退款跳过插件）→ 终清理
#  14-17 [PLG-3 阿里云短信]：Schema 核验（modes）→ platform_provider 发码（mock_sms_、60s 限流）
#        → 验证码登录（错码/一次性）→ tenant_own 切换（缺租户 AK·SK、密文核验）→ 停用回退旧通道
#  18-23 [PLG-4 阿里云 OSS]：Schema 核验 → 未启用基线（本地存储降级 + 商品图三端点）
#        → platform_provider（path_prefix 隔离 + mock OSS 上传 + 商品详情归一化）→ tenant_own（密文）
#        → 停用回退 → 负例（无文件/空文件/超限/未登录/无效 media_id）→ 终清理
#  24-30 [PLG-5 银盛支付+大鸿签]：双插件开通 → pay-channels 通道目录 → 银盛下单/落账/幂等/H5
#        → 回调与负例 → 退款 → 电子合同全链（发起/幂等/同步/回调/用户可见/撤销/重建/负例）
#        → 停用回退（pay/sync 400、存量合同可查、微信不受影响）→ 终清理
#   31  终清理与基线还原（八插件未开通 + 平台凭证未就绪 + 全域残留为 0）
#
# 用法（密码只从环境变量读取，不写入仓库）：
#   export PLATFORM_PWD=...   # 平台超管 platform_admin
#   export T1_PWD=...         # 租户 #1 超管 admin
#   bash back/docs/test/plg_e2e.sh
#
# 前置：后端运行于 127.0.0.1:8020（租户 #1 = localhost，DEBUG=True 走确定性 mock）。
# 说明：脚本对租户 #1（localhost）执行；开始与结尾清理全部测试数据，
#       中途失败可重跑（重跑自动清掉上次残留）；连续两次运行结果一致（幂等）。
# 兼容：macOS 自带 bash 3.2——请求体先写文件，命令替换内不嵌套转义引号。

set -u

BASE=${BASE:-http://127.0.0.1:8020}
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
BACK_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
PY="$BACK_DIR/.venv/bin/python"
OUTROOT=${OUT:-/tmp/plg_e2e_out}
rm -rf "$OUTROOT" && mkdir -p "$OUTROOT"

: "${PLATFORM_PWD:?请先 export PLATFORM_PWD（平台超管 platform_admin 密码）}"
: "${T1_PWD:?请先 export T1_PWD（租户超管 admin 密码）}"
PLATFORM_USER=${PLATFORM_USER:-platform_admin}
STAFF_USER=${STAFF_USER:-admin}
TENANT=local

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

cleanup_all(){
  "$PY" "$BACK_DIR/manage.py" shell -c "
from django.db.models import Q
from django.contrib.auth import get_user_model
from content.models import MediaFile
from notifications.models import SMSLog
from orders.models import Order, OrderContract
from products.models import Product, Sku
from service_plugins.models import PluginCallbackLog, ServicePlugin, TenantPlugin
from warehouse.models import StockMovement, WarehouseGoods

CODES = ['wechat_pay', 'aliyun_sms', 'aliyun_oss', 'yspay', 'ehq_sign', 'douyin',
         'wechat_channels', 'xiaohongshu']
U = get_user_model()

no, _ = Order.objects.filter(Q(user__username='plg2e2e_user') | Q(user__username='plg5e2e_user')).delete()
nc, _ = OrderContract.objects.filter(contract_no__startswith='mock_ehq_').delete()
nm, _ = StockMovement.objects.filter(Q(sku__code__startswith='PLG2E2E') | Q(sku__code__startswith='PLG5E2E')).delete()
nw, _ = WarehouseGoods.objects.filter(Q(sku__code__startswith='PLG2E2E') | Q(sku__code__startswith='PLG5E2E')).delete()
ns, _ = Sku.objects.filter(Q(code__startswith='PLG2E2E') | Q(code__startswith='PLG5E2E')).delete()
np, _ = Product.objects.filter(Q(slug__startswith='plg2e2e-') | Q(slug__startswith='plg4e2e-') | Q(slug__startswith='plg5e2e-')).delete()
nmedia = 0
for m in MediaFile.objects.filter(title__startswith='PLG4E2E'):
    if m.file:
        m.file.delete(save=False)
    m.delete()
    nmedia += 1
nl, _ = SMSLog.objects.filter(phone__startswith='1310013').delete()
nu, _ = U.objects.filter(Q(username='plg2e2e_user') | Q(username='plg5e2e_user') | Q(username__startswith='phone_1310013')).delete()
nt, _ = TenantPlugin.objects.filter(tenant__code='$TENANT', plugin__code__in=CODES).delete()
ncb, _ = PluginCallbackLog.objects.filter(domain__in=['localhost', 'plg1-unbound.test']).delete()
pcfg = 0
for code in CODES:
    plugin = ServicePlugin.objects.filter(code=code).first()
    if plugin and plugin.platform_config:
        plugin.platform_config = {}
        plugin.save(update_fields=['platform_config'])
        pcfg += 1
pcfg_remain = 0
for code in CODES:
    plugin = ServicePlugin.objects.filter(code=code).first()
    if plugin and plugin.platform_config:
        pcfg_remain += 1
remain = 'orders=%d ct=%d mov=%d wg=%d sku=%d prod=%d media=%d sms=%d user=%d tp=%d log=%d pcfg=%d' % (
    Order.objects.filter(Q(user__username='plg2e2e_user') | Q(user__username='plg5e2e_user')).count(),
    OrderContract.objects.filter(contract_no__startswith='mock_ehq_').count(),
    StockMovement.objects.filter(Q(sku__code__startswith='PLG2E2E') | Q(sku__code__startswith='PLG5E2E')).count(),
    WarehouseGoods.objects.filter(Q(sku__code__startswith='PLG2E2E') | Q(sku__code__startswith='PLG5E2E')).count(),
    Sku.objects.filter(Q(code__startswith='PLG2E2E') | Q(code__startswith='PLG5E2E')).count(),
    Product.objects.filter(Q(slug__startswith='plg2e2e-') | Q(slug__startswith='plg4e2e-') | Q(slug__startswith='plg5e2e-')).count(),
    MediaFile.objects.filter(title__startswith='PLG4E2E').count(),
    SMSLog.objects.filter(phone__startswith='1310013').count(),
    U.objects.filter(Q(username='plg2e2e_user') | Q(username='plg5e2e_user') | Q(username__startswith='phone_1310013')).count(),
    TenantPlugin.objects.filter(tenant__code='$TENANT', plugin__code__in=CODES).count(),
    PluginCallbackLog.objects.filter(domain__in=['localhost', 'plg1-unbound.test']).count(),
    pcfg_remain,
)
print('DB CLEANUP deleted: orders=%d ct=%d mov=%d wg=%d sku=%d prod=%d media=%d sms=%d user=%d tp=%d log=%d pcfg=%d' % (no, nc, nm, nw, ns, np, nmedia, nl, nu, nt, ncb, pcfg))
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

echo "== 0. 预清理（六插件全域复位） =="
assert_clean "预清理"

echo "== 1. [PLG-1] 控制台登录与权限键 =="
OUT="$OUTROOT/s1"; mkdir -p "$OUT"
"$PY" -c "import json,os;print(json.dumps({'username':os.environ.get('PLATFORM_USER','platform_admin'),'password':os.environ['PLATFORM_PWD']}))" > "$OUT/login_body.json"
req "控制台登录" 200 "$OUT/login.json" -X POST -H "$J" --data-binary @"$OUT/login_body.json" "$BASE/console/api/auth/login/"
PTOKEN=$(jget "$OUT/login.json" "['token']")
PAUTH=( -H "Authorization: Token $PTOKEN" -H "$J" )
ast_ne "控制台 Token 非空" "" "$PTOKEN"
KEYS=$(jget "$OUT/login.json" "['permission_keys']")
ast_has "权限键含 platform:plugin:view" "platform:plugin:view" "$KEYS"
ast_has "权限键含 platform:plugin:update" "platform:plugin:update" "$KEYS"

BODY=$(printf '{"username":"%s","password":"%s"}' "$STAFF_USER" "$T1_PWD")
req "租户超管登录" 200 "$OUT/slogin.json" -H "$H" -X POST -H "$J" -d "$BODY" "$BASE/api/auth/login/"
STOKEN=$(jget "$OUT/slogin.json" "['token']")
SAUTH=( -H "$H" -H "Authorization: Token $STOKEN" -H "$J" )
ast_ne "租户超管 Token 非空" "" "$STOKEN"

echo "== 2. [PLG-1] 平台菜单与插件注册表 =="
req "获取平台菜单" 200 "$OUT/menu.json" "${PAUTH[@]}" "$BASE/console/api/menus/mine/"
MENU_OK=$("$PY" -c "
import json
d=json.load(open('$OUT/menu.json'))
nodes=[]
def flat(ns):
    for n in ns:
        nodes.append(n); flat(n.get('children') or [])
flat(d['results'])
routes={n['route_path'] for n in nodes}
print('YES' if '/platform/plugins' in routes and 'platform:plugin:view' in d['permission_keys'] and 'platform:plugin:update' in d['permission_keys'] else 'NO')")
ast_eq "菜单含 /platform/plugins 与两权限键" "YES" "$MENU_OK"

req "插件列表" 200 "$OUT/plugins.json" "${PAUTH[@]}" "$BASE/console/api/service-plugins/"
LIST_CHECK=$("$PY" -c "
import json
d=json.load(open('$OUT/plugins.json'))
codes=[p['code'] for p in d['results']]
by={p['code']: p for p in d['results']}
wp=by['wechat_pay']; sms=by['aliyun_sms']; oss=by['aliyun_oss']; douyin=by['douyin']
wxch=by['wechat_channels']; xhs=by['xiaohongshu']
print('%s|%s|%s|%s|%s|%s|%s|%s|%s|%s' % (d['count'], len(codes),
      all(c in codes for c in ['wechat_pay','aliyun_sms','aliyun_oss','yspay','ehq_sign','douyin','wechat_channels','xiaohongshu']),
      wp['adapter_registered'], sms['adapter_registered'], oss['adapter_registered'],
      douyin['adapter_registered'], wxch['adapter_registered'], xhs['adapter_registered'],
      wp['tenant_stats']['total']))")
ast_eq "注册表（8 插件/八适配器已接入/无租户开通）" "8|8|True|True|True|True|True|True|True|0" "$LIST_CHECK"

echo "== 3. [PLG-1] 详情/目录基线与状态机门禁 =="
req "插件详情" 200 "$OUT/detail0.json" "${PAUTH[@]}" "$BASE/console/api/service-plugins/wechat_pay/"
D0=$("$PY" -c "
import json
d=json.load(open('$OUT/detail0.json'))
pc=d['platform_config']
print('%s|%s|%s' % (d['platform_config_ready'], sorted(pc.keys())==['api_v3_key','cert_serial_no','mch_id','private_key'], set(pc.values())=={''}))")
ast_eq "详情基线（未就绪/四字段/全空）" "False|True|True" "$D0"

req "租户插件列表（基线）" 200 "$OUT/tp0.json" "${PAUTH[@]}" "$BASE/console/api/tenants/$TENANT/service-plugins/"
T0=$("$PY" -c "
import json
d=json.load(open('$OUT/tp0.json'))
wp=[r for r in d['results'] if r['code']=='wechat_pay'][0]
print('%s|%s|%s|%s' % (len(d['results']), wp['status'], wp['status_label'], wp['config_ready']))")
ast_eq "租户目录（8 项/wechat_pay 未开通）" "8|none|未开通|False" "$T0"

req "未申请直接审核通过 → 404" 404 "$OUT/e1.json" -X POST "${PAUTH[@]}" -d '{"plugin":"wechat_pay","action":"approve"}' "$BASE/console/api/tenants/$TENANT/service-plugins/action/"
req "未申请直接启用 → 404" 404 "$OUT/e2.json" -X POST "${PAUTH[@]}" -d '{"plugin":"wechat_pay","action":"enable"}' "$BASE/console/api/tenants/$TENANT/service-plugins/action/"

echo "== 4. [PLG-1] 申请/审核/配置加解密/启用 =="
req "申请（平台服务商模式）" 200 "$OUT/a1.json" -X POST "${PAUTH[@]}" -d '{"plugin":"wechat_pay","action":"apply","credential_mode":"platform_provider","note":"PLG1E2E"}' "$BASE/console/api/tenants/$TENANT/service-plugins/action/"
ast_eq "申请后状态" "applied|待审核" "$(jget "$OUT/a1.json" "['status']")|$(jget "$OUT/a1.json" "['status_label']")"
req "重复申请 → 400" 400 "$OUT/a2.json" -X POST "${PAUTH[@]}" -d '{"plugin":"wechat_pay","action":"apply"}' "$BASE/console/api/tenants/$TENANT/service-plugins/action/"
ast_has "重复申请提示" "请勿重复申请" "$(jget "$OUT/a2.json" "['detail']")"
req "待审核直接启用 → 400" 400 "$OUT/a3.json" -X POST "${PAUTH[@]}" -d '{"plugin":"wechat_pay","action":"enable"}' "$BASE/console/api/tenants/$TENANT/service-plugins/action/"
ast_has "启用门禁提示" "需审核通过后方可启用" "$(jget "$OUT/a3.json" "['detail']")"
req "审核通过" 200 "$OUT/a4.json" -X POST "${PAUTH[@]}" -d '{"plugin":"wechat_pay","action":"approve","note":"PLG1E2E 通过"}' "$BASE/console/api/tenants/$TENANT/service-plugins/action/"
ast_eq "审核后状态" "approved|已通过" "$(jget "$OUT/a4.json" "['status']")|$(jget "$OUT/a4.json" "['status_label']")"
req "缺配置启用 → 400" 400 "$OUT/a5.json" -X POST "${PAUTH[@]}" -d '{"plugin":"wechat_pay","action":"enable"}' "$BASE/console/api/tenants/$TENANT/service-plugins/action/"
ast_has "缺配置提示" "配置未完成" "$(jget "$OUT/a5.json" "['detail']")"

req "保存租户配置" 200 "$OUT/c1.json" -X POST "${PAUTH[@]}" -d '{"plugin":"wechat_pay","config":{"sub_mch_id":"3700001","sub_appid":"wxsub-app-plg1"}}' "$BASE/console/api/tenants/$TENANT/service-plugins/config/"
C1=$("$PY" -c "
import json
d=json.load(open('$OUT/c1.json'))
print('%s|%s|%s|%s' % (d['config']['sub_mch_id'], d['config_ready'], len(d['missing_config_keys']), 'platform:mch_id' in d['missing_config_keys']))")
ast_eq "租户配置（回显/未就绪/缺 4 项平台键）" "3700001|False|4|True" "$C1"

req "保存平台凭证" 200 "$OUT/c2.json" -X POST "${PAUTH[@]}" -d '{"config":{"mch_id":"1900000109","api_v3_key":"plg1-e2e-v3-key","cert_serial_no":"ABCDEF123456","private_key":"-----BEGIN PRIVATE KEY-----PLG1E2E"}}' "$BASE/console/api/service-plugins/wechat_pay/platform-config/"
C2=$("$PY" -c "
import json
d=json.load(open('$OUT/c2.json'))
pc=d['platform_config']
print('%s|%s' % (d['platform_config_ready'], set(pc.values())=={'******'} and len(pc)==4))")
ast_eq "平台凭证（就绪/四字段全掩码）" "True|True" "$C2"

ENC=$(dbsh "
from service_plugins.models import ServicePlugin
from tenants.security import decrypt_secret
p = ServicePlugin.objects.get(code='wechat_pay')
raw = p.platform_config.get('mch_id', '')
print('RAW_OK' if raw.startswith('gAAAA') and raw != '1900000109' else 'RAW_BAD')
print('DEC=' + decrypt_secret(raw))
print('SERIAL=OK' if decrypt_secret(p.platform_config.get('cert_serial_no','')) == 'ABCDEF123456' else 'SERIAL=BAD')
")
ast_has "mch_id 以 Fernet 密文落库" "RAW_OK" "$ENC"
ast_has "mch_id 可解密回原文" "DEC=1900000109" "$ENC"
ast_has "cert_serial_no 解密核验" "SERIAL=OK" "$ENC"

req "回提掩码值" 200 "$OUT/c3.json" -X POST "${PAUTH[@]}" -d '{"config":{"mch_id":"******"}}' "$BASE/console/api/service-plugins/wechat_pay/platform-config/"
KEEP=$(dbsh "
from service_plugins.models import ServicePlugin
from tenants.security import decrypt_secret
p = ServicePlugin.objects.get(code='wechat_pay')
print(decrypt_secret(p.platform_config.get('mch_id','')))
")
ast_eq "mch_id 保持原值" "1900000109" "$KEEP"

req "清空 api_v3_key" 200 "$OUT/c4.json" -X POST "${PAUTH[@]}" -d '{"clear_secrets":["api_v3_key"]}' "$BASE/console/api/service-plugins/wechat_pay/platform-config/"
ast_eq "清空后未就绪" "False" "$(jget "$OUT/c4.json" "['platform_config_ready']")"
ast_eq "清空后掩码位为空" "" "$(jget "$OUT/c4.json" "['platform_config']['api_v3_key']")"
req "恢复 api_v3_key" 200 "$OUT/c5.json" -X POST "${PAUTH[@]}" -d '{"config":{"api_v3_key":"plg1-e2e-v3-key"}}' "$BASE/console/api/service-plugins/wechat_pay/platform-config/"
ast_eq "恢复后就绪" "True" "$(jget "$OUT/c5.json" "['platform_config_ready']")"

req "配置就绪后启用" 200 "$OUT/a6.json" -X POST "${PAUTH[@]}" -d '{"plugin":"wechat_pay","action":"enable"}' "$BASE/console/api/tenants/$TENANT/service-plugins/action/"
ast_eq "启用后状态" "enabled|已启用" "$(jget "$OUT/a6.json" "['status']")|$(jget "$OUT/a6.json" "['status_label']")"
req "插件列表（启用统计）" 200 "$OUT/plugins2.json" "${PAUTH[@]}" "$BASE/console/api/service-plugins/"
ast_eq "租户启用数 = 1" "1" "$("$PY" -c "
import json
d=json.load(open('$OUT/plugins2.json'))
print([p for p in d['results'] if p['code']=='wechat_pay'][0]['tenant_stats']['enabled'])")"
req "插件详情租户清单" 200 "$OUT/detail2.json" "${PAUTH[@]}" "$BASE/console/api/service-plugins/wechat_pay/"
ast_eq "详情租户清单就绪" "True|enabled" "$(jget "$OUT/detail2.json" "['tenants'][0]['config_ready']")|$(jget "$OUT/detail2.json" "['tenants'][0]['status']")"

echo "== 5. [PLG-1] 适配器调用/回调路由/留痕/匿名 =="
INV1=$(dbsh "
import json
from tenants.models import Tenant
from service_plugins import services
from service_plugins.protocol import ServicePluginError
tenant = Tenant.objects.get(code='$TENANT')
try:
    result = services.invoke_plugin(tenant, 'wechat_pay', 'create_payment', {'out_trade_no': 'PLG1E2E', 'amount_fen': 100})
    print('INVOKE_OK:' + json.dumps(result, ensure_ascii=False))
except ServicePluginError as exc:
    print('INVOKE_ERR:' + str(exc))
")
ast_has "已启用调用走适配器 debug mock" '"debug": true' "$INV1"
ast_has "mock 下单号可辨识" 'mock_prepay_PLG1E2E' "$INV1"

printf '%s' '{"event":"PLG1CB","id":"evt-1"}' > "$OUT/cb_body1.json"
req "回调（调试模式非 dev 载荷）→ 400" 400 "$OUT/cb1.json" -X POST -H "$H" -H "$J" --data-binary @"$OUT/cb_body1.json" "$BASE/api/service-plugins/callback/wechat_pay/"
ast_has "回调提示" "调试模式仅接受 dev 回调载荷" "$(jget "$OUT/cb1.json" "['detail']")"
req "未注册插件回调 → 404" 404 "$OUT/cb2.json" -X POST -H "$H" -H "$J" --data-binary @"$OUT/cb_body1.json" "$BASE/api/service-plugins/callback/nope_plugin/"

req "停用" 200 "$OUT/a7.json" -X POST "${PAUTH[@]}" -d '{"plugin":"wechat_pay","action":"disable"}' "$BASE/console/api/tenants/$TENANT/service-plugins/action/"
ast_eq "停用后状态" "disabled|已停用" "$(jget "$OUT/a7.json" "['status']")|$(jget "$OUT/a7.json" "['status_label']")"
req "停用后回调 → 404" 404 "$OUT/cb3.json" -X POST -H "$H" -H "$J" --data-binary @"$OUT/cb_body1.json" "$BASE/api/service-plugins/callback/wechat_pay/"
ast_eq "停用回调提示" "租户未开通该插件" "$(jget "$OUT/cb3.json" "['detail']")"
INV2=$(dbsh "
from tenants.models import Tenant
from service_plugins import services
from service_plugins.protocol import ServicePluginError
tenant = Tenant.objects.get(code='$TENANT')
try:
    services.invoke_plugin(tenant, 'wechat_pay', 'create_pay', {})
    print('INVOKE_OK')
except ServicePluginError as exc:
    print('INVOKE_ERR:' + str(exc))
")
ast_has "停用后调用被拒" "INVOKE_ERR:租户未开通插件：wechat_pay" "$INV2"
req "未绑定域名回调 → 404" 404 "$OUT/cb4.json" -X POST -H 'Host: plg1-unbound.test' -H "$J" --data-binary @"$OUT/cb_body1.json" "$BASE/api/service-plugins/callback/wechat_pay/"
ast_has "未识别租户提示" "未识别租户" "$(jget "$OUT/cb4.json" "['detail']")"

LOGS=$(dbsh "
from service_plugins.models import PluginCallbackLog
qs = PluginCallbackLog.objects.filter(domain__in=['localhost','plg1-unbound.test'])
rows = list(qs.order_by('id'))
n_local = sum(1 for r in rows if r.domain == 'localhost')
n_unbound = sum(1 for r in rows if r.domain == 'plg1-unbound.test')
a = any(r.plugin_code=='wechat_pay' and '调试模式仅接受 dev 回调载荷' in r.result and not r.success for r in rows)
b = any(r.plugin_code=='nope_plugin' and r.result=='插件未注册' and 'PLG1CB' in r.raw_body and r.remote_ip=='127.0.0.1' for r in rows)
c = any(r.plugin_code=='wechat_pay' and r.result=='租户未开通该插件' for r in rows)
d = any(r.domain=='plg1-unbound.test' and r.tenant_code=='' and '未识别租户' in r.result for r in rows)
print('%s|%s|%s|%s|%s|%s' % (n_local, n_unbound, a, b, c, d))")
ast_eq "留痕（localhost 3 条/未绑定 1 条/判定 a,b,c,d）" "3|1|True|True|True|True" "$LOGS"

req "匿名插件列表 → 401" 401 "$OUT/anon.json" "$BASE/console/api/service-plugins/"
req "匿名插件动作 → 401" 401 "$OUT/anon2.json" -X POST -H "$J" -d '{"plugin":"wechat_pay","action":"apply"}' "$BASE/console/api/tenants/$TENANT/service-plugins/action/"

echo "== 6. [PLG-1] 终清理与基线还原 =="
req "清空平台凭证" 200 "$OUT/c6.json" -X POST "${PAUTH[@]}" -d '{"clear_secrets":["mch_id","api_v3_key","cert_serial_no","private_key"]}' "$BASE/console/api/service-plugins/wechat_pay/platform-config/"
ast_eq "清空后未就绪" "False" "$(jget "$OUT/c6.json" "['platform_config_ready']")"
DONE=$(dbsh "
from service_plugins.models import PluginCallbackLog, TenantPlugin
TenantPlugin.objects.filter(tenant__code='$TENANT', plugin__code='wechat_pay').delete()
PluginCallbackLog.objects.filter(domain__in=['localhost','plg1-unbound.test']).delete()
print('tp=%s log=%s' % (
    TenantPlugin.objects.filter(tenant__code='$TENANT', plugin__code='wechat_pay').count(),
    PluginCallbackLog.objects.filter(domain__in=['localhost','plg1-unbound.test']).count()))
")
ast_eq "清理（开通记录 0/留痕 0）" "tp=0 log=0" "$DONE"
req "租户目录还原" 200 "$OUT/tp9.json" "${PAUTH[@]}" "$BASE/console/api/tenants/$TENANT/service-plugins/"
ast_eq "wechat_pay 回到未开通" "none" "$("$PY" -c "
import json
d=json.load(open('$OUT/tp9.json'))
print([r for r in d['results'] if r['code']=='wechat_pay'][0]['status'])")"

echo "== 7. [PLG-2] 开通链路（申请 → 审核 → 配置 → 启用） =="
OUT="$OUTROOT/s2"; mkdir -p "$OUT"
req "申请（platform_provider）" 200 "$OUT/ap1.json" -X POST "${PAUTH[@]}" -d '{"plugin":"wechat_pay","action":"apply","credential_mode":"platform_provider","note":"PLG2E2E"}' "$BASE/console/api/tenants/$TENANT/service-plugins/action/"
req "审核通过" 200 "$OUT/ap2.json" -X POST "${PAUTH[@]}" -d '{"plugin":"wechat_pay","action":"approve"}' "$BASE/console/api/tenants/$TENANT/service-plugins/action/"
ast_eq "审核后状态" "approved" "$(jget "$OUT/ap2.json" "['status']")"

req "保存租户配置" 200 "$OUT/cfg1.json" -X POST "${PAUTH[@]}" -d '{"plugin":"wechat_pay","config":{"sub_mch_id":"3700002","sub_appid":"wxsub-plg2e2e"}}' "$BASE/console/api/tenants/$TENANT/service-plugins/config/"
ast_eq "租户配置回显" "3700002|wxsub-plg2e2e" "$(jget "$OUT/cfg1.json" "['config']['sub_mch_id']")|$(jget "$OUT/cfg1.json" "['config']['sub_appid']")"
ast_eq "平台侧尚未就绪" "platform:mch_id" "$(jget "$OUT/cfg1.json" "['missing_config_keys'][0]")"

req "保存平台凭证（测试值）" 200 "$OUT/cfg2.json" -X POST "${PAUTH[@]}" -d '{"config":{"mch_id":"1900000109","api_v3_key":"plg2-e2e-v3-key","cert_serial_no":"PLG2E2ESERIAL","private_key":"-----BEGIN PRIVATE KEY-----PLG2E2E"}}' "$BASE/console/api/service-plugins/wechat_pay/platform-config/"
ast_eq "平台凭证就绪" "True" "$(jget "$OUT/cfg2.json" "['platform_config_ready']")"
req "配置复核（整体就绪）" 200 "$OUT/cfg3.json" -X POST "${PAUTH[@]}" -d '{"plugin":"wechat_pay","config":{"sub_mch_id":"3700002"}}' "$BASE/console/api/tenants/$TENANT/service-plugins/config/"
ast_eq "整体配置就绪" "True" "$(jget "$OUT/cfg3.json" "['config_ready']")"

req "启用" 200 "$OUT/ap3.json" -X POST "${PAUTH[@]}" -d '{"plugin":"wechat_pay","action":"enable"}' "$BASE/console/api/tenants/$TENANT/service-plugins/action/"
ast_eq "启用后状态" "enabled|已启用" "$(jget "$OUT/ap3.json" "['status']")|$(jget "$OUT/ap3.json" "['status_label']")"

echo "== 8. [PLG-2] 夹具与登录 =="
E2E_USER=plg2e2e_user
E2E_PWD=$("$PY" -c 'import secrets;print(secrets.token_urlsafe(12))')
export PLG2E2E_PWD="$E2E_PWD"

fixtures_p2(){
  "$PY" "$BACK_DIR/manage.py" shell -c "
import os
from decimal import Decimal
from django.contrib.auth import get_user_model
from products.models import Product, Sku
from warehouse.models import Warehouse
from warehouse.services import record_movement

wh = Warehouse.objects.filter(is_active=True).order_by('-is_default', 'id').first()
p = Product.objects.create(title='PLG2E2E 商品', slug='plg2e2e-goods', status='published',
                           summary='插件支付测试商品', content='<p>PLG2E2E</p>', has_specs=False,
                           material_type='finished')
s = Sku.objects.create(product=p, code='PLG2E2E-G-S1', price=Decimal('15.00'), is_active=True)
record_movement(s, wh, 'adjust', quantity=50, remark='PLG2E2E 期初')
U = get_user_model()
u = U.objects.filter(username='$E2E_USER').first()
if u:
    u.set_password(os.environ['PLG2E2E_PWD'])
    u.save()
else:
    U.objects.create_user(username='$E2E_USER', password=os.environ['PLG2E2E_PWD'])
print('DB FIX P=%d SKU=%d WH=%d' % (p.id, s.id, wh.id))
" 2>&1 | grep '^DB FIX' | tail -1
}

FIX=$(fixtures_p2)
eval "${FIX#DB FIX }"
echo "  夹具: P=$P SKU=$SKU WH=$WH"
BODY=$(printf '{"username":"%s","password":"%s"}' "$E2E_USER" "$E2E_PWD")
req "租户用户登录" 200 "$OUT/ulogin.json" -H "$H" -X POST -H "$J" -d "$BODY" "$BASE/api/auth/login/"
UTOKEN=$(jget "$OUT/ulogin.json" "['token']")
UAUTH=( -H "$H" -H "Authorization: Token $UTOKEN" -H "$J" )
ast_ne "用户 Token 非空" "" "$UTOKEN"

order_create_p2(){
  # $1=数量 $2=输出文件 → 回显订单 ID/号
  local qty=$1 file=$2
  BODY=$(printf '{"order_type":"product","payment_method":"wechat","receiver":{"name":"PLG2E2E 张三","phone":"13800000001","province":"广东省","city":"深圳市","district":"南山区","detail":"测试路 1 号"},"items":[{"product_id":%s,"sku_id":%s,"quantity":%s}]}' "$P" "$SKU" "$qty")
  req "创建订单 qty=$qty" 201 "$file" "${UAUTH[@]}" -X POST -d "$BODY" "$BASE/api/orders/create/"
}

echo "== 9. [PLG-2] 小程序下单 / 落账 / 幂等 =="
order_create_p2 2 "$OUT/o1.json"
O1_ID=$(jget "$OUT/o1.json" "['id']")
O1_NO=$(jget "$OUT/o1.json" "['order_number']")
ast_eq "订单1 初始 pending" "pending" "$(jget "$OUT/o1.json" "['status']")"
ast_eq "订单1 实付 30.00" "30.00" "$(jget "$OUT/o1.json" "['final_amount']")"
WG1=$(dbsh "
from warehouse.models import WarehouseGoods
wg = WarehouseGoods.objects.get(sku__code='PLG2E2E-G-S1')
print('DB WG q=%d locked=%d' % (wg.quantity, wg.locked_quantity))
")
ast_eq "下单锁定库存 2" "DB WG q=50 locked=2" "$WG1"

req "发起微信支付(scene=mp)" 200 "$OUT/pay1.json" "${UAUTH[@]}" -X POST -d '{"payment_method":"wechat","scene":"mp"}' "$BASE/api/orders/$O1_ID/pay/"
ast_eq "支付通道为插件" "plugin" "$(jget "$OUT/pay1.json" "['channel']")"
ast_eq "pay_method jsapi" "jsapi" "$(jget "$OUT/pay1.json" "['pay_method']")"
ast_eq "debug 标记" "True" "$(jget "$OUT/pay1.json" "['debug']")"
ast_eq "mock prepay_id 可辨识" "prepay_id=mock_prepay_$O1_NO" "$(jget "$OUT/pay1.json" "['pay_params']['package']")"
ast_eq "调起参数 appId=子商户 AppID" "wxsub-plg2e2e" "$(jget "$OUT/pay1.json" "['pay_params']['appId']")"
ast_eq "调起参数 signType" "RSA" "$(jget "$OUT/pay1.json" "['pay_params']['signType']")"

req "支付结果同步" 200 "$OUT/sync1.json" "${UAUTH[@]}" -X POST "$BASE/api/orders/$O1_ID/pay/sync/"
ast_eq "sync paid" "True" "$(jget "$OUT/sync1.json" "['paid']")"
ast_eq "sync trade_state" "SUCCESS" "$(jget "$OUT/sync1.json" "['trade_state']")"
ast_eq "sync 后订单状态" "confirmed" "$(jget "$OUT/sync1.json" "['status']")"
DB1=$(dbsh "
from orders.models import Order
o = Order.objects.get(order_number='$O1_NO')
p = o.payments.first()
print('DB O=%s P=%s|%s|%s' % (o.status, p.status, p.payment_method, p.transaction_id))
")
ast_has "订单1 落账 confirmed" "DB O=confirmed" "$DB1"
ast_has "Payment mock 交易号" "success|wechat|mock_wxtxn_$O1_NO" "$DB1"
MOV1=$(dbsh "
from warehouse.models import StockMovement
m = StockMovement.objects.filter(biz_ref='$O1_NO', biz_type='sale_out').first()
print('DB MOV %s q=%s locked=%s' % (m.biz_type if m else 'NONE', m.quantity if m else '-', m.locked_quantity if m else '-'))
")
ast_eq "sale_out 销售出库流水" "DB MOV sale_out q=-2 locked=-2" "$MOV1"
WG2=$(dbsh "
from warehouse.models import WarehouseGoods
wg = WarehouseGoods.objects.get(sku__code='PLG2E2E-G-S1')
print('DB WG q=%d locked=%d' % (wg.quantity, wg.locked_quantity))
")
ast_eq "落账后库存 48/锁定 0" "DB WG q=48 locked=0" "$WG2"

req "已落账重复 sync" 200 "$OUT/sync1b.json" "${UAUTH[@]}" -X POST "$BASE/api/orders/$O1_ID/pay/sync/"
ast_eq "重复 sync 快捷返回" "True|订单已支付" "$(jget "$OUT/sync1b.json" "['paid']")|$(jget "$OUT/sync1b.json" "['message']")"
req "已支付再发起 pay → 400" 400 "$OUT/pay1b.json" "${UAUTH[@]}" -X POST -d '{"payment_method":"wechat","scene":"mp"}' "$BASE/api/orders/$O1_ID/pay/"
NPAY=$(dbsh "
from orders.models import Order
print('DB PAYN=%d' % Order.objects.get(order_number='$O1_NO').payments.count())
")
ast_eq "未产生重复支付记录" "DB PAYN=1" "$NPAY"

echo "== 10. [PLG-2] H5 下单 =="
order_create_p2 2 "$OUT/o2.json"
O2_ID=$(jget "$OUT/o2.json" "['id']")
O2_NO=$(jget "$OUT/o2.json" "['order_number']")
req "发起微信支付(scene=h5)" 200 "$OUT/pay2.json" "${UAUTH[@]}" -X POST -d '{"payment_method":"wechat","scene":"h5"}' "$BASE/api/orders/$O2_ID/pay/"
ast_eq "H5 插件通道" "plugin|h5" "$(jget "$OUT/pay2.json" "['channel']")|$(jget "$OUT/pay2.json" "['pay_method']")"
ast_eq "H5 mock 跳转链接" "https://mock.wxpay.local/h5/$O2_NO" "$(jget "$OUT/pay2.json" "['mweb_url']")"
req "H5 支付同步" 200 "$OUT/sync2.json" "${UAUTH[@]}" -X POST "$BASE/api/orders/$O2_ID/pay/sync/"
ast_eq "订单2 confirmed" "confirmed" "$(jget "$OUT/sync2.json" "['status']")"

echo "== 11. [PLG-2] 回调与负例 =="
order_create_p2 1 "$OUT/o3.json"
O3_ID=$(jget "$OUT/o3.json" "['id']")
O3_NO=$(jget "$OUT/o3.json" "['order_number']")
printf '%s' "{\"dev\":true,\"event_type\":\"TRANSACTION.SUCCESS\",\"out_trade_no\":\"$O3_NO\",\"transaction_id\":\"plg2e2e_cb_txn_1\",\"amount_fen\":1500}" > "$OUT/cb1_body.json"
req "回调 TRANSACTION.SUCCESS" 200 "$OUT/cb1.json" -H "$H" -H "$J" --data-binary @"$OUT/cb1_body.json" "$BASE/api/service-plugins/callback/wechat_pay/"
ast_eq "回调处理结果（handle/settled）" "payment|True" "$(jget "$OUT/cb1.json" "['result']['handle']")|$(jget "$OUT/cb1.json" "['result']['settled']")"
ast_eq "回调落账订单一致" "$O3_ID" "$(jget "$OUT/cb1.json" "['result']['order_id']")"
DB3=$(dbsh "
from orders.models import Order
o = Order.objects.get(order_number='$O3_NO')
p = o.payments.first()
print('DB O=%s TXN=%s' % (o.status, p.transaction_id))
")
ast_eq "回调落账（真实交易号）" "DB O=confirmed TXN=plg2e2e_cb_txn_1" "$DB3"
req "重复回调（幂等）" 200 "$OUT/cb1b.json" -H "$H" -H "$J" --data-binary @"$OUT/cb1_body.json" "$BASE/api/service-plugins/callback/wechat_pay/"
ast_eq "重复回调 settled=false" "False" "$(jget "$OUT/cb1b.json" "['result']['settled']")"

order_create_p2 1 "$OUT/o4.json"
O4_ID=$(jget "$OUT/o4.json" "['id']")
O4_NO=$(jget "$OUT/o4.json" "['order_number']")
printf '%s' "{\"dev\":true,\"event_type\":\"TRANSACTION.SUCCESS\",\"out_trade_no\":\"$O4_NO\",\"transaction_id\":\"plg2e2e_cb_txn_2\",\"amount_fen\":999}" > "$OUT/cb2_body.json"
req "回调金额不一致 → 400" 400 "$OUT/cb2.json" -H "$H" -H "$J" --data-binary @"$OUT/cb2_body.json" "$BASE/api/service-plugins/callback/wechat_pay/"
ast_has "金额不一致提示" "回调金额不一致" "$(jget "$OUT/cb2.json" "['detail']")"
DB4=$(dbsh "
from orders.models import Order
print('DB O=%s' % Order.objects.get(order_number='$O4_NO').status)
")
ast_eq "金额校验失败订单仍 pending" "DB O=pending" "$DB4"
printf '%s' '{"dev":true,"event_type":"TRANSACTION.SUCCESS","out_trade_no":"PLG2E2E-NOPE","transaction_id":"plg2e2e_cb_nope","amount_fen":100}' > "$OUT/cb3_body.json"
req "回调订单不存在 → 400" 400 "$OUT/cb3.json" -H "$H" -H "$J" --data-binary @"$OUT/cb3_body.json" "$BASE/api/service-plugins/callback/wechat_pay/"
ast_has "订单不存在提示" "订单不存在" "$(jget "$OUT/cb3.json" "['detail']")"
printf '%s' '{"dev":true,"event_type":"REFUND.SUCCESS","out_refund_no":"RFPLG2E2E"}' > "$OUT/cb4_body.json"
req "REFUND.* 事件（仅记录）" 200 "$OUT/cb4.json" -H "$H" -H "$J" --data-binary @"$OUT/cb4_body.json" "$BASE/api/service-plugins/callback/wechat_pay/"
ast_eq "退款回调 handle" "refund" "$(jget "$OUT/cb4.json" "['result']['handle']")"
printf '%s' "{\"dev\":true,\"event_type\":\"TRANSACTION.SUCCESS\",\"out_trade_no\":\"$O4_NO\",\"transaction_id\":\"plg2e2e_cb_txn_2\",\"amount_fen\":1500}" > "$OUT/cb5_body.json"
req "补正回调（正确金额）" 200 "$OUT/cb5.json" -H "$H" -H "$J" --data-binary @"$OUT/cb5_body.json" "$BASE/api/service-plugins/callback/wechat_pay/"
ast_eq "订单4 落账" "True" "$(jget "$OUT/cb5.json" "['result']['settled']")"

echo "== 12. [PLG-2] 退款与售后 =="
BODY=$(printf '{"order":%s,"amount":"30.00","reason":"PLG2E2E 退款"}' "$O2_ID")
req "创建退款单" 201 "$OUT/rf1.json" "${UAUTH[@]}" -X POST -d "$BODY" "$BASE/api/orders/refunds/create/"
RF_ID=$(jget "$OUT/rf1.json" "['id']")
ast_ne "退款单 ID 非空" "" "$RF_ID"
req "批准退款（插件 mock）" 200 "$OUT/rf2.json" "${UAUTH[@]}" -X PUT "$BASE/api/orders/refunds/$RF_ID/approve/"
ast_eq "插件退款单号" "mock_refund_RF$O2_NO" "$(jget "$OUT/rf2.json" "['wechat_refund']['refund_id']")"
DBR=$(dbsh "
from orders.models import Order, Refund
o = Order.objects.get(order_number='$O2_NO')
r = Refund.objects.get(pk=$RF_ID)
print('DB O=%s RF=%s' % (o.status, r.status))
")
ast_eq "订单2 已退款/退款单 approved" "DB O=refunded RF=approved" "$DBR"
req "重复批准 → 400" 400 "$OUT/rf3.json" "${UAUTH[@]}" -X PUT "$BASE/api/orders/refunds/$RF_ID/approve/"

order_create_p2 1 "$OUT/o5.json"
O5_NO=$(jget "$OUT/o5.json" "['order_number']")
printf '%s' "{\"dev\":true,\"event_type\":\"TRANSACTION.SUCCESS\",\"out_trade_no\":\"$O5_NO\",\"transaction_id\":\"plg2e2e_cb_txn_5\",\"amount_fen\":1500}" > "$OUT/cb6_body.json"
req "订单5 回调落账" 200 "$OUT/cb6.json" -H "$H" -H "$J" --data-binary @"$OUT/cb6_body.json" "$BASE/api/service-plugins/callback/wechat_pay/"
O5_ID=$(jget "$OUT/o5.json" "['id']")
BODY=$(printf '{"order_id":%s,"type":"only_refund","amount":"15.00","reason":"PLG2E2E 售后"}' "$O5_ID")
req "申请仅退款售后" 201 "$OUT/as1.json" "${UAUTH[@]}" -X POST -d "$BODY" "$BASE/api/aftersale/apply/"
AS_ID=$(jget "$OUT/as1.json" "['id']")
BODY=$(printf '{"aftersale_id":%s,"action":"approve","reason":"PLG2E2E"}' "$AS_ID")
req "管理员审核通过（插件退款）" 200 "$OUT/as2.json" "${SAUTH[@]}" -X POST -d "$BODY" "$BASE/api/admin/aftersale/audit/"
ast_eq "售后审核结果与退款" "completed|mock_refund_RF$O5_NO" "$(jget "$OUT/as2.json" "['status']")|$(jget "$OUT/as2.json" "['wechat_refund']['refund_id']")"
DB5=$(dbsh "
from orders.models import Order
print('DB O=%s' % Order.objects.get(order_number='$O5_NO').status)
")
ast_eq "订单5 售后完成已退款" "DB O=refunded" "$DB5"

order_create_p2 1 "$OUT/o6.json"
O6_NO=$(jget "$OUT/o6.json" "['order_number']")
O6_ID=$(jget "$OUT/o6.json" "['id']")
printf '%s' "{\"dev\":true,\"event_type\":\"TRANSACTION.SUCCESS\",\"out_trade_no\":\"$O6_NO\",\"transaction_id\":\"plg2e2e_cb_txn_6\",\"amount_fen\":1500}" > "$OUT/cb7_body.json"
req "订单6 回调落账" 200 "$OUT/cb7.json" -H "$H" -H "$J" --data-binary @"$OUT/cb7_body.json" "$BASE/api/service-plugins/callback/wechat_pay/"
BODY=$(printf '{"order_id":%s,"type":"only_refund","amount":"15.00","reason":"PLG2E2E 售后拒绝"}' "$O6_ID")
req "订单6 申请售后" 201 "$OUT/as3.json" "${UAUTH[@]}" -X POST -d "$BODY" "$BASE/api/aftersale/apply/"
AS_ID2=$(jget "$OUT/as3.json" "['id']")
BODY=$(printf '{"aftersale_id":%s,"action":"reject","reason":"PLG2E2E 拒绝"}' "$AS_ID2")
req "管理员审核拒绝（不退款）" 200 "$OUT/as4.json" "${SAUTH[@]}" -X POST -d "$BODY" "$BASE/api/admin/aftersale/audit/"
ast_eq "拒绝后无插件退款" "rejected|None" "$(jget "$OUT/as4.json" "['status']")|$(jget "$OUT/as4.json" "['wechat_refund']")"
DB6=$(dbsh "
from orders.models import Order
print('DB O=%s' % Order.objects.get(order_number='$O6_NO').status)
")
ast_eq "订单6 未被退款" "DB O=confirmed" "$DB6"

echo "== 13. [PLG-2] 停用回退与终清理 =="
req "停用插件" 200 "$OUT/ap4.json" -X POST "${PAUTH[@]}" -d '{"plugin":"wechat_pay","action":"disable"}' "$BASE/console/api/tenants/$TENANT/service-plugins/action/"
ast_eq "停用后状态" "disabled" "$(jget "$OUT/ap4.json" "['status']")"
order_create_p2 1 "$OUT/o7.json"
O7_ID=$(jget "$OUT/o7.json" "['id']")
O7_NO=$(jget "$OUT/o7.json" "['order_number']")
req "停用后 pay（回退旧通道）" 200 "$OUT/pay3.json" "${UAUTH[@]}" -X POST -d '{"payment_method":"wechat","scene":"mp"}' "$BASE/api/orders/$O7_ID/pay/"
ast_eq "旧通道标记" "legacy|True" "$(jget "$OUT/pay3.json" "['channel']")|$(jget "$OUT/pay3.json" "['debug']")"
ast_has "旧通道 mock 前缀" "prepay_id=wx_mock_prepay_" "$(jget "$OUT/pay3.json" "['pay_params']['package']")"
req "停用后 sync（确认式回退）" 200 "$OUT/sync3.json" "${UAUTH[@]}" -X POST "$BASE/api/orders/$O7_ID/pay/sync/"
ast_eq "回退落账 debug" "True|True" "$(jget "$OUT/sync3.json" "['paid']")|$(jget "$OUT/sync3.json" "['debug']")"
DB7=$(dbsh "
from orders.models import Order
o = Order.objects.get(order_number='$O7_NO')
print('DB O=%s TXN=%s' % (o.status, o.payments.first().transaction_id))
")
ast_eq "旧通道交易号 WX 前缀" "DB O=confirmed TXN=WX$O7_NO" "$DB7"
BODY=$(printf '{"order":%s,"amount":"15.00","reason":"PLG2E2E 停用退款"}' "$O7_ID")
req "创建退款单（停用后）" 201 "$OUT/rf4.json" "${UAUTH[@]}" -X POST -d "$BODY" "$BASE/api/orders/refunds/create/"
RF2_ID=$(jget "$OUT/rf4.json" "['id']")
req "批准退款（跳过插件）" 200 "$OUT/rf5.json" "${UAUTH[@]}" -X PUT "$BASE/api/orders/refunds/$RF2_ID/approve/"
ast_eq "无插件退款标记" "None" "$(jget "$OUT/rf5.json" "['wechat_refund']")"
DBR2=$(dbsh "
from orders.models import Order
print('DB O=%s' % Order.objects.get(order_number='$O7_NO').status)
")
ast_eq "旧通道订单仍退款成功" "DB O=refunded" "$DBR2"
assert_clean "PLG-2"
req "租户插件目录还原" 200 "$OUT/tp9.json" "${PAUTH[@]}" "$BASE/console/api/tenants/$TENANT/service-plugins/"
ast_eq "wechat_pay 回到未开通" "none" "$("$PY" -c "
import json
d=json.load(open('$OUT/tp9.json'))
print([r for r in d['results'] if r['code']=='wechat_pay'][0]['status'])")"
req "平台凭证已清空" 200 "$OUT/det9.json" "${PAUTH[@]}" "$BASE/console/api/service-plugins/wechat_pay/"
ast_eq "平台凭证未就绪" "False" "$(jget "$OUT/det9.json" "['platform_config_ready']")"

echo "== 14. [PLG-3] Schema 核验与 platform_provider 全链 =="
OUT="$OUTROOT/s3"; mkdir -p "$OUT"
rand_phone(){ printf '1310013%04d' $((RANDOM % 10000)); }
PHONE=$(rand_phone)
PHONE2=$(rand_phone); while [ "$PHONE2" = "$PHONE" ]; do PHONE2=$(rand_phone); done
PHONE3=$(rand_phone); while [ "$PHONE3" = "$PHONE" ] || [ "$PHONE3" = "$PHONE2" ]; do PHONE3=$(rand_phone); done

req "插件详情（Schema 核验）" 200 "$OUT/smsdet.json" "${PAUTH[@]}" "$BASE/console/api/service-plugins/aliyun_sms/"
SMSF=$("$PY" -c "
import json
d=json.load(open('$OUT/smsdet.json'))
fields=d['plugin']['config_schema']['fields']
keys=[f['key'] for f in fields]
modes={f['key']: f.get('modes') for f in fields}
reqs=all(f.get('required', True) for f in fields)
print('%s|%s|%s|%s' % (keys==['sign_name','template_code','access_key_id','access_key_secret'], modes.get('access_key_id')==['tenant_own'], modes.get('access_key_secret')==['tenant_own'], reqs))
")
ast_eq "Schema（4 字段/租户 AK·SK 仅自有模式/全必填）" "True|True|True|True" "$SMSF"

req "申请（platform_provider）" 200 "$OUT/ap1.json" -X POST "${PAUTH[@]}" -d '{"plugin":"aliyun_sms","action":"apply","credential_mode":"platform_provider","note":"PLG3E2E"}' "$BASE/console/api/tenants/$TENANT/service-plugins/action/"
ast_eq "申请后状态" "applied|待审核" "$(jget "$OUT/ap1.json" "['status']")|$(jget "$OUT/ap1.json" "['status_label']")"
req "审核通过" 200 "$OUT/ap2.json" -X POST "${PAUTH[@]}" -d '{"plugin":"aliyun_sms","action":"approve"}' "$BASE/console/api/tenants/$TENANT/service-plugins/action/"
ast_eq "审核后状态" "approved" "$(jget "$OUT/ap2.json" "['status']")"

req "租户目录（缺失清单基线）" 200 "$OUT/tp_a.json" "${PAUTH[@]}" "$BASE/console/api/tenants/$TENANT/service-plugins/"
MISS1=$("$PY" -c "
import json
d=json.load(open('$OUT/tp_a.json'))
e=[r for r in d['results'] if r['code']=='aliyun_sms'][0]
print('%s|%s' % (e['status'], '|'.join(e['missing_config_keys'])))
")
ast_eq "缺失清单（租户签名模板+平台凭证）" "approved|tenant:sign_name|tenant:template_code|platform:access_key_id|platform:access_key_secret" "$MISS1"

req "保存签名与模板" 200 "$OUT/cfg1.json" -X POST "${PAUTH[@]}" -d '{"plugin":"aliyun_sms","config":{"sign_name":"PLG3验证签名","template_code":"SMS_PLG3E2E"}}' "$BASE/console/api/tenants/$TENANT/service-plugins/config/"
ast_eq "租户配置回显" "PLG3验证签名|SMS_PLG3E2E" "$(jget "$OUT/cfg1.json" "['config']['sign_name']")|$(jget "$OUT/cfg1.json" "['config']['template_code']")"
ast_eq "仅剩平台凭证缺失" "platform:access_key_id|platform:access_key_secret" "$("$PY" -c "
import json
d=json.load(open('$OUT/cfg1.json'))
print('|'.join(d['missing_config_keys']))
")"

req "保存平台凭证（测试值）" 200 "$OUT/pcfg.json" -X POST "${PAUTH[@]}" -d '{"config":{"access_key_id":"PLG3E2EPLATID","access_key_secret":"PLG3E2EPLATSEC"}}' "$BASE/console/api/service-plugins/aliyun_sms/platform-config/"
ast_eq "平台凭证就绪" "True" "$(jget "$OUT/pcfg.json" "['platform_config_ready']")"
ast_eq "平台凭证掩码回显" "******|******" "$(jget "$OUT/pcfg.json" "['platform_config']['access_key_id']")|$(jget "$OUT/pcfg.json" "['platform_config']['access_key_secret']")"

req "配置复核（整体就绪）" 200 "$OUT/cfg3.json" -X POST "${PAUTH[@]}" -d '{"plugin":"aliyun_sms","config":{"sign_name":"PLG3验证签名"}}' "$BASE/console/api/tenants/$TENANT/service-plugins/config/"
ast_eq "整体配置就绪" "True" "$(jget "$OUT/cfg3.json" "['config_ready']")"

req "启用" 200 "$OUT/ap3.json" -X POST "${PAUTH[@]}" -d '{"plugin":"aliyun_sms","action":"enable"}' "$BASE/console/api/tenants/$TENANT/service-plugins/action/"
ast_eq "启用后状态" "enabled|已启用" "$(jget "$OUT/ap3.json" "['status']")|$(jget "$OUT/ap3.json" "['status_label']")"

echo "== 15. [PLG-3] 发码与验证码登录 =="
send_code(){  # $1=手机号 $2=输出文件（公开端点，仅需租户 Host）
  local body
  body=$(printf '{"phone":"%s"}' "$1")
  req "发送验证码（$1）" 200 "$2" -H "$H" -X POST -H "$J" -d "$body" "$BASE/api/auth/sms/send/"
}
send_code "$PHONE" "$OUT/s1.json"
CODE1=$(jget "$OUT/s1.json" "['debug_code']")
ast_ne "发码返回 debug_code" "" "$CODE1"
ast_eq "发码提示" "验证码已发送" "$(jget "$OUT/s1.json" "['message']")"

BODY1=$(printf '{"phone":"%s"}' "$PHONE")
req "60 秒内重复发送 → 400" 400 "$OUT/s1b.json" -H "$H" -X POST -H "$J" -d "$BODY1" "$BASE/api/auth/sms/send/"
ast_eq "限流提示" "请60秒后再获取验证码" "$(jget "$OUT/s1b.json" "['message']")"

SMS1=$(dbsh "
from notifications.models import SMSLog
log = SMSLog.objects.filter(phone='$PHONE').order_by('-id').first()
print('DB SMS provider=%s status=%s tpl=%s mid=%s code=%s' % (
    log.provider, log.status, log.template, log.provider_msg_id, (log.params or {}).get('code')))
")
ast_eq "插件留痕（provider/前缀/模板参数）" "DB SMS provider=aliyun_sms status=success tpl=verify_code mid=mock_sms_$PHONE code=$CODE1" "$SMS1"

WRONG=$("$PY" -c "c='$CODE1';print('000001' if c=='000000' else '000000')")
BODY=$(printf '{"phone":"%s","code":"%s"}' "$PHONE" "$WRONG")
req "错误验证码 → 400" 400 "$OUT/l1bad.json" -H "$H" -X POST -H "$J" -d "$BODY" "$BASE/api/auth/sms/login/"
ast_eq "错误码提示" "验证码错误" "$(jget "$OUT/l1bad.json" "['message']")"
BODY=$(printf '{"phone":"%s","code":"%s"}' "$PHONE" "$CODE1")
req "正确验证码登录" 200 "$OUT/l1.json" -H "$H" -X POST -H "$J" -d "$BODY" "$BASE/api/auth/sms/login/"
# 现行实现以手机号作为 username 创建（历史 phone_<手机号> 用户仅登录查找兜底，不再新建）
LOGIN_USER=$(jget "$OUT/l1.json" "['username']")
case "$LOGIN_USER" in
  "$PHONE"|"phone_$PHONE") ok "登录用户（手机号）" "$LOGIN_USER" ;;
  *) bad "登录用户（手机号）" "$PHONE 或 phone_$PHONE" "$LOGIN_USER" ;;
esac
ast_ne "会话 key 非空" "" "$(jget "$OUT/l1.json" "['session_key']")"
req "码一次性（重复登录）→ 400" 400 "$OUT/l1c.json" -H "$H" -X POST -H "$J" -d "$BODY" "$BASE/api/auth/sms/login/"
ast_eq "过期提示" "验证码已过期，请重新获取" "$(jget "$OUT/l1c.json" "['message']")"

echo "== 16. [PLG-3] tenant_own 切换与停用回退 =="
req "停用" 200 "$OUT/ap4.json" -X POST "${PAUTH[@]}" -d '{"plugin":"aliyun_sms","action":"disable"}' "$BASE/console/api/tenants/$TENANT/service-plugins/action/"
ast_eq "停用后状态" "disabled" "$(jget "$OUT/ap4.json" "['status']")"

CLR=$(dbsh "
from service_plugins.models import ServicePlugin
p = ServicePlugin.objects.get(code='aliyun_sms')
p.platform_config = {}
p.save(update_fields=['platform_config'])
print('DB CLR pcfg=%s' % bool(p.platform_config))
")
ast_eq "平台凭证已清空" "DB CLR pcfg=False" "$CLR"

req "重新申请（tenant_own）" 200 "$OUT/ap5.json" -X POST "${PAUTH[@]}" -d '{"plugin":"aliyun_sms","action":"apply","credential_mode":"tenant_own","note":"PLG3E2E 自有"}' "$BASE/console/api/tenants/$TENANT/service-plugins/action/"
req "审核通过" 200 "$OUT/ap6.json" -X POST "${PAUTH[@]}" -d '{"plugin":"aliyun_sms","action":"approve"}' "$BASE/console/api/tenants/$TENANT/service-plugins/action/"

req "租户目录（自有模式缺失清单）" 200 "$OUT/tp_b.json" "${PAUTH[@]}" "$BASE/console/api/tenants/$TENANT/service-plugins/"
MISS2=$("$PY" -c "
import json
d=json.load(open('$OUT/tp_b.json'))
e=[r for r in d['results'] if r['code']=='aliyun_sms'][0]
print('%s|%s|%s' % (e['status'], e['credential_mode'], '|'.join(e['missing_config_keys'])))
")
ast_eq "仅缺租户 AK/SK（modes 过滤平台字段）" "approved|tenant_own|tenant:access_key_id|tenant:access_key_secret" "$MISS2"

req "保存签名/模板/AK·SK" 200 "$OUT/cfg5.json" -X POST "${PAUTH[@]}" -d '{"plugin":"aliyun_sms","config":{"sign_name":"PLG3验证签名","template_code":"SMS_PLG3E2E","access_key_id":"PLG3E2EOWNID","access_key_secret":"PLG3E2EOWNSECRET"}}' "$BASE/console/api/tenants/$TENANT/service-plugins/config/"
ast_eq "配置回显（AK 明文/密文掩码）" "PLG3E2EOWNID|******" "$(jget "$OUT/cfg5.json" "['config']['access_key_id']")|$(jget "$OUT/cfg5.json" "['config']['access_key_secret']")"
ast_eq "自有模式就绪（不依赖平台凭证）" "True|0" "$(jget "$OUT/cfg5.json" "['config_ready']")|$("$PY" -c "
import json
print(len(json.load(open('$OUT/cfg5.json'))['missing_config_keys']))
")"

DB_SEC=$(dbsh "
from service_plugins.models import TenantPlugin
from tenants.security import decrypt_secret
tp = TenantPlugin.objects.get(tenant__code='$TENANT', plugin__code='aliyun_sms')
raw = tp.config.get('access_key_secret') or ''
print('DB SEC enc=%s dec=%s' % (raw != 'PLG3E2EOWNSECRET' and raw.startswith('gAAAA'), decrypt_secret(raw) if raw else ''))
")
ast_eq "密文入库（Fernet 加密可解回）" "DB SEC enc=True dec=PLG3E2EOWNSECRET" "$DB_SEC"

req "启用" 200 "$OUT/ap7.json" -X POST "${PAUTH[@]}" -d '{"plugin":"aliyun_sms","action":"enable"}' "$BASE/console/api/tenants/$TENANT/service-plugins/action/"
ast_eq "自有模式启用" "enabled" "$(jget "$OUT/ap7.json" "['status']")"

send_code "$PHONE2" "$OUT/s2.json"
ast_ne "自有模式发码成功（debug_code）" "" "$(jget "$OUT/s2.json" "['debug_code']")"
SMS2=$(dbsh "
from notifications.models import SMSLog
log = SMSLog.objects.filter(phone='$PHONE2').order_by('-id').first()
print('DB SMS2 provider=%s status=%s mid=%s' % (log.provider, log.status, log.provider_msg_id))
")
ast_eq "自有模式插件留痕" "DB SMS2 provider=aliyun_sms status=success mid=mock_sms_$PHONE2" "$SMS2"

req "停用插件" 200 "$OUT/ap8.json" -X POST "${PAUTH[@]}" -d '{"plugin":"aliyun_sms","action":"disable"}' "$BASE/console/api/tenants/$TENANT/service-plugins/action/"
ast_eq "停用后状态" "disabled" "$(jget "$OUT/ap8.json" "['status']")"
send_code "$PHONE3" "$OUT/s3.json"
ast_ne "旧通道 dev_code 仍可用" "" "$(jget "$OUT/s3.json" "['debug_code']")"
SMS3=$(dbsh "
from notifications.models import SMSLog
log = SMSLog.objects.filter(phone='$PHONE3').order_by('-id').first()
print('DB OLD provider=[%s] status=%s tpl=%s' % (log.provider, log.status, log.template))
")
ast_eq "旧通道留痕（非插件）" "DB OLD provider=[] status=success tpl=verify_code" "$SMS3"

echo "== 17. [PLG-3] 终清理与基线还原 =="
assert_clean "PLG-3"
req "租户插件目录还原" 200 "$OUT/tp9.json" "${PAUTH[@]}" "$BASE/console/api/tenants/$TENANT/service-plugins/"
ast_eq "aliyun_sms 回到未开通" "none" "$("$PY" -c "
import json
d=json.load(open('$OUT/tp9.json'))
print([r for r in d['results'] if r['code']=='aliyun_sms'][0]['status'])")"
req "平台凭证已清空" 200 "$OUT/det9.json" "${PAUTH[@]}" "$BASE/console/api/service-plugins/aliyun_sms/"
ast_eq "平台凭证未就绪" "False" "$(jget "$OUT/det9.json" "['platform_config_ready']")"

echo "== 18. [PLG-4] Schema 核验与开通（申请/审核） =="
OUT="$OUTROOT/s4"; mkdir -p "$OUT"
"$PY" -c "
import os
d = '$OUT'
open(os.path.join(d, 'plg4e2e_local.png'), 'wb').write(b'PLG4E2E-LOCAL-1')
open(os.path.join(d, 'plg4e2e_local2.png'), 'wb').write(b'PLG4E2E-LOCAL-2')
open(os.path.join(d, 'plg4e2e_oss.png'), 'wb').write(b'PLG4E2E-OSS-3')
open(os.path.join(d, 'plg4e2e_own.png'), 'wb').write(b'PLG4E2E-OWN-4')
open(os.path.join(d, 'plg4e2e_back.png'), 'wb').write(b'PLG4E2E-BACK-5')
open(os.path.join(d, 'plg4e2e_empty.png'), 'wb').write(b'')
open(os.path.join(d, 'plg4e2e_big.bin'), 'wb').write(b'0' * (11 * 1024 * 1024))
print('files ready')
"

req "插件详情（Schema 核验）" 200 "$OUT/ossdet.json" "${PAUTH[@]}" "$BASE/console/api/service-plugins/aliyun_oss/"
OSSF=$("$PY" -c "
import json
d=json.load(open('$OUT/ossdet.json'))
fields=d['plugin']['config_schema']['fields']
keys=[f['key'] for f in fields]
by={f['key']: f for f in fields}
modes_ok = all(by[k].get('modes')==['tenant_own'] for k in ('access_key_id','access_key_secret','bucket','endpoint'))
opt_ok = by['path_prefix'].get('required') is False
req_ok = all(by[k].get('required', True) for k in ('access_key_id','access_key_secret','bucket','endpoint'))
print('%s|%s|%s|%s' % (keys==['path_prefix','access_key_id','access_key_secret','bucket','endpoint'], modes_ok, opt_ok, req_ok))
")
ast_eq "Schema（5 字段/path_prefix 可选/四项仅自有模式必填）" "True|True|True|True" "$OSSF"
ast_has "插件描述已更新" "对象存储" "$(jget "$OUT/ossdet.json" "['plugin']['description']")"

req "申请（platform_provider）" 200 "$OUT/ap1.json" -X POST "${PAUTH[@]}" -d '{"plugin":"aliyun_oss","action":"apply","credential_mode":"platform_provider","note":"PLG4E2E"}' "$BASE/console/api/tenants/$TENANT/service-plugins/action/"
ast_eq "申请后状态" "applied|待审核" "$(jget "$OUT/ap1.json" "['status']")|$(jget "$OUT/ap1.json" "['status_label']")"
req "审核通过" 200 "$OUT/ap2.json" -X POST "${PAUTH[@]}" -d '{"plugin":"aliyun_oss","action":"approve"}' "$BASE/console/api/tenants/$TENANT/service-plugins/action/"
ast_eq "审核后状态" "approved" "$(jget "$OUT/ap2.json" "['status']")"

req "租户目录（缺失清单基线）" 200 "$OUT/tp_a.json" "${PAUTH[@]}" "$BASE/console/api/tenants/$TENANT/service-plugins/"
MISS1=$("$PY" -c "
import json
d=json.load(open('$OUT/tp_a.json'))
e=[r for r in d['results'] if r['code']=='aliyun_oss'][0]
print('%s|%s' % (e['status'], '|'.join(e['missing_config_keys'])))
")
ast_eq "缺失清单（仅平台四项）" "approved|platform:access_key_id|platform:access_key_secret|platform:bucket|platform:endpoint" "$MISS1"

echo "== 19. [PLG-4] 未启用基线（本地存储降级 + 商品图管理） =="
upload_media(){  # $1=文件 $2=标题 $3=输出（租户超管 Token）
  req "上传素材（$2）" 201 "$3" -H "$H" -H "Authorization: Token $STOKEN" \
    -F "file=@$1;type=image/png" -F "title=$2" -F "file_type=image" \
    "$BASE/api/content/media/"
}
upload_media "$OUT/plg4e2e_local.png" "PLG4E2E 本地图一" "$OUT/m1.json"
M1=$(jget "$OUT/m1.json" "['id']")
ast_eq "存储介质（local）" "local" "$(jget "$OUT/m1.json" "['storage']")"
URL1=$(jget "$OUT/m1.json" "['url']")
ast_has "本地 URL 前缀" "/media/tenants/local/" "$URL1"
ast_has "本地 file 字段落盘" "tenants/local/" "$(jget "$OUT/m1.json" "['file']")"

req "本地 URL 可访问（静态服务）" 200 "$OUT/dl1.bin" -H "$H" "$BASE$URL1"
ast_eq "下载内容一致" "PLG4E2E-LOCAL-1" "$(cat "$OUT/dl1.bin")"

upload_media "$OUT/plg4e2e_local2.png" "PLG4E2E 本地图二" "$OUT/m2.json"
M2=$(jget "$OUT/m2.json" "['id']")
ast_ne "第二个素材 ID 不同" "$M1" "$M2"

fixture_p4(){
  "$PY" "$BACK_DIR/manage.py" shell -c "
from products.models import Product
p = Product.objects.create(title='PLG4E2E 商品', slug='plg4e2e-goods', status='published',
                           summary='PLG4E2E 图片管理测试商品', content='<p>PLG4E2E</p>',
                           has_specs=False, material_type='finished')
print('DB PID %d' % p.id)
" 2>&1 | grep '^DB PID' | tail -1
}
PID_LINE=$(fixture_p4)
ast_has "夹具商品创建" "DB PID" "$PID_LINE"
P=${PID_LINE##* }

req "创建商品图一（主图）" 201 "$OUT/pi1.json" -H "$H" -H "Authorization: Token $STOKEN" -H "$J" \
  -d "{\"media_id\":$M1,\"is_primary\":true}" "$BASE/api/products/$P/images/create/"
I1=$(jget "$OUT/pi1.json" "['id']")
ast_eq "图一主图标记" "True" "$(jget "$OUT/pi1.json" "['is_primary']")"
DB_F1=$(dbsh "
from products.models import Product
p = Product.objects.get(slug='plg4e2e-goods')
print('DB F1 fid=%s' % p.featured_image_id)
")
ast_eq "featured_image 同步（图一素材）" "DB F1 fid=$M1" "$DB_F1"

req "创建商品图二（非主图）" 201 "$OUT/pi2.json" -H "$H" -H "Authorization: Token $STOKEN" -H "$J" \
  -d "{\"media_id\":$M2,\"is_primary\":false,\"sort_order\":2}" "$BASE/api/products/$P/images/create/"
I2=$(jget "$OUT/pi2.json" "['id']")

req "设图二为主图（互斥 + 同步）" 200 "$OUT/pi3.json" -H "$H" -H "Authorization: Token $STOKEN" -H "$J" \
  -X PUT -d '{"is_primary":true}' "$BASE/api/products/$P/images/$I2/update/"
ast_eq "图二主图标记" "True" "$(jget "$OUT/pi3.json" "['is_primary']")"
DB_F2=$(dbsh "
from products.models import Product, ProductImage
p = Product.objects.get(slug='plg4e2e-goods')
i1 = ProductImage.objects.get(id=$I1)
print('DB F2 fid=%s i1p=%s' % (p.featured_image_id, i1.is_primary))
")
ast_eq "主图互斥 + featured_image 切换" "DB F2 fid=$M2 i1p=False" "$DB_F2"

req "更新排序" 200 "$OUT/pi4.json" -H "$H" -H "Authorization: Token $STOKEN" -H "$J" \
  -X PUT -d '{"sort_order":7}' "$BASE/api/products/$P/images/$I2/update/"
ast_eq "排序已更新" "7" "$(jget "$OUT/pi4.json" "['sort_order']")"

req "删除图二（主图）" 200 "$OUT/pi5.json" -H "$H" -H "Authorization: Token $STOKEN" -X DELETE "$BASE/api/products/$P/images/$I2/delete/"
DB_F3=$(dbsh "
from products.models import Product, ProductImage
p = Product.objects.get(slug='plg4e2e-goods')
print('DB F3 fid=%s n=%d' % (p.featured_image_id, ProductImage.objects.filter(product=p).count()))
")
ast_eq "删除后 featured_image 置空 + 仅剩一图" "DB F3 fid=None n=1" "$DB_F3"

req "公开图片列表（含 url/storage）" 200 "$OUT/pil.json" -H "$H" "$BASE/api/products/$P/images/"
PIL=$("$PY" -c "
import json
d=json.load(open('$OUT/pil.json'))
img=d[0]['image']
print('%d|%s|%s' % (len(d), img['storage'], img['url'].startswith('/media/tenants/local/')))
")
ast_eq "列表（1 张/local/相对 URL）" "1|local|True" "$PIL"

echo "== 20. [PLG-4] platform_provider（path_prefix 隔离 + mock OSS 上传） =="
req "保存租户路径前缀" 200 "$OUT/cfg1.json" -X POST "${PAUTH[@]}" -d '{"plugin":"aliyun_oss","config":{"path_prefix":"plg4e2e"}}' "$BASE/console/api/tenants/$TENANT/service-plugins/config/"
ast_eq "前缀回显" "plg4e2e" "$(jget "$OUT/cfg1.json" "['config']['path_prefix']")"

req "保存平台凭证（测试值）" 200 "$OUT/pcfg.json" -X POST "${PAUTH[@]}" -d '{"config":{"access_key_id":"PLG4E2EPLATID","access_key_secret":"PLG4E2EPLATSEC","bucket":"plg4e2e-plat-bkt","endpoint":"oss-cn-plat.aliyuncs.com"}}' "$BASE/console/api/service-plugins/aliyun_oss/platform-config/"
ast_eq "平台凭证就绪" "True" "$(jget "$OUT/pcfg.json" "['platform_config_ready']")"
ast_eq "平台密文字段掩码回显" "******|******" "$(jget "$OUT/pcfg.json" "['platform_config']['access_key_id']")|$(jget "$OUT/pcfg.json" "['platform_config']['access_key_secret']")"
ast_eq "平台明文字段回显" "plg4e2e-plat-bkt" "$(jget "$OUT/pcfg.json" "['platform_config']['bucket']")"

req "配置复核（整体就绪）" 200 "$OUT/cfg2.json" -X POST "${PAUTH[@]}" -d '{"plugin":"aliyun_oss","config":{"path_prefix":"plg4e2e"}}' "$BASE/console/api/tenants/$TENANT/service-plugins/config/"
ast_eq "整体配置就绪" "True" "$(jget "$OUT/cfg2.json" "['config_ready']")"

req "启用" 200 "$OUT/ap3.json" -X POST "${PAUTH[@]}" -d '{"plugin":"aliyun_oss","action":"enable"}' "$BASE/console/api/tenants/$TENANT/service-plugins/action/"
ast_eq "启用后状态" "enabled|已启用" "$(jget "$OUT/ap3.json" "['status']")|$(jget "$OUT/ap3.json" "['status_label']")"

upload_media "$OUT/plg4e2e_oss.png" "PLG4E2E 对象存储图" "$OUT/m3.json"
M3=$(jget "$OUT/m3.json" "['id']")
ast_eq "存储介质（oss）" "oss" "$(jget "$OUT/m3.json" "['storage']")"
ast_eq "对象键（前缀隔离 + 确定性 mock）" "plg4e2e/mock_oss_plg4e2e_oss.png" "$(jget "$OUT/m3.json" "['url']" | sed 's|https://mock.oss.local/||')"
ast_eq "file 字段空值（null）" "None" "$(jget "$OUT/m3.json" "['file']")"

DB_OSS=$(dbsh "
from content.models import MediaFile
m = MediaFile.objects.get(id=$M3)
print('DB OSS ext=%s key=%s file=[%s]' % (m.external_url, m.storage_key, m.file.name))
")
ast_eq "OSS 留痕（external_url/storage_key/无本地文件）" "DB OSS ext=https://mock.oss.local/plg4e2e/mock_oss_plg4e2e_oss.png key=plg4e2e/mock_oss_plg4e2e_oss.png file=[]" "$DB_OSS"

req "OSS 素材关联商品（主图）" 201 "$OUT/pi6.json" -H "$H" -H "Authorization: Token $STOKEN" -H "$J" \
  -d "{\"media_id\":$M3,\"is_primary\":true}" "$BASE/api/products/$P/images/create/"
I3=$(jget "$OUT/pi6.json" "['id']")
req "商品详情 featured_image 归一化" 200 "$OUT/pd.json" -H "$H" "$BASE/api/products/$P/"
PD=$("$PY" -c "
import json
d=json.load(open('$OUT/pd.json'))
fi=d['featured_image']
print('%s|%s|%s' % (fi['id'], fi['storage'], fi['url']))
")
ast_eq "featured_image（oss/绝对 URL）" "$M3|oss|https://mock.oss.local/plg4e2e/mock_oss_plg4e2e_oss.png" "$PD"

echo "== 21. [PLG-4] tenant_own 切换 =="
req "停用" 200 "$OUT/ap4.json" -X POST "${PAUTH[@]}" -d '{"plugin":"aliyun_oss","action":"disable"}' "$BASE/console/api/tenants/$TENANT/service-plugins/action/"
ast_eq "停用后状态" "disabled" "$(jget "$OUT/ap4.json" "['status']")"

CLR=$(dbsh "
from service_plugins.models import ServicePlugin
p = ServicePlugin.objects.get(code='aliyun_oss')
p.platform_config = {}
p.save(update_fields=['platform_config'])
print('DB CLR pcfg=%s' % bool(p.platform_config))
")
ast_eq "平台凭证已清空" "DB CLR pcfg=False" "$CLR"

req "重新申请（tenant_own）" 200 "$OUT/ap5.json" -X POST "${PAUTH[@]}" -d '{"plugin":"aliyun_oss","action":"apply","credential_mode":"tenant_own","note":"PLG4E2E 自有"}' "$BASE/console/api/tenants/$TENANT/service-plugins/action/"
req "审核通过" 200 "$OUT/ap6.json" -X POST "${PAUTH[@]}" -d '{"plugin":"aliyun_oss","action":"approve"}' "$BASE/console/api/tenants/$TENANT/service-plugins/action/"

req "租户目录（自有模式缺失清单）" 200 "$OUT/tp_b.json" "${PAUTH[@]}" "$BASE/console/api/tenants/$TENANT/service-plugins/"
MISS2=$("$PY" -c "
import json
d=json.load(open('$OUT/tp_b.json'))
e=[r for r in d['results'] if r['code']=='aliyun_oss'][0]
print('%s|%s|%s' % (e['status'], e['credential_mode'], '|'.join(e['missing_config_keys'])))
")
ast_eq "仅缺租户四项（modes 过滤平台字段）" "approved|tenant_own|tenant:access_key_id|tenant:access_key_secret|tenant:bucket|tenant:endpoint" "$MISS2"

req "保存租户 AK/SK/bucket/endpoint" 200 "$OUT/cfg4.json" -X POST "${PAUTH[@]}" -d '{"plugin":"aliyun_oss","config":{"access_key_id":"PLG4E2EOWNID","access_key_secret":"PLG4E2EOWNSECRET","bucket":"plg4e2e-own-bkt","endpoint":"oss-cn-own.aliyuncs.com","path_prefix":""}}' "$BASE/console/api/tenants/$TENANT/service-plugins/config/"
ast_eq "配置回显（AK 明文/SK 掩码）" "PLG4E2EOWNID|******" "$(jget "$OUT/cfg4.json" "['config']['access_key_id']")|$(jget "$OUT/cfg4.json" "['config']['access_key_secret']")"
ast_eq "自有模式就绪（不依赖平台凭证）" "True|0" "$(jget "$OUT/cfg4.json" "['config_ready']")|$("$PY" -c "
import json
print(len(json.load(open('$OUT/cfg4.json'))['missing_config_keys']))
")"

DB_SEC=$(dbsh "
from service_plugins.models import TenantPlugin
from tenants.security import decrypt_secret
tp = TenantPlugin.objects.get(tenant__code='$TENANT', plugin__code='aliyun_oss')
raw = tp.config.get('access_key_secret') or ''
print('DB SEC enc=%s dec=%s' % (raw != 'PLG4E2EOWNSECRET' and raw.startswith('gAAAA'), decrypt_secret(raw) if raw else ''))
")
ast_eq "密文入库（Fernet 加密可解回）" "DB SEC enc=True dec=PLG4E2EOWNSECRET" "$DB_SEC"

req "启用（自有模式）" 200 "$OUT/ap7.json" -X POST "${PAUTH[@]}" -d '{"plugin":"aliyun_oss","action":"enable"}' "$BASE/console/api/tenants/$TENANT/service-plugins/action/"
ast_eq "自有模式启用" "enabled" "$(jget "$OUT/ap7.json" "['status']")"

upload_media "$OUT/plg4e2e_own.png" "PLG4E2E 自有存储图" "$OUT/m4.json"
ast_eq "自有模式对象键（无租户前缀）" "mock_oss_plg4e2e_own.png" "$(jget "$OUT/m4.json" "['url']" | sed 's|https://mock.oss.local/||')"

echo "== 22. [PLG-4] 停用回退与负例 =="
req "停用插件" 200 "$OUT/ap8.json" -X POST "${PAUTH[@]}" -d '{"plugin":"aliyun_oss","action":"disable"}' "$BASE/console/api/tenants/$TENANT/service-plugins/action/"
ast_eq "停用后状态" "disabled" "$(jget "$OUT/ap8.json" "['status']")"
upload_media "$OUT/plg4e2e_back.png" "PLG4E2E 回退图" "$OUT/m5.json"
ast_eq "回退本地存储" "local" "$(jget "$OUT/m5.json" "['storage']")"
ast_has "回退 URL 前缀" "/media/tenants/local/" "$(jget "$OUT/m5.json" "['url']")"

req "未提供文件 → 400" 400 "$OUT/n1.json" -H "$H" -H "Authorization: Token $STOKEN" -X POST "$BASE/api/content/media/"
ast_eq "缺文件提示" "未提供文件（file）" "$(jget "$OUT/n1.json" "['error']")"
req "空文件 → 400" 400 "$OUT/n2.json" -H "$H" -H "Authorization: Token $STOKEN" \
  -F "file=@$OUT/plg4e2e_empty.png;type=image/png" "$BASE/api/content/media/"
ast_eq "空文件提示" "文件内容为空" "$(jget "$OUT/n2.json" "['error']")"
req "超限文件（11MB）→ 400" 400 "$OUT/n3.json" -H "$H" -H "Authorization: Token $STOKEN" \
  -F "file=@$OUT/plg4e2e_big.bin" "$BASE/api/content/media/"
ast_eq "超限提示" "文件超过大小限制（10MB）" "$(jget "$OUT/n3.json" "['error']")"
req "未登录上传 → 401" 401 "$OUT/n4.json" -H "$H" \
  -F "file=@$OUT/plg4e2e_local.png;type=image/png" "$BASE/api/content/media/"
req "无 media_id 关联 → 400" 400 "$OUT/n5.json" -H "$H" -H "Authorization: Token $STOKEN" -H "$J" \
  -d '{"is_primary":true}' "$BASE/api/products/$P/images/create/"
ast_eq "缺素材提示" "请先上传图片获取素材 ID（media_id）" "$(jget "$OUT/n5.json" "['error']")"
req "无效 media_id → 400" 400 "$OUT/n6.json" -H "$H" -H "Authorization: Token $STOKEN" -H "$J" \
  -d '{"media_id":99999999}' "$BASE/api/products/$P/images/create/"
ast_eq "无效素材提示" "素材不存在（media_id 无效）" "$(jget "$OUT/n6.json" "['error']")"
req "图片关联不存在 → 404" 404 "$OUT/n7.json" -H "$H" -H "Authorization: Token $STOKEN" -X DELETE "$BASE/api/products/$P/images/99999999/delete/"

echo "== 23. [PLG-4] 终清理与基线还原 =="
assert_clean "PLG-4"
req "租户插件目录还原" 200 "$OUT/tp9.json" "${PAUTH[@]}" "$BASE/console/api/tenants/$TENANT/service-plugins/"
ast_eq "aliyun_oss 回到未开通" "none" "$("$PY" -c "
import json
d=json.load(open('$OUT/tp9.json'))
print([r for r in d['results'] if r['code']=='aliyun_oss'][0]['status'])")"
req "平台凭证已清空" 200 "$OUT/det9.json" "${PAUTH[@]}" "$BASE/console/api/service-plugins/aliyun_oss/"
ast_eq "平台凭证未就绪" "False" "$(jget "$OUT/det9.json" "['platform_config_ready']")"

echo "== 24. [PLG-5] Schema 核验与双插件开通 =="
OUT="$OUTROOT/s5"; mkdir -p "$OUT"
req "银盛插件详情" 200 "$OUT/ydet.json" "${PAUTH[@]}" "$BASE/console/api/service-plugins/yspay/"
YF=$("$PY" -c "
import json
d=json.load(open('$OUT/ydet.json'))
p=d['plugin']
fields=p['config_schema']['fields']
by={f['key']: f for f in fields}
ok = ([f['key'] for f in fields] == ['merchant_no','secret']
      and by['merchant_no'].get('required') is True and not by['merchant_no'].get('secret')
      and by['secret'].get('required') is True and by['secret'].get('secret') is True
      and set(p['credential_modes']) == {'tenant_own'}
      and p['category'] == 'payment')
print('%s|%s' % (ok, p['name']))
")
ast_eq "银盛 Schema（商户号+密钥/仅自有模式/支付类）" "True|银盛支付" "$YF"

req "大鸿签插件详情" 200 "$OUT/edet.json" "${PAUTH[@]}" "$BASE/console/api/service-plugins/ehq_sign/"
EF=$("$PY" -c "
import json
d=json.load(open('$OUT/edet.json'))
p=d['plugin']
fields=p['config_schema']['fields']
by={f['key']: f for f in fields}
ok = ([f['key'] for f in fields] == ['app_id','app_secret']
      and by['app_id'].get('required') is True and not by['app_id'].get('secret')
      and by['app_secret'].get('required') is True and by['app_secret'].get('secret') is True
      and set(p['credential_modes']) == {'tenant_own'}
      and p['category'] == 'sign')
print('%s|%s' % (ok, p['name']))
")
ast_eq "大鸿签 Schema（AppID+AppSecret/仅自有模式/签章类）" "True|大鸿签电子签" "$EF"

req "银盛申请（tenant_own）" 200 "$OUT/yap1.json" -X POST "${PAUTH[@]}" -d '{"plugin":"yspay","action":"apply","credential_mode":"tenant_own","note":"PLG5E2E"}' "$BASE/console/api/tenants/$TENANT/service-plugins/action/"
req "银盛审核通过" 200 "$OUT/yap2.json" -X POST "${PAUTH[@]}" -d '{"plugin":"yspay","action":"approve"}' "$BASE/console/api/tenants/$TENANT/service-plugins/action/"
ast_eq "银盛审核后状态" "approved" "$(jget "$OUT/yap2.json" "['status']")"
req "银盛保存租户凭证" 200 "$OUT/ycfg.json" -X POST "${PAUTH[@]}" -d '{"plugin":"yspay","config":{"merchant_no":"PLG5E2EMERCHANT","secret":"PLG5E2ESECRET"}}' "$BASE/console/api/tenants/$TENANT/service-plugins/config/"
ast_eq "银盛配置（商户号明文/密钥掩码）" "PLG5E2EMERCHANT|******" "$(jget "$OUT/ycfg.json" "['config']['merchant_no']")|$(jget "$OUT/ycfg.json" "['config']['secret']")"
ast_eq "银盛配置就绪" "True" "$(jget "$OUT/ycfg.json" "['config_ready']")"
req "银盛启用" 200 "$OUT/yap3.json" -X POST "${PAUTH[@]}" -d '{"plugin":"yspay","action":"enable"}' "$BASE/console/api/tenants/$TENANT/service-plugins/action/"
ast_eq "银盛启用后状态" "enabled|已启用" "$(jget "$OUT/yap3.json" "['status']")|$(jget "$OUT/yap3.json" "['status_label']")"

req "大鸿签申请（tenant_own）" 200 "$OUT/eap1.json" -X POST "${PAUTH[@]}" -d '{"plugin":"ehq_sign","action":"apply","credential_mode":"tenant_own","note":"PLG5E2E"}' "$BASE/console/api/tenants/$TENANT/service-plugins/action/"
req "大鸿签审核通过" 200 "$OUT/eap2.json" -X POST "${PAUTH[@]}" -d '{"plugin":"ehq_sign","action":"approve"}' "$BASE/console/api/tenants/$TENANT/service-plugins/action/"
ast_eq "大鸿签审核后状态" "approved" "$(jget "$OUT/eap2.json" "['status']")"
req "大鸿签保存租户凭证" 200 "$OUT/ecfg.json" -X POST "${PAUTH[@]}" -d '{"plugin":"ehq_sign","config":{"app_id":"PLG5E2EAPPID","app_secret":"PLG5E2EAPPSECRET"}}' "$BASE/console/api/tenants/$TENANT/service-plugins/config/"
ast_eq "大鸿签配置（AppID 明文/Secret 掩码）" "PLG5E2EAPPID|******" "$(jget "$OUT/ecfg.json" "['config']['app_id']")|$(jget "$OUT/ecfg.json" "['config']['app_secret']")"
ast_eq "大鸿签配置就绪" "True" "$(jget "$OUT/ecfg.json" "['config_ready']")"
req "大鸿签启用" 200 "$OUT/eap3.json" -X POST "${PAUTH[@]}" -d '{"plugin":"ehq_sign","action":"enable"}' "$BASE/console/api/tenants/$TENANT/service-plugins/action/"
ast_eq "大鸿签启用后状态" "enabled" "$(jget "$OUT/eap3.json" "['status']")"

DB_SEC=$(dbsh "
from service_plugins.models import TenantPlugin
from tenants.security import decrypt_secret
tp = TenantPlugin.objects.get(tenant__code='$TENANT', plugin__code='yspay')
raw = tp.config.get('secret') or ''
print('DB SEC enc=%s dec=%s' % (raw != 'PLG5E2ESECRET' and raw.startswith('gAAAA'), decrypt_secret(raw) if raw else ''))
")
ast_eq "银盛密钥密文入库（Fernet 可解回）" "DB SEC enc=True dec=PLG5E2ESECRET" "$DB_SEC"

echo "== 25. [PLG-5] 夹具与登录 + 支付通道目录 =="
E2E_USER=plg5e2e_user
E2E_PWD=$("$PY" -c 'import secrets;print(secrets.token_urlsafe(12))')
export PLG5E2E_PWD="$E2E_PWD"

fixtures_p5(){
  "$PY" "$BACK_DIR/manage.py" shell -c "
import os
from decimal import Decimal
from django.contrib.auth import get_user_model
from products.models import Product, Sku
from warehouse.models import Warehouse
from warehouse.services import record_movement

wh = Warehouse.objects.filter(is_active=True).order_by('-is_default', 'id').first()
p = Product.objects.create(title='PLG5E2E 商品', slug='plg5e2e-goods', status='published',
                           summary='插件支付测试商品', content='<p>PLG5E2E</p>', has_specs=False,
                           material_type='finished')
s = Sku.objects.create(product=p, code='PLG5E2E-G-S1', price=Decimal('15.00'), is_active=True)
record_movement(s, wh, 'adjust', quantity=50, remark='PLG5E2E 期初')
U = get_user_model()
u = U.objects.filter(username='$E2E_USER').first()
if u:
    u.set_password(os.environ['PLG5E2E_PWD'])
    u.save()
else:
    U.objects.create_user(username='$E2E_USER', password=os.environ['PLG5E2E_PWD'])
print('DB FIX P=%d SKU=%d WH=%d' % (p.id, s.id, wh.id))
" 2>&1 | grep '^DB FIX' | tail -1
}

FIX=$(fixtures_p5)
eval "${FIX#DB FIX }"
echo "  夹具: P=$P SKU=$SKU WH=$WH"
BODY=$(printf '{"username":"%s","password":"%s"}' "$E2E_USER" "$E2E_PWD")
req "租户用户登录" 200 "$OUT/ulogin.json" -H "$H" -X POST -H "$J" -d "$BODY" "$BASE/api/auth/login/"
UTOKEN=$(jget "$OUT/ulogin.json" "['token']")
UAUTH=( -H "$H" -H "Authorization: Token $UTOKEN" -H "$J" )
ast_ne "用户 Token 非空" "" "$UTOKEN"

req "支付通道目录" 200 "$OUT/ch.json" "${UAUTH[@]}" "$BASE/api/orders/pay-channels/"
CH=$("$PY" -c "
import json
d=json.load(open('$OUT/ch.json'))['results']
print('|'.join('%s=%s' % (c['code'], c['enabled']) for c in d))
")
ast_eq "双通道开启（微信恒可用/银盛按插件）" "wechat=True|yspay=True" "$CH"
req "未登录访问通道目录 → 401" 401 "$OUT/ch401.json" -H "$H" "$BASE/api/orders/pay-channels/"

order_create_p5(){
  # $1=数量 $2=输出文件 → 回显订单 ID/号
  local qty=$1 file=$2
  BODY=$(printf '{"order_type":"product","payment_method":"yspay","receiver":{"name":"PLG5E2E 张三","phone":"13800000001","province":"广东省","city":"深圳市","district":"南山区","detail":"测试路 1 号"},"items":[{"product_id":%s,"sku_id":%s,"quantity":%s}]}' "$P" "$SKU" "$qty")
  req "创建订单 qty=$qty" 201 "$file" "${UAUTH[@]}" -X POST -d "$BODY" "$BASE/api/orders/create/"
}

echo "== 26. [PLG-5] 银盛下单 / 落账 / 幂等 / H5 =="
order_create_p5 2 "$OUT/o1.json"
O1_ID=$(jget "$OUT/o1.json" "['id']")
O1_NO=$(jget "$OUT/o1.json" "['order_number']")
ast_eq "订单1 初始 pending" "pending" "$(jget "$OUT/o1.json" "['status']")"
ast_eq "订单1 实付 30.00" "30.00" "$(jget "$OUT/o1.json" "['final_amount']")"

req "发起银盛支付(scene=mp)" 200 "$OUT/pay1.json" "${UAUTH[@]}" -X POST -d '{"payment_method":"yspay","scene":"mp"}' "$BASE/api/orders/$O1_ID/pay/"
ast_eq "银盛通道为插件" "plugin|jsapi" "$(jget "$OUT/pay1.json" "['channel']")|$(jget "$OUT/pay1.json" "['pay_method']")"
ast_eq "debug 标记" "True" "$(jget "$OUT/pay1.json" "['debug']")"
ast_eq "mock 交易号可辨识" "prepay_id=mock_yspay_$O1_NO" "$(jget "$OUT/pay1.json" "['pay_params']['package']")"
ast_eq "调起参数 appId" "wx_mock_yspay_appid" "$(jget "$OUT/pay1.json" "['pay_params']['appId']")"

printf '%s' '{"payment_method":"yspay"}' > "$OUT/sync1_body.json"
req "支付结果同步(yspay)" 200 "$OUT/sync1.json" "${UAUTH[@]}" -X POST --data-binary @"$OUT/sync1_body.json" "$BASE/api/orders/$O1_ID/pay/sync/"
ast_eq "sync paid/trade_state" "True|SUCCESS" "$(jget "$OUT/sync1.json" "['paid']")|$(jget "$OUT/sync1.json" "['trade_state']")"
ast_eq "sync 后订单状态" "confirmed" "$(jget "$OUT/sync1.json" "['status']")"
DB1=$(dbsh "
from orders.models import Order
o = Order.objects.get(order_number='$O1_NO')
p = o.payments.first()
print('DB O=%s P=%s|%s|%s' % (o.status, p.status, p.payment_method, p.transaction_id))
")
ast_eq "落账 Payment（yspay/mock 交易号）" "DB O=confirmed P=success|yspay|mock_yspay_$O1_NO" "$DB1"
MOV1=$(dbsh "
from warehouse.models import StockMovement
m = StockMovement.objects.filter(biz_ref='$O1_NO', biz_type='sale_out').first()
print('DB MOV %s q=%s locked=%s' % (m.biz_type if m else 'NONE', m.quantity if m else '-', m.locked_quantity if m else '-'))
")
ast_eq "sale_out 销售出库流水" "DB MOV sale_out q=-2 locked=-2" "$MOV1"
WG2=$(dbsh "
from warehouse.models import WarehouseGoods
wg = WarehouseGoods.objects.get(sku__code='PLG5E2E-G-S1')
print('DB WG q=%d locked=%d' % (wg.quantity, wg.locked_quantity))
")
ast_eq "落账后库存 48/锁定 0" "DB WG q=48 locked=0" "$WG2"

req "已落账重复 sync" 200 "$OUT/sync1b.json" "${UAUTH[@]}" -X POST --data-binary @"$OUT/sync1_body.json" "$BASE/api/orders/$O1_ID/pay/sync/"
ast_eq "重复 sync 快捷返回" "True|订单已支付" "$(jget "$OUT/sync1b.json" "['paid']")|$(jget "$OUT/sync1b.json" "['message']")"
req "已支付再发起 pay → 400" 400 "$OUT/pay1b.json" "${UAUTH[@]}" -X POST -d '{"payment_method":"yspay","scene":"mp"}' "$BASE/api/orders/$O1_ID/pay/"
NPAY=$(dbsh "
from orders.models import Order
print('DB PAYN=%d' % Order.objects.get(order_number='$O1_NO').payments.count())
")
ast_eq "未产生重复支付记录" "DB PAYN=1" "$NPAY"

order_create_p5 2 "$OUT/o2.json"
O2_ID=$(jget "$OUT/o2.json" "['id']")
O2_NO=$(jget "$OUT/o2.json" "['order_number']")
req "发起银盛支付(scene=h5)" 200 "$OUT/pay2.json" "${UAUTH[@]}" -X POST -d '{"payment_method":"yspay","scene":"h5"}' "$BASE/api/orders/$O2_ID/pay/"
ast_eq "H5 插件通道" "plugin|h5" "$(jget "$OUT/pay2.json" "['channel']")|$(jget "$OUT/pay2.json" "['pay_method']")"
ast_eq "H5 mock 跳转链接" "https://mock.yspay.local/pay/$O2_NO" "$(jget "$OUT/pay2.json" "['mweb_url']")"
req "H5 支付同步" 200 "$OUT/sync2.json" "${UAUTH[@]}" -X POST --data-binary @"$OUT/sync1_body.json" "$BASE/api/orders/$O2_ID/pay/sync/"
ast_eq "订单2 confirmed" "confirmed" "$(jget "$OUT/sync2.json" "['status']")"

echo "== 27. [PLG-5] 银盛回调与负例 =="
order_create_p5 1 "$OUT/o3.json"
O3_ID=$(jget "$OUT/o3.json" "['id']")
O3_NO=$(jget "$OUT/o3.json" "['order_number']")
printf '%s' "{\"dev\":true,\"event_type\":\"PAY_SUCCESS\",\"out_trade_no\":\"$O3_NO\",\"trade_no\":\"plg5e2e_cb_txn_1\",\"amount_fen\":1500}" > "$OUT/cb1_body.json"
req "回调 PAY_SUCCESS" 200 "$OUT/cb1.json" -H "$H" -H "$J" --data-binary @"$OUT/cb1_body.json" "$BASE/api/service-plugins/callback/yspay/"
ast_eq "回调处理结果（handle/settled）" "payment|True" "$(jget "$OUT/cb1.json" "['result']['handle']")|$(jget "$OUT/cb1.json" "['result']['settled']")"
ast_eq "回调落账订单一致" "$O3_ID" "$(jget "$OUT/cb1.json" "['result']['order_id']")"
DB3=$(dbsh "
from orders.models import Order
o = Order.objects.get(order_number='$O3_NO')
p = o.payments.first()
print('DB O=%s P=%s TXN=%s' % (o.status, p.payment_method, p.transaction_id))
")
ast_eq "回调落账（yspay 真实交易号）" "DB O=confirmed P=yspay TXN=plg5e2e_cb_txn_1" "$DB3"
req "重复回调（幂等）" 200 "$OUT/cb1b.json" -H "$H" -H "$J" --data-binary @"$OUT/cb1_body.json" "$BASE/api/service-plugins/callback/yspay/"
ast_eq "重复回调 settled=false" "False" "$(jget "$OUT/cb1b.json" "['result']['settled']")"

order_create_p5 1 "$OUT/o4.json"
O4_ID=$(jget "$OUT/o4.json" "['id']")
O4_NO=$(jget "$OUT/o4.json" "['order_number']")
printf '%s' "{\"dev\":true,\"event_type\":\"PAY_SUCCESS\",\"out_trade_no\":\"$O4_NO\",\"trade_no\":\"plg5e2e_cb_txn_2\",\"amount_fen\":999}" > "$OUT/cb2_body.json"
req "回调金额不一致 → 400" 400 "$OUT/cb2.json" -H "$H" -H "$J" --data-binary @"$OUT/cb2_body.json" "$BASE/api/service-plugins/callback/yspay/"
ast_has "金额不一致提示" "回调金额不一致" "$(jget "$OUT/cb2.json" "['detail']")"
DB4=$(dbsh "
from orders.models import Order
print('DB O=%s' % Order.objects.get(order_number='$O4_NO').status)
")
ast_eq "金额校验失败订单仍 pending" "DB O=pending" "$DB4"
printf '%s' '{"dev":true,"event_type":"PAY_SUCCESS","out_trade_no":"PLG5E2E-NOPE","trade_no":"plg5e2e_cb_nope","amount_fen":100}' > "$OUT/cb3_body.json"
req "回调订单不存在 → 400" 400 "$OUT/cb3.json" -H "$H" -H "$J" --data-binary @"$OUT/cb3_body.json" "$BASE/api/service-plugins/callback/yspay/"
ast_has "订单不存在提示" "订单不存在" "$(jget "$OUT/cb3.json" "['detail']")"
printf '%s' '{"dev":true,"event_type":"REFUND.SUCCESS","out_refund_no":"YSPLG5E2E"}' > "$OUT/cb4_body.json"
req "REFUND.* 事件（仅留痕）" 200 "$OUT/cb4.json" -H "$H" -H "$J" --data-binary @"$OUT/cb4_body.json" "$BASE/api/service-plugins/callback/yspay/"
ast_eq "退款回调 handle" "refund" "$(jget "$OUT/cb4.json" "['result']['handle']")"
printf '%s' "{\"dev\":true,\"event_type\":\"PAY_SUCCESS\",\"out_trade_no\":\"$O4_NO\",\"trade_no\":\"plg5e2e_cb_txn_2\",\"amount_fen\":1500}" > "$OUT/cb5_body.json"
req "补正回调（正确金额）" 200 "$OUT/cb5.json" -H "$H" -H "$J" --data-binary @"$OUT/cb5_body.json" "$BASE/api/service-plugins/callback/yspay/"
ast_eq "订单4 落账" "True" "$(jget "$OUT/cb5.json" "['result']['settled']")"

echo "== 28. [PLG-5] 退款与电子合同全链 =="
BODY=$(printf '{"order":%s,"amount":"30.00","reason":"PLG5E2E 退款"}' "$O2_ID")
req "创建退款单" 201 "$OUT/rf1.json" "${UAUTH[@]}" -X POST -d "$BODY" "$BASE/api/orders/refunds/create/"
RF_ID=$(jget "$OUT/rf1.json" "['id']")
ast_ne "退款单 ID 非空" "" "$RF_ID"
req "批准退款（银盛插件 mock）" 200 "$OUT/rf2.json" "${UAUTH[@]}" -X PUT "$BASE/api/orders/refunds/$RF_ID/approve/"
ast_eq "银盛退款单号（YS 幂等前缀）" "mock_refund_YSYS$O2_NO" "$(jget "$OUT/rf2.json" "['yspay_refund']['refund_no']")"
ast_eq "微信退款未触发" "None" "$(jget "$OUT/rf2.json" "['wechat_refund']")"
DBR=$(dbsh "
from orders.models import Order, Refund
o = Order.objects.get(order_number='$O2_NO')
r = Refund.objects.get(pk=$RF_ID)
print('DB O=%s RF=%s' % (o.status, r.status))
")
ast_eq "订单2 已退款/退款单 approved" "DB O=refunded RF=approved" "$DBR"
req "重复批准 → 400" 400 "$OUT/rf3.json" "${UAUTH[@]}" -X PUT "$BASE/api/orders/refunds/$RF_ID/approve/"

req "合同详情（未发起基线）" 200 "$OUT/c0.json" "${SAUTH[@]}" "$BASE/api/orders/$O1_ID/contract/"
ast_eq "无合同时 contract=null 且插件已开通" "None|True" "$(jget "$OUT/c0.json" "['contract']")|$(jget "$OUT/c0.json" "['plugin_enabled']")"

req "发起签署（默认取收货人）" 201 "$OUT/c1.json" "${SAUTH[@]}" -X POST -d '{}' "$BASE/api/orders/$O1_ID/contract/create/"
C1_ID=$(jget "$OUT/c1.json" "['id']")
ast_eq "mock 合同号" "mock_ehq_$O1_NO" "$(jget "$OUT/c1.json" "['contract_no']")"
ast_eq "签署链接" "https://mock.ehqsign.local/sign/mock_ehq_$O1_NO" "$(jget "$OUT/c1.json" "['sign_url']")"
ast_eq "初始状态 signing/签署中" "signing|签署中" "$(jget "$OUT/c1.json" "['status']")|$(jget "$OUT/c1.json" "['status_label']")"
ast_eq "签署人取收货人" "PLG5E2E 张三|13800000001" "$(jget "$OUT/c1.json" "['signer_name']")|$(jget "$OUT/c1.json" "['signer_phone']")"

req "重复发起 → 400" 400 "$OUT/c2.json" "${SAUTH[@]}" -X POST -d '{}' "$BASE/api/orders/$O1_ID/contract/create/"
ast_has "已有生效合同提示" "已有生效合同" "$(jget "$OUT/c2.json" "['message']")"

req "主动同步（mock 恒签署中）" 200 "$OUT/c3.json" "${SAUTH[@]}" -X POST "$BASE/api/orders/$O1_ID/contract/sync/"
ast_eq "同步后状态" "signing" "$(jget "$OUT/c3.json" "['status']")"

printf '%s' "{\"dev\":true,\"event_type\":\"SIGN_COMPLETED\",\"contract_no\":\"mock_ehq_$O1_NO\"}" > "$OUT/ecb1_body.json"
req "回调 SIGN_COMPLETED" 200 "$OUT/ecb1.json" -H "$H" -H "$J" --data-binary @"$OUT/ecb1_body.json" "$BASE/api/service-plugins/callback/ehq_sign/"
ast_eq "回调处理（contract/signed/updated）" "contract|signed|True" "$(jget "$OUT/ecb1.json" "['result']['handle']")|$(jget "$OUT/ecb1.json" "['result']['status']")|$(jget "$OUT/ecb1.json" "['result']['updated']")"
req "重复回调（幂等）" 200 "$OUT/ecb1b.json" -H "$H" -H "$J" --data-binary @"$OUT/ecb1_body.json" "$BASE/api/service-plugins/callback/ehq_sign/"
ast_eq "重复回调 updated=false" "False" "$(jget "$OUT/ecb1b.json" "['result']['updated']")"
DB_C1=$(dbsh "
from orders.models import OrderContract
c = OrderContract.objects.get(pk=$C1_ID)
print('DB C status=%s signed_at=%s' % (c.status, bool(c.signed_at)))
")
ast_eq "合同已签署且签署时间落库" "DB C status=signed signed_at=True" "$DB_C1"

req "用户订单详情可见合同" 200 "$OUT/od1.json" "${UAUTH[@]}" "$BASE/api/orders/$O1_ID/"
ast_eq "用户侧合同状态" "signed|mock_ehq_$O1_NO" "$(jget "$OUT/od1.json" "['contract']['status']")|$(jget "$OUT/od1.json" "['contract']['contract_no']")"
req "已签署撤销 → 400" 400 "$OUT/c4.json" "${SAUTH[@]}" -X POST "$BASE/api/orders/$O1_ID/contract/revoke/"
ast_has "撤销守卫提示" "仅签署前的合同可撤销" "$(jget "$OUT/c4.json" "['message']")"

order_create_p5 1 "$OUT/o6.json"
O6_ID=$(jget "$OUT/o6.json" "['id']")
O6_NO=$(jget "$OUT/o6.json" "['order_number']")
req "新单发起签署" 201 "$OUT/c5.json" "${SAUTH[@]}" -X POST -d '{"title":"PLG5E2E 服务合同"}' "$BASE/api/orders/$O6_ID/contract/create/"
ast_eq "自定义标题" "PLG5E2E 服务合同" "$(jget "$OUT/c5.json" "['title']")"
req "撤销（签署前）" 200 "$OUT/c6.json" "${SAUTH[@]}" -X POST "$BASE/api/orders/$O6_ID/contract/revoke/"
ast_eq "撤销后状态 revoked" "revoked" "$(jget "$OUT/c6.json" "['status']")"
req "撤销后重建（mock 合同号复用不冲突）" 201 "$OUT/c7.json" "${SAUTH[@]}" -X POST -d '{}' "$BASE/api/orders/$O6_ID/contract/create/"
NCT=$(dbsh "
from orders.models import Order
print('DB NCT=%d' % Order.objects.get(order_number='$O6_NO').contracts.count())
")
ast_eq "合同历史保留（2 条）" "DB NCT=2" "$NCT"

req "用户 Token 访问合同端点 → 403" 403 "$OUT/c403.json" "${UAUTH[@]}" "$BASE/api/orders/$O6_ID/contract/"
req "未登录访问合同端点 → 401" 401 "$OUT/c401.json" -H "$H" "$BASE/api/orders/$O6_ID/contract/"
req "订单不存在发起 → 404" 404 "$OUT/c9.json" "${SAUTH[@]}" -X POST -d '{}' "$BASE/api/orders/99999999/contract/create/"
req "同步无合同订单 → 404" 404 "$OUT/c10.json" "${SAUTH[@]}" -X POST "$BASE/api/orders/$O4_ID/contract/sync/"

printf '%s' '{"dev":false,"event_type":"SIGN_COMPLETED","contract_no":"mock_ehq_PLG5E2E-ANY"}' > "$OUT/ecb2_body.json"
req "回调非 dev 载荷 → 400" 400 "$OUT/ecb2.json" -H "$H" -H "$J" --data-binary @"$OUT/ecb2_body.json" "$BASE/api/service-plugins/callback/ehq_sign/"
ast_has "非 dev 载荷提示" "调试模式仅接受 dev 回调载荷" "$(jget "$OUT/ecb2.json" "['detail']")"
printf '%s' '{"dev":true,"event_type":"SIGN_COMPLETED","contract_no":"mock_ehq_PLG5E2E-NOPE"}' > "$OUT/ecb3_body.json"
req "回调合同不存在 → 400" 400 "$OUT/ecb3.json" -H "$H" -H "$J" --data-binary @"$OUT/ecb3_body.json" "$BASE/api/service-plugins/callback/ehq_sign/"
ast_has "合同不存在提示" "合同不存在" "$(jget "$OUT/ecb3.json" "['detail']")"
printf '%s' '{"dev":true,"event_type":"SIGN_UNKNOWN","contract_no":"mock_ehq_X"}' > "$OUT/ecb4_body.json"
req "未知事件（忽略）" 200 "$OUT/ecb4.json" -H "$H" -H "$J" --data-binary @"$OUT/ecb4_body.json" "$BASE/api/service-plugins/callback/ehq_sign/"
ast_eq "未知事件 handle" "ignored" "$(jget "$OUT/ecb4.json" "['result']['handle']")"

echo "== 29. [PLG-5] 停用回退 =="
req "停用银盛" 200 "$OUT/yap4.json" -X POST "${PAUTH[@]}" -d '{"plugin":"yspay","action":"disable"}' "$BASE/console/api/tenants/$TENANT/service-plugins/action/"
ast_eq "银盛停用后状态" "disabled" "$(jget "$OUT/yap4.json" "['status']")"
req "通道目录（银盛实时关闭）" 200 "$OUT/ch2.json" "${UAUTH[@]}" "$BASE/api/orders/pay-channels/"
CH2=$("$PY" -c "
import json
d=json.load(open('$OUT/ch2.json'))['results']
print('|'.join('%s=%s' % (c['code'], c['enabled']) for c in d))
")
ast_eq "微信不受影响/银盛关闭" "wechat=True|yspay=False" "$CH2"
order_create_p5 1 "$OUT/o7.json"
O7_ID=$(jget "$OUT/o7.json" "['id']")
req "停用后发起银盛 pay → 400" 400 "$OUT/pay3.json" "${UAUTH[@]}" -X POST -d '{"payment_method":"yspay","scene":"mp"}' "$BASE/api/orders/$O7_ID/pay/"
ast_eq "未开通提示" "该店铺未开通银盛支付" "$(jget "$OUT/pay3.json" "['message']")"
req "停用后银盛 sync → 400" 400 "$OUT/sync3.json" "${UAUTH[@]}" -X POST --data-binary @"$OUT/sync1_body.json" "$BASE/api/orders/$O7_ID/pay/sync/"
ast_has "sync 未开通提示" "该店铺未开通银盛支付" "$(jget "$OUT/sync3.json" "['message']")"
req "停用后微信 pay（旧通道回退）" 200 "$OUT/pay4.json" "${UAUTH[@]}" -X POST -d '{"payment_method":"wechat","scene":"mp"}' "$BASE/api/orders/$O7_ID/pay/"
ast_eq "微信旧通道标记" "legacy|True" "$(jget "$OUT/pay4.json" "['channel']")|$(jget "$OUT/pay4.json" "['debug']")"

BODY=$(printf '{"order":%s,"amount":"15.00","reason":"PLG5E2E 停用退款"}' "$O3_ID")
req "创建退款单（停用后）" 201 "$OUT/rf4.json" "${UAUTH[@]}" -X POST -d "$BODY" "$BASE/api/orders/refunds/create/"
RF_ID2=$(jget "$OUT/rf4.json" "['id']")
req "批准退款（插件跳过）" 200 "$OUT/rf5.json" "${UAUTH[@]}" -X PUT "$BASE/api/orders/refunds/$RF_ID2/approve/"
ast_eq "银盛退款跳过（null）" "None|None" "$(jget "$OUT/rf5.json" "['yspay_refund']")|$(jget "$OUT/rf5.json" "['wechat_refund']")"
DB7=$(dbsh "
from orders.models import Order
print('DB O=%s' % Order.objects.get(order_number='$O3_NO').status)
")
ast_eq "订单3 仍完成退款" "DB O=refunded" "$DB7"

req "停用大鸿签" 200 "$OUT/eap4.json" -X POST "${PAUTH[@]}" -d '{"plugin":"ehq_sign","action":"disable"}' "$BASE/console/api/tenants/$TENANT/service-plugins/action/"
ast_eq "大鸿签停用后状态" "disabled" "$(jget "$OUT/eap4.json" "['status']")"
req "停用后合同详情（存量可见）" 200 "$OUT/c11.json" "${SAUTH[@]}" "$BASE/api/orders/$O1_ID/contract/"
ast_eq "存量合同可见/插件已停用" "signed|False" "$(jget "$OUT/c11.json" "['contract']['status']")|$(jget "$OUT/c11.json" "['plugin_enabled']")"
req "停用后发起 → 400" 400 "$OUT/c12.json" "${SAUTH[@]}" -X POST -d '{}' "$BASE/api/orders/$O4_ID/contract/create/"
ast_eq "未开通电子签提示" "该店铺未开通电子签" "$(jget "$OUT/c12.json" "['message']")"
req "停用后同步 → 400" 400 "$OUT/c13.json" "${SAUTH[@]}" -X POST "$BASE/api/orders/$O1_ID/contract/sync/"
ast_has "同步未开通提示" "未开通电子签" "$(jget "$OUT/c13.json" "['message']")"

echo "== 30. [PLG-5] 终清理与基线还原 =="
assert_clean "PLG-5"
req "租户插件目录还原" 200 "$OUT/tp9.json" "${PAUTH[@]}" "$BASE/console/api/tenants/$TENANT/service-plugins/"
REST=$("$PY" -c "
import json
d=json.load(open('$OUT/tp9.json'))['results']
by={r['code']: r['status'] for r in d}
print('%s|%s' % (by.get('yspay'), by.get('ehq_sign')))
")
ast_eq "双插件回到未开通" "none|none" "$REST"
# 银盛/大鸿签为纯 tenant_own（Schema 无平台字段，platform_config_ready 恒 True），复位以目录 none 为准

echo "== 31. 终清理与基线还原（八插件复位） =="
OUT="$OUTROOT/s6"; mkdir -p "$OUT"
assert_clean "终清理"
req "租户插件目录还原" 200 "$OUT/tp.json" "${PAUTH[@]}" "$BASE/console/api/tenants/$TENANT/service-plugins/"
REST_5=$("$PY" -c "
import json
d=json.load(open('$OUT/tp.json'))['results']
by={r['code']: r['status'] for r in d}
print('|'.join(by.get(c, 'MISSING') for c in ['wechat_pay','aliyun_sms','aliyun_oss','yspay','ehq_sign','douyin','wechat_channels','xiaohongshu']))")
ast_eq "八插件回到未开通" "none|none|none|none|none|none|none|none" "$REST_5"
# yspay/ehq_sign 无平台字段（tenant_own 单模式），平台凭证复位仅校验其余三插件
for CODE in wechat_pay aliyun_sms aliyun_oss; do
  req "插件详情（$CODE 平台凭证复位）" 200 "$OUT/det_$CODE.json" "${PAUTH[@]}" "$BASE/console/api/service-plugins/$CODE/"
  ast_eq "$CODE 平台凭证未就绪" "False" "$(jget "$OUT/det_$CODE.json" "['platform_config_ready']")"
done

echo
echo "===== 插件层 PLG E2E 结果：PASS=$PASS FAIL=$FAIL ====="
[ "$FAIL" -eq 0 ] || exit 1
