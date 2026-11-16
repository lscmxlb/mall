#!/bin/bash
# M1 财务会计验收 E2E（spec §5.2–§5.12，M1-7）
#
# 覆盖 29 组场景（登录/CSRF 仅计一次）：
#   0  预清理（M1E2E- 前缀 + 2030/2031/2032 期间，可重复执行）+ 取号序列快照
#   1  登录租户 #1 与 CSRF
#   2  菜单下发（财务报表 / 催收管理 及 6 个权限键）
#   3  生成 2030 / 2031 年度期间（12 期，幂等）
#   4  夹具（客户/供应商/商品/SKU/仓库/CNY/银行账户/银行存款科目）
#   5  采购单确认 + 全额收货 → 计提应付 113
#   6  采购发票 2031-01-10（100 + 13 = 113）→ 提交过账（借库存/进项税，贷应付）
#   7  重过账幂等（Fact 仍 1 张、分录行 3 条）
#   8  销售发票 A（2030-11-01）与 B（2031-01-15）各 113 → 过账生成应收
#   9  试算平衡表 2031（付款前）：本期借贷各 226、平衡
#  10  资产负债表 2031-01-31：资产 326 = 负债 126 + 权益 200、差异 0
#  11  利润表 2031：收入 100、费用 0、净利 100
#  12  应收账龄 2031-01-31：合计 226（d61_90 113 + d1_30 113）
#  13  应付账龄：本供应商 113（未到期；不校验含历史数据的合计）
#  14  催收级别 CRUD（新建/编辑/有批次拒删/无批次删除）
#  15  指定级别执行催收（仅 1-30 天单：1 行 113、费用 0.11、利息 0.02）
#  16  自动级别执行催收（2 行 226、费用 0.57、利息 0.06、D1/D3）+ 整批/单条催收函
#  17  收款 113 核销 A（A 已收清、账龄余 113；试算 452）；付款 113 核销应付（已付清、本供应商账龄清零、试算 452）
#  18  银行对账单 CSV 导入 + 自动匹配 2/2 + 调节表差异 0
#  19  手工凭证借贷不平衡被拒（journal_not_postable）
#  20  期末结账（含校验）：利润 100、[结转] 凭证、4103 余额 100
#  21  关闭期间过账被拒 → 重开 → 重试成功 → 重新结账（[结转] 仅 1 张）
#  22  年结 2031：关闭 11 期、[年结] 凭证、生成 2032 年度期间、试算平衡
#  23  年结后 410401 未分配利润 100
#  24  匿名访问报表/催收/发票 → 401
#  25  M1-8a 期末调汇：USD 应收按期末汇率重估（试算 / 执行 / 幂等）
#  26  M1-8b 预算控制：启用拦截预算、预算内过账、超支拒绝、执行情况
#  27  M1-8c 费用分摊：创建 / 执行生成凭证 / 重置
#  28  M1-8d 专款基金：建基金 / 付款占用 / 超额拒绝 / 冲销释放
#  29  终清理（残留核验全 0）+ 取号序列还原
#
# 用法（密码只从环境变量读取，不写入仓库）：
#   export T1_PWD=...   # 租户 #1 管理员 admin
#   bash back/docs/test/m1_accounting_e2e.sh
#
# 前置：后端运行于 127.0.0.1:8020（BASE 可覆盖）。
# 说明：脚本对租户 #1（localhost）执行；使用隔离年度 2030–2032 与 “M1E2E-” 前缀，
#       开始与结尾清理测试数据，中途失败可重跑；连续两次运行结果一致（幂等）。
#       清理与取号还原走本机 manage.py，须与后端指向同一个库（同一环境变量）。
# 兼容：macOS 自带 bash 3.2——请求体先写入变量，命令替换内不嵌套转义引号。

set -u

BASE=${BASE:-http://127.0.0.1:8020}
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
BACK_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
PY="$BACK_DIR/.venv/bin/python"
OUT=${OUT:-/tmp/m1_accounting_e2e_out}
rm -rf "$OUT" && mkdir -p "$OUT"

: "${T1_PWD:?请先 export T1_PWD（租户 #1 admin 密码）}"
T1_USER=${T1_USER:-admin}

H='Host: localhost'
J='Content-Type: application/json'
PASS=0; FAIL=0
ok(){ PASS=$((PASS+1)); echo "  [PASS] $1 = $2"; }
bad(){ FAIL=$((FAIL+1)); echo "  [FAIL] $1: 期望 $2，实际 $3"; }
ast_eq(){ if [ "$2" = "$3" ]; then ok "$1" "$3"; else bad "$1" "$2" "$3"; fi; }
ast_has(){ case "$3" in *"$2"*) ok "$1" "$3";; *) bad "$1" "包含 $2" "$3";; esac; }
jget(){ "$PY" -c "import json;d=json.load(open('$1'));print(d$2)" 2>/dev/null || true; }
jexp(){ "$PY" -c "import json;d=json.load(open('$1'));print($2)" 2>/dev/null || true; }
req(){
  local name=$1 expected=$2 file=$3; shift 3
  local code
  code=$(curl -s -o "$file" -w '%{http_code}' "$@")
  ast_eq "$name" "$expected" "$code"
}

# 菜单树断言：mcheck route /path | keys 权限键...
mcheck(){
  "$PY" - "$OUT/menu.json" "$@" <<'PYEOF' 2>/dev/null || true
import json, sys
d = json.load(open(sys.argv[1]))
def flat(ns):
    out = []
    for n in ns:
        out.append(n); out.extend(flat(n.get('children') or []))
    return out
nodes = flat(d['results'])
routes = {n['route_path'] for n in nodes}
keys = set(d['permission_keys'])
mode = sys.argv[2]
if mode == 'route':
    print('YES' if sys.argv[3] in routes else 'NO')
elif mode == 'keys':
    miss = [k for k in sys.argv[3:] if k not in keys]
    print('YES' if not miss else 'NO:missing=' + ','.join(miss))
PYEOF
}

cleanup_prefix(){
  "$PY" "$BACK_DIR/manage.py" shell -c "
from django.db.models import Q
from accounting.models import Budget, BudgetAlert, Distribution, Fact, Invoice, Journal, Period
from common_doc.models import ConversionRate
from finance.models import Bank, BankAccount, BankStatement, Dunning, DunningRun, Fund, FundUsage, Payable, Payment, Receivable
from purchase.models import PurchaseOrder
from products.models import Product, Sku
from partners.models import BusinessPartner
P = 'M1E2E-'
YEARS = (2030, 2031, 2032)
Fact.objects.filter(period__year__in=YEARS).delete()
invoices = Invoice.objects.filter(Q(partner__name__startswith=P) | Q(doc_date__year__in=YEARS))
inv_ids = list(invoices.values_list('id', flat=True))
payments = Payment.objects.filter(Q(partner__name__startswith=P) | Q(doc_date__year__in=YEARS))
pay_ids = list(payments.values_list('id', flat=True))
journals = Journal.objects.filter(period__year__in=YEARS)
jrn_ids = list(journals.values_list('id', flat=True))
Fact.objects.filter(doc_type='invoice', doc_id__in=inv_ids).delete()
Fact.objects.filter(doc_type='payment', doc_id__in=pay_ids).delete()
Fact.objects.filter(doc_type='journal', doc_id__in=jrn_ids).delete()
BankStatement.objects.filter(bank_account__code__startswith=P).delete()
ConversionRate.objects.filter(rate_date='2030-12-31').delete()
for run in DunningRun.objects.filter(lines__receivable__partner__name__startswith=P).distinct():
    run.delete()
Payment.objects.filter(pk__in=pay_ids).delete()
FundUsage.objects.filter(fund__code__startswith=P).delete()
Fund.objects.filter(code__startswith=P).delete()
BudgetAlert.objects.filter(budget__code__startswith=P).delete()
Budget.objects.filter(code__startswith=P).delete()
Distribution.objects.filter(code__startswith=P).delete()
Receivable.objects.filter(partner__name__startswith=P).delete()
Payable.objects.filter(partner__name__startswith=P).delete()
Invoice.objects.filter(pk__in=inv_ids).delete()
Journal.objects.filter(pk__in=jrn_ids).delete()
PurchaseOrder.objects.filter(partner__name__startswith=P).delete()
Sku.objects.filter(product__title__startswith=P).delete()
Product.objects.filter(title__startswith=P).delete()
BankAccount.objects.filter(code__startswith=P).delete()
Bank.objects.filter(code__startswith=P).delete()
Dunning.objects.filter(code__startswith=P).delete()
BusinessPartner.objects.filter(name__startswith=P).delete()
Period.objects.filter(year__in=YEARS).delete()
left = (
    Fact.objects.filter(period__year__in=YEARS).count(),
    Invoice.objects.filter(Q(partner__name__startswith=P) | Q(doc_date__year__in=YEARS)).count(),
    Payment.objects.filter(Q(partner__name__startswith=P) | Q(doc_date__year__in=YEARS)).count(),
    Journal.objects.filter(period__year__in=YEARS).count(),
    Receivable.objects.filter(partner__name__startswith=P).count(),
    Payable.objects.filter(partner__name__startswith=P).count(),
    PurchaseOrder.objects.filter(partner__name__startswith=P).count(),
    Product.objects.filter(title__startswith=P).count(),
    Sku.objects.filter(product__title__startswith=P).count(),
    BusinessPartner.objects.filter(name__startswith=P).count(),
    BankStatement.objects.filter(bank_account__code__startswith=P).count(),
    BankAccount.objects.filter(code__startswith=P).count(),
    Bank.objects.filter(code__startswith=P).count(),
    Dunning.objects.filter(code__startswith=P).count(),
    DunningRun.objects.filter(lines__receivable__partner__name__startswith=P).distinct().count(),
    Period.objects.filter(year__in=YEARS).count(),
    Budget.objects.filter(code__startswith=P).count(),
    Distribution.objects.filter(code__startswith=P).count(),
    Fund.objects.filter(code__startswith=P).count(),
)
print('LEFTOVER=' + '/'.join(str(n) for n in left))
" 2>&1 | grep LEFTOVER | tail -1
}

seq_capture(){
  "$PY" "$BACK_DIR/manage.py" shell -c "
import json
from core.models import NumberRule
types = ['partner', 'sku', 'purchase_order', 'payable', 'purchase_invoice', 'sales_invoice',
         'journal', 'receivable', 'payment', 'dunning_run', 'bank_statement']
print('SEQJSON=' + json.dumps({t: n for t, n in NumberRule.objects.filter(biz_type__in=types).values_list('biz_type', 'seq')}))
" 2>&1 | grep '^SEQJSON=' | sed 's/^SEQJSON=//' > "$OUT/seq_before.json"
}

seq_restore(){
  if [ ! -s "$OUT/seq_before.json" ]; then echo "SEQRESTORED=0"; return; fi
  "$PY" "$BACK_DIR/manage.py" shell -c "
import json
from core.models import NumberRule
data = json.load(open('$OUT/seq_before.json'))
for biz, seq in data.items():
    NumberRule.objects.filter(biz_type=biz).update(seq=seq)
print('SEQRESTORED=%d' % len(data))
" 2>&1 | grep SEQRESTORED | tail -1
}

echo "== 0. 预清理（隔离年度 2030–2032） =="
CLEANOUT=$(cleanup_prefix); echo "  $CLEANOUT"
seq_capture
ast_eq "取号快照" "True" "$([ -s "$OUT/seq_before.json" ] && echo True || echo False)"

echo "== 1. 登录租户 #1 与 CSRF =="
BODY=$(printf '{"username":"%s","password":"%s"}' "$T1_USER" "$T1_PWD")
req "租户登录" 200 "$OUT/login.json" -X POST "$BASE/api/auth/login/" -H "$H" -H "$J" -c "$OUT/cookie.txt" -d "$BODY"
CSRF=$(awk '$6=="csrftoken"{print $7}' "$OUT/cookie.txt")
[ -n "$CSRF" ] && ok "CSRF token 提取" "ok" || bad "CSRF token 提取" "非空" "空"
C=( -H "$H" -b "$OUT/cookie.txt" -H "$J" -H "X-CSRFToken: $CSRF" )

echo "== 2. 菜单下发与权限键 =="
req "我的菜单树" 200 "$OUT/menu.json" "${C[@]}" "$BASE/api/roles/menus/mine/"
ast_eq "菜单含财务报表" "YES" "$(mcheck route /finance/reports)"
ast_eq "菜单含催收管理" "YES" "$(mcheck route /finance/dunnings)"
ast_eq "报表/期间/催收权限键" "YES" "$(mcheck keys accounting:report:view accounting:period:close finance:dunning:view finance:dunning:manage finance:dunning:run)"

echo "== 3. 生成 2030 / 2031 年度期间 =="
req "生成 2030 期间" 201 "$OUT/p2030.json" -X POST "$BASE/api/accounting/periods/ensure-year/" "${C[@]}" -d '{"year":2030}'
ast_eq "2030 新建 12 期" 12 "$(jget "$OUT/p2030.json" "['created']")"
req "生成 2031 期间" 201 "$OUT/p2031.json" -X POST "$BASE/api/accounting/periods/ensure-year/" "${C[@]}" -d '{"year":2031}'
ast_eq "2031 新建 12 期" 12 "$(jget "$OUT/p2031.json" "['created']")"
req "2031 期间幂等" 200 "$OUT/p2031b.json" -X POST "$BASE/api/accounting/periods/ensure-year/" "${C[@]}" -d '{"year":2031}'
ast_eq "2031 重复生成 0" 0 "$(jget "$OUT/p2031b.json" "['created']")"
req "2031 期间列表" 200 "$OUT/plist2031.json" "${C[@]}" "$BASE/api/accounting/periods/?year=2031"
ast_eq "2031 期间 12 条" 12 "$(jget "$OUT/plist2031.json" "['count']")"
P2031_01=$(jexp "$OUT/plist2031.json" "[p['id'] for p in d['results'] if p['period_no']==1][0]")
echo "  2031-01 period_id=$P2031_01"

echo "== 4. 夹具 =="
STAMP=$(date +%s)
BODY=$(printf '{"type":"customer","name":"M1E2E-客户-%s","credit_days":15}' "$STAMP")
req "创建客户（账期 15 天）" 201 "$OUT/customer.json" -X POST "$BASE/api/partners/create/" "${C[@]}" -d "$BODY"
CUST=$(jget "$OUT/customer.json" "['id']")
BODY=$(printf '{"type":"supplier","name":"M1E2E-供应商-%s","credit_days":30}' "$STAMP")
req "创建供应商（账期 30 天）" 201 "$OUT/supplier.json" -X POST "$BASE/api/partners/create/" "${C[@]}" -d "$BODY"
SUP=$(jget "$OUT/supplier.json" "['id']")
BODY=$(printf '{"title":"M1E2E-商品-%s","summary":"m1 e2e","content":"<p>e2e</p>","status":"published","material_type":"raw","has_specs":false,"price":"100.00","categories":[],"tags":[]}' "$STAMP")
req "创建商品" 201 "$OUT/product.json" -X POST "$BASE/api/products/create/" "${C[@]}" -d "$BODY"
PID=$(jget "$OUT/product.json" "['id']")
SKUID=$(jget "$OUT/product.json" "['skus'][0]['id']")
req "仓库列表" 200 "$OUT/wh.json" "${C[@]}" "$BASE/api/warehouse/list/"
WHID=$(jget "$OUT/wh.json" "['results'][0]['id']")
req "币种列表" 200 "$OUT/cur.json" "${C[@]}" "$BASE/api/common/currencies/"
CNY=$(jexp "$OUT/cur.json" "[c['id'] for c in d['results'] if c['code']=='CNY'][0]")
req "科目（银行存款）" 200 "$OUT/acc.json" "${C[@]}" "$BASE/api/accounting/accounts/?search=1002"
GL_BANK=$(jexp "$OUT/acc.json" "[a['id'] for a in d['results'] if a['code']=='1002'][0]")
if [ -z "$CUST" ] || [ -z "$SUP" ] || [ -z "$SKUID" ] || [ -z "$WHID" ] || [ -z "$CNY" ] || [ -z "$GL_BANK" ]; then
  bad "夹具 id 齐全" "customer/supplier/sku/warehouse/cny/gl" "CUST=$CUST SUP=$SUP SKU=$SKUID WH=$WHID CNY=$CNY GL=$GL_BANK"
else
  ok "夹具就绪" "CUST=$CUST SUP=$SUP SKU=$SKUID WH=$WHID CNY=$CNY GL=$GL_BANK"
fi
BODY=$(printf '{"code":"M1E2E-BNK","name":"M1E2E-银行"}')
req "创建银行" 201 "$OUT/bank.json" -X POST "$BASE/api/finance/banks/" "${C[@]}" -d "$BODY"
BANK=$(jget "$OUT/bank.json" "['id']")
BODY=$(printf '{"code":"M1E2E-ACC","name":"M1E2E-基本户","bank":%s,"account_no":"6222000000000001","currency":%s,"gl_account":%s,"opening_balance":"0"}' "$BANK" "$CNY" "$GL_BANK")
req "创建银行账户" 201 "$OUT/bankacc.json" -X POST "$BASE/api/finance/bank-accounts/" "${C[@]}" -d "$BODY"
BANKACC=$(jget "$OUT/bankacc.json" "['id']")
ast_eq "账户记账科目" "1002" "$(jget "$OUT/bankacc.json" "['gl_account_code']")"

echo "== 5. 采购收货（2031-01-05，计提应付 113） =="
BODY=$(printf '{"partner_id":%s,"warehouse_id":%s,"order_date":"2031-01-05","note":"M1E2E","items":[{"sku_id":%s,"quantity":113,"unit_price":"1.00"}]}' "$SUP" "$WHID" "$SKUID")
req "创建采购单" 201 "$OUT/po.json" -X POST "$BASE/api/purchase/orders/create/" "${C[@]}" -d "$BODY"
POID=$(jget "$OUT/po.json" "['id']")
ITEM=$(jget "$OUT/po.json" "['items'][0]['id']")
ast_eq "采购金额 113" "113.00" "$(jget "$OUT/po.json" "['total_amount']")"
req "确认采购单" 200 "$OUT/poc.json" -X PUT "$BASE/api/purchase/orders/$POID/confirm/" "${C[@]}"
BODY=$(printf '{"items":[{"item_id":%s,"quantity":113}]}' "$ITEM")
req "全额收货" 200 "$OUT/por.json" -X POST "$BASE/api/purchase/orders/$POID/receive/" "${C[@]}" -d "$BODY"
ast_eq "采购单已收货" "received" "$(jget "$OUT/por.json" "['status']")"
req "商品库存 113" 200 "$OUT/pd.json" "${C[@]}" "$BASE/api/products/$PID/"
ast_eq "库存数量 113" "113" "$(jget "$OUT/pd.json" "['stock']")"
req "应付列表" 200 "$OUT/pl.json" "${C[@]}" "$BASE/api/finance/payables/?partner_id=$SUP"
ast_eq "应付 113" "113.00" "$(jget "$OUT/pl.json" "['results'][0]['amount']")"
ast_eq "应付到期日" "2031-02-04" "$(jget "$OUT/pl.json" "['results'][0]['due_date']")"
PAYABLE=$(jget "$OUT/pl.json" "['results'][0]['id']")

echo "== 6. 采购发票过账（100 + 进项 13 = 113） =="
BODY=$(printf '{"direction":"purchase","doc_date":"2031-01-10","partner":%s,"currency":%s,"conversion_rate":"1","description":"M1E2E-PI","lines":[{"product":%s,"sku":%s,"quantity":"1","unit_price":"100.00","tax_rate":"0.13"}]}' "$SUP" "$CNY" "$PID" "$SKUID")
req "创建采购发票" 201 "$OUT/pi.json" -X POST "$BASE/api/accounting/invoices/create/" "${C[@]}" -d "$BODY"
PI=$(jget "$OUT/pi.json" "['id']")
ast_eq "采购发票合计 113" "113.00" "$(jget "$OUT/pi.json" "['total_amount']")"
req "采购发票提交过账" 200 "$OUT/pi_done.json" -X POST "$BASE/api/accounting/invoices/$PI/action/" "${C[@]}" -d '{"action":"complete"}'
ast_eq "采购发票已完成" "CO" "$(jget "$OUT/pi_done.json" "['doc_status']")"
ast_eq "采购发票已过账" "Y" "$(jget "$OUT/pi_done.json" "['posted']")"

echo "== 7. 重过账幂等 =="
req "采购发票重过账" 200 "$OUT/pi_repost.json" -X POST "$BASE/api/accounting/invoices/$PI/repost/" "${C[@]}"
FACTCHK=$("$PY" "$BACK_DIR/manage.py" shell -c "
from accounting.models import Fact
f = Fact.objects.filter(doc_type='invoice', doc_id=$PI, kind='original')
print('FACT=%d/LINES=%d' % (f.count(), sum(x.lines.count() for x in f)))
" 2>&1 | grep '^FACT=' | tail -1)
ast_eq "分录 1 张 3 行" "FACT=1/LINES=3" "$FACTCHK"

echo "== 8. 销售发票 A / B 与应收 =="
BODY=$(printf '{"direction":"sales","doc_date":"2030-11-01","partner":%s,"currency":%s,"conversion_rate":"1","description":"M1E2E-SI-A","lines":[{"product":%s,"sku":%s,"quantity":"1","unit_price":"100.00","tax_rate":"0.13"}]}' "$CUST" "$CNY" "$PID" "$SKUID")
req "创建销售发票 A" 201 "$OUT/sia.json" -X POST "$BASE/api/accounting/invoices/create/" "${C[@]}" -d "$BODY"
SIA=$(jget "$OUT/sia.json" "['id']")
req "销售发票 A 过账" 200 "$OUT/sia_done.json" -X POST "$BASE/api/accounting/invoices/$SIA/action/" "${C[@]}" -d '{"action":"complete"}'
ast_eq "A 已过账" "Y" "$(jget "$OUT/sia_done.json" "['posted']")"
BODY=$(printf '{"direction":"sales","doc_date":"2031-01-15","partner":%s,"currency":%s,"conversion_rate":"1","description":"M1E2E-SI-B","lines":[{"product":%s,"sku":%s,"quantity":"1","unit_price":"100.00","tax_rate":"0.13"}]}' "$CUST" "$CNY" "$PID" "$SKUID")
req "创建销售发票 B" 201 "$OUT/sib.json" -X POST "$BASE/api/accounting/invoices/create/" "${C[@]}" -d "$BODY"
SIB=$(jget "$OUT/sib.json" "['id']")
req "销售发票 B 过账" 200 "$OUT/sib_done.json" -X POST "$BASE/api/accounting/invoices/$SIB/action/" "${C[@]}" -d '{"action":"complete"}'
ast_eq "B 已过账" "Y" "$(jget "$OUT/sib_done.json" "['posted']")"
SIA_NO=$(jget "$OUT/sia_done.json" "['doc_no']")
SIB_NO=$(jget "$OUT/sib_done.json" "['doc_no']")
req "应收列表" 200 "$OUT/arl.json" "${C[@]}" "$BASE/api/finance/receivables/?partner_id=$CUST"
ast_eq "应收 2 单" 2 "$(jget "$OUT/arl.json" "['count']")"
AR_A=$(jexp "$OUT/arl.json" "[r['id'] for r in d['results'] if r['invoice_no']=='$SIA_NO'][0]")
AR_B=$(jexp "$OUT/arl.json" "[r['id'] for r in d['results'] if r['invoice_no']=='$SIB_NO'][0]")
ast_eq "A 到期日" "2030-11-16" "$(jexp "$OUT/arl.json" "[r['due_date'] for r in d['results'] if r['id']==$AR_A][0]")"
ast_eq "B 到期日" "2031-01-30" "$(jexp "$OUT/arl.json" "[r['due_date'] for r in d['results'] if r['id']==$AR_B][0]")"

echo "== 9. 试算平衡表 2031 =="
req "试算平衡 2031" 200 "$OUT/trial.json" "${C[@]}" "$BASE/api/accounting/reports/trial-balance/?year=2031"
ast_eq "2031 本期借方" "226.00" "$(jget "$OUT/trial.json" "['totals']['period_debit']")"
ast_eq "2031 本期贷方" "226.00" "$(jget "$OUT/trial.json" "['totals']['period_credit']")"
ast_eq "2031 试算平衡" True "$(jget "$OUT/trial.json" "['balanced']")"

echo "== 10. 资产负债表 2031-01-31 =="
req "资产负债表" 200 "$OUT/sheet.json" "${C[@]}" "$BASE/api/accounting/reports/balance-sheet/?as_of=2031-01-31"
ast_eq "资产合计 326" "326.00" "$(jget "$OUT/sheet.json" "['totals']['assets']")"
ast_eq "负债合计 126" "126.00" "$(jget "$OUT/sheet.json" "['totals']['liabilities']")"
ast_eq "权益合计 200" "200.00" "$(jget "$OUT/sheet.json" "['totals']['equity']")"
ast_eq "会计恒等式差异 0" "0.00" "$(jget "$OUT/sheet.json" "['difference']")"
ast_eq "资产负债表平衡" True "$(jget "$OUT/sheet.json" "['balanced']")"

echo "== 11. 利润表 2031 =="
req "利润表 2031" 200 "$OUT/income.json" "${C[@]}" "$BASE/api/accounting/reports/income-statement/?year=2031"
ast_eq "收入 100" "100.00" "$(jget "$OUT/income.json" "['totals']['revenue']")"
ast_eq "费用 0" "0.00" "$(jget "$OUT/income.json" "['totals']['expense']")"
ast_eq "净利 100" "100.00" "$(jget "$OUT/income.json" "['totals']['net_profit']")"

echo "== 12. 应收账龄 2031-01-31 =="
req "应收账龄" 200 "$OUT/ag_ar.json" "${C[@]}" "$BASE/api/finance/reports/aging/?direction=receivable&as_of=2031-01-31"
ast_eq "应收未结 226" "226.00" "$(jget "$OUT/ag_ar.json" "['total']")"
ast_eq "应收 2 单" 2 "$(jget "$OUT/ag_ar.json" "['count']")"
ast_eq "61-90 天 113" "113.00" "$(jexp "$OUT/ag_ar.json" "[b['amount'] for b in d['buckets'] if b['key']=='d61_90'][0]")"
ast_eq "1-30 天 113" "113.00" "$(jexp "$OUT/ag_ar.json" "[b['amount'] for b in d['buckets'] if b['key']=='d1_30'][0]")"

echo "== 13. 应付账龄 2031-01-31 =="
req "应付账龄" 200 "$OUT/ag_ap.json" "${C[@]}" "$BASE/api/finance/reports/aging/?direction=payable&as_of=2031-01-31"
ast_eq "本供应商应付 113" "113.00" "$(jexp "$OUT/ag_ap.json" "next((p['total'] for p in d['partners'] if p['partner_id']==$SUP),'NA')")"
ast_eq "本供应商未到期 113" "113.00" "$(jexp "$OUT/ag_ap.json" "next((p['not_due'] for p in d['partners'] if p['partner_id']==$SUP),'NA')")"

echo "== 14. 催收级别 CRUD =="
BODY='{"code":"M1E2E-X","name":"E2E 临时级别","level":9,"days_from":1,"days_to":30,"fee_percent":"0.10","interest_percent":"0.02","is_active":true}'
req "新建级别 X" 201 "$OUT/dx.json" -X POST "$BASE/api/finance/dunnings/create/" "${C[@]}" -d "$BODY"
DX=$(jget "$OUT/dx.json" "['id']")
BODY='{"name":"E2E 临时级别-改","is_active":false}'
req "编辑级别 X（停用）" 200 "$OUT/dx2.json" -X PATCH "$BASE/api/finance/dunnings/$DX/" "${C[@]}" -d "$BODY"
ast_eq "级别 X 已停用" False "$(jget "$OUT/dx2.json" "['is_active']")"
BODY='{"code":"M1E2E-Y","name":"E2E 可删级别","level":8,"days_from":1,"days_to":30,"fee_percent":"0","interest_percent":"0","is_active":true}'
req "新建级别 Y" 201 "$OUT/dy.json" -X POST "$BASE/api/finance/dunnings/create/" "${C[@]}" -d "$BODY"
DY=$(jget "$OUT/dy.json" "['id']")
req "删除未用级别 Y" 204 "$OUT/dy_del.json" -X DELETE "$BASE/api/finance/dunnings/$DY/" "${C[@]}"

echo "== 15. 指定级别执行催收（1-30 天） =="
BODY=$(printf '{"as_of_date":"2031-01-31","dunning":%s,"note":"M1E2E-X"}' "$DX")
req "指定级别催收" 201 "$OUT/runx.json" -X POST "$BASE/api/finance/dunning-runs/" "${C[@]}" -d "$BODY"
RUNX=$(jget "$OUT/runx.json" "['id']")
ast_eq "X 批次 1 单" 1 "$(jget "$OUT/runx.json" "['line_count']")"
ast_eq "X 催收金额 113" "113.00" "$(jget "$OUT/runx.json" "['total_amount']")"
ast_eq "X 费用 0.11" "0.11" "$(jget "$OUT/runx.json" "['total_fee']")"
ast_eq "X 利息 0.02" "0.02" "$(jget "$OUT/runx.json" "['total_interest']")"
req "X 批次详情" 200 "$OUT/runx_detail.json" "${C[@]}" "$BASE/api/finance/dunning-runs/$RUNX/"
ast_eq "X 级别 9" 9 "$(jexp "$OUT/runx_detail.json" "d['lines'][0]['level']")"

echo "== 16. 自动级别执行催收 + 催收函 =="
req "自动级别催收" 201 "$OUT/runauto.json" -X POST "$BASE/api/finance/dunning-runs/" "${C[@]}" -d '{"as_of_date":"2031-01-31","note":"M1E2E-auto"}'
RUNA=$(jget "$OUT/runauto.json" "['id']")
ast_eq "自动批次 2 单" 2 "$(jget "$OUT/runauto.json" "['line_count']")"
ast_eq "自动催收金额 226" "226.00" "$(jget "$OUT/runauto.json" "['total_amount']")"
ast_eq "自动费用 0.57" "0.57" "$(jget "$OUT/runauto.json" "['total_fee']")"
ast_eq "自动利息 0.06" "0.06" "$(jget "$OUT/runauto.json" "['total_interest']")"
ast_has "批次号 DR 前缀" "DR" "$(jget "$OUT/runauto.json" "['doc_no']")"
req "自动批次详情" 200 "$OUT/runauto_detail.json" "${C[@]}" "$BASE/api/finance/dunning-runs/$RUNA/"
ast_eq "级别 D1/D3" "[1, 3]" "$(jexp "$OUT/runauto_detail.json" "sorted([l['level'] for l in d['lines']])")"
LINE1=$(jexp "$OUT/runauto_detail.json" "d['lines'][0]['id']")
req "整批催收函" 200 "$OUT/letter.json" "${C[@]}" "$BASE/api/finance/dunning-runs/$RUNA/letter/"
ast_has "催收函含批次号" "催收批次" "$(cat "$OUT/letter.json")"
req "单条催收函" 200 "$OUT/letter1.json" "${C[@]}" "$BASE/api/finance/dunning-runs/$RUNA/letter/?line=$LINE1"
ast_has "单条函含应收单号" "应收单号" "$(cat "$OUT/letter1.json")"
req "有批次级别拒删" 400 "$OUT/dx_del.json" -X DELETE "$BASE/api/finance/dunnings/$DX/" "${C[@]}"

echo "== 17. 收付款核销（收 A 113 / 付 113） =="
BODY=$(printf '{"direction":"receive","partner":%s,"amount":"113.00","method":"bank","bank_account":%s,"doc_date":"2031-01-31","reference":"M1E2E-RCV","allocations":[{"receivable":%s,"amount":"113.00"}]}' "$CUST" "$BANKACC" "$AR_A")
req "登记收款并核销 A" 201 "$OUT/recv.json" -X POST "$BASE/api/finance/payments/" "${C[@]}" -d "$BODY"
RECV=$(jget "$OUT/recv.json" "['id']")
ast_eq "收款已完成" "CO" "$(jget "$OUT/recv.json" "['doc_status']")"
ast_eq "收款已过账" "Y" "$(jget "$OUT/recv.json" "['posted']")"
ast_eq "收款核销 113" "113.00" "$(jget "$OUT/recv.json" "['allocated_amount']")"
req "应收 A 详情" 200 "$OUT/ar_a.json" "${C[@]}" "$BASE/api/finance/receivables/$AR_A/"
ast_eq "A 已收清" "paid" "$(jget "$OUT/ar_a.json" "['status']")"
ast_eq "A 未收 0" "0.00" "$(jget "$OUT/ar_a.json" "['outstanding']")"
BODY=$(printf '{"direction":"pay","partner":%s,"amount":"113.00","method":"bank","bank_account":%s,"doc_date":"2031-01-31","reference":"M1E2E-PAY","allocations":[{"payable":%s,"amount":"113.00"}]}' "$SUP" "$BANKACC" "$PAYABLE")
req "登记付款并核销应付" 201 "$OUT/pay.json" -X POST "$BASE/api/finance/payments/" "${C[@]}" -d "$BODY"
ast_eq "付款已过账" "Y" "$(jget "$OUT/pay.json" "['posted']")"
req "应付详情" 200 "$OUT/payable.json" "${C[@]}" "$BASE/api/finance/payables/$PAYABLE/"
ast_eq "应付已付清" "paid" "$(jget "$OUT/payable.json" "['status']")"
req "收款后应收账龄" 200 "$OUT/ag_ar2.json" "${C[@]}" "$BASE/api/finance/reports/aging/?direction=receivable&as_of=2031-01-31"
ast_eq "收款后应收 113" "113.00" "$(jget "$OUT/ag_ar2.json" "['total']")"
req "付款后应付账龄" 200 "$OUT/ag_ap2.json" "${C[@]}" "$BASE/api/finance/reports/aging/?direction=payable&as_of=2031-01-31"
ast_eq "付款后本供应商应付清零" "NA" "$(jexp "$OUT/ag_ap2.json" "next((p['total'] for p in d['partners'] if p['partner_id']==$SUP),'NA')")"
req "付款后试算 2031" 200 "$OUT/trial2.json" "${C[@]}" "$BASE/api/accounting/reports/trial-balance/?year=2031"
ast_eq "付款后本期借方 452" "452.00" "$(jget "$OUT/trial2.json" "['totals']['period_debit']")"
ast_eq "付款后本期贷方 452" "452.00" "$(jget "$OUT/trial2.json" "['totals']['period_credit']")"

echo "== 18. 银行对账单导入 + 自动匹配 =="
BODY=$("$PY" -c "import json;print(json.dumps({'bank_account':$BANKACC,'statement_date':'2031-01-31','begin_balance':'0','end_balance':'0','csv_text':'日期,摘要,流水号,收入,支出\n2031-01-31,客户回款,M1E2E-RCV,113.00,\n2031-01-31,供应商付款,M1E2E-PAY,,113.00'}))")
req "CSV 导入对账单" 201 "$OUT/bs.json" -X POST "$BASE/api/finance/bank-statements/" "${C[@]}" -d "$BODY"
BS=$(jget "$OUT/bs.json" "['id']")
ast_eq "对账单 2 行" 2 "$(jget "$OUT/bs.json" "['line_count']")"
ast_eq "导入后未匹配 2" 2 "$(jget "$OUT/bs.json" "['unmatched_count']")"
req "自动匹配" 200 "$OUT/bsm.json" -X POST "$BASE/api/finance/bank-statements/$BS/auto-match/" "${C[@]}" -d '{"window_days":7}'
ast_eq "匹配 2 条" 2 "$(jget "$OUT/bsm.json" "['matched']")"
ast_eq "剩余未匹配 0" 0 "$(jget "$OUT/bsm.json" "['unmatched']")"
ast_eq "对账单已核对" "reconciled" "$(jget "$OUT/bsm.json" "['status']")"
ast_eq "调节表差异 0" "0.0" "$(jget "$OUT/bsm.json" "['statement']['reconciliation']['difference']")"
ast_eq "调节表账面 0" "0.0" "$(jget "$OUT/bsm.json" "['statement']['reconciliation']['book_balance']")"
ast_eq "调节表匹配 2" 2 "$(jget "$OUT/bsm.json" "['statement']['reconciliation']['matched_count']")"

echo "== 19. 手工凭证借贷不平衡被拒 =="
BODY=$(printf '{"doc_date":"2031-01-25","description":"M1E2E-不平","lines":[{"account":%s,"debit":"100.00"},{"account":%s,"credit":"90.00"}]}' "$GL_BANK" "$GL_BANK")
req "创建不平凭证" 201 "$OUT/jbad.json" -X POST "$BASE/api/accounting/journals/create/" "${C[@]}" -d "$BODY"
JBAD=$(jget "$OUT/jbad.json" "['id']")
req "过账不平凭证→400" 400 "$OUT/jbad_done.json" -X POST "$BASE/api/accounting/journals/$JBAD/action/" "${C[@]}" -d '{"action":"complete"}'
ast_eq "错误码 journal_not_postable" "journal_not_postable" "$(jget "$OUT/jbad_done.json" "['code']")"
req "删除草稿凭证" 204 "$OUT/jbad_del.json" -X DELETE "$BASE/api/accounting/journals/$JBAD/" "${C[@]}"

echo "== 20. 期末结账（含校验） =="
req "2031-01 结账" 200 "$OUT/close.json" -X POST "$BASE/api/accounting/periods/$P2031_01/closing/" "${C[@]}"
ast_eq "结账期间" "2031-01" "$(jget "$OUT/close.json" "['period']")"
ast_eq "结转利润 100" "100.00" "$(jget "$OUT/close.json" "['profit']")"
ast_eq "期间已关闭" "closed" "$(jget "$OUT/close.json" "['status']")"
ast_has "[结转] 凭证 GL" "GL" "$(jget "$OUT/close.json" "['journal_no']")"
req "4103 科目" 200 "$OUT/acc4103.json" "${C[@]}" "$BASE/api/accounting/accounts/?search=4103"
A4103=$(jexp "$OUT/acc4103.json" "[a['id'] for a in d['results'] if a['code']=='4103'][0]")
req "4103 余额" 200 "$OUT/led4103.json" "${C[@]}" "$BASE/api/accounting/ledger/summary/?account=$A4103&date_from=2031-01-01&date_to=2031-01-31"
ast_eq "本年利润贷方余额 100" "100.00" "$(jexp "$OUT/led4103.json" "d['results'][0]['closing']")"

echo "== 21. 关闭期间过账被拒 → 重开 → 重试 → 重新结账 =="
BODY=$(printf '{"doc_date":"2031-01-20","description":"M1E2E-重试","lines":[{"account":%s,"debit":"10.00"},{"account":%s,"credit":"10.00"}]}' "$GL_BANK" "$GL_BANK")
req "创建平衡凭证" 201 "$OUT/jretry.json" -X POST "$BASE/api/accounting/journals/create/" "${C[@]}" -d "$BODY"
JRETRY=$(jget "$OUT/jretry.json" "['id']")
req "关期过账→400" 400 "$OUT/jretry_bad.json" -X POST "$BASE/api/accounting/journals/$JRETRY/action/" "${C[@]}" -d '{"action":"complete"}'
ast_eq "关期错误码" "journal_not_postable" "$(jget "$OUT/jretry_bad.json" "['code']")"
req "重开 2031-01" 200 "$OUT/reopen.json" -X POST "$BASE/api/accounting/periods/$P2031_01/action/" "${C[@]}" -d '{"action":"reopen"}'
ast_eq "期间已重开" "open" "$(jget "$OUT/reopen.json" "['status']")"
req "重试过账成功" 200 "$OUT/jretry_ok.json" -X POST "$BASE/api/accounting/journals/$JRETRY/action/" "${C[@]}" -d '{"action":"complete"}'
ast_eq "重试已过账" "Y" "$(jget "$OUT/jretry_ok.json" "['posted']")"
req "重新结账" 200 "$OUT/reclose.json" -X POST "$BASE/api/accounting/periods/$P2031_01/closing/" "${C[@]}"
CLCHK=$("$PY" "$BACK_DIR/manage.py" shell -c "
from accounting.models import Journal
print('CLOSING=%d' % Journal.objects.filter(period__year=2031, period__period_no=1, description__startswith='[结转]').count())
" 2>&1 | grep '^CLOSING=' | tail -1)
ast_eq "[结转] 仅 1 张" "CLOSING=1" "$CLCHK"

echo "== 22. 年结 2031 =="
req "年结 2031" 200 "$OUT/yearend.json" -X POST "$BASE/api/accounting/year-end/" "${C[@]}" -d '{"year":2031}'
ast_eq "年结关闭 11 期" 11 "$(jexp "$OUT/yearend.json" "len(d['closed'])")"
ast_eq "年结试算平衡" True "$(jget "$OUT/yearend.json" "['balanced']")"
ast_has "[年结] 凭证 GL" "GL" "$(jget "$OUT/yearend.json" "['year_end_journal_no']")"
ast_eq "生成 2032 期间 12" 12 "$(jget "$OUT/yearend.json" "['next_year_periods']")"
req "2032 期间列表" 200 "$OUT/plist2032.json" "${C[@]}" "$BASE/api/accounting/periods/?year=2032"
ast_eq "2032 期间 12 条" 12 "$(jget "$OUT/plist2032.json" "['count']")"
req "2031 全年试算" 200 "$OUT/trial2.json" "${C[@]}" "$BASE/api/accounting/reports/trial-balance/?year=2031"
ast_eq "年结后试算平衡" True "$(jget "$OUT/trial2.json" "['balanced']")"

echo "== 23. 年结后未分配利润 =="
req "410401 科目" 200 "$OUT/acc410401.json" "${C[@]}" "$BASE/api/accounting/accounts/?search=410401"
A410401=$(jexp "$OUT/acc410401.json" "[a['id'] for a in d['results'] if a['code']=='410401'][0]")
req "410401 余额" 200 "$OUT/led410401.json" "${C[@]}" "$BASE/api/accounting/ledger/summary/?account=$A410401&date_to=2031-12-31"
ast_eq "未分配利润贷方 100" "100.00" "$(jexp "$OUT/led410401.json" "d['results'][0]['closing']")"

echo "== 24. 匿名访问 401 =="
req "匿名报表" 401 "$OUT/anon1.json" "$BASE/api/accounting/reports/trial-balance/?year=2031" -H "$H"
req "匿名催收" 401 "$OUT/anon2.json" "$BASE/api/finance/dunnings/" -H "$H"
req "匿名发票" 401 "$OUT/anon3.json" "$BASE/api/accounting/invoices/" -H "$H"

echo "== 25. M1-8a 期末调汇（USD 应收 + 期末汇率） =="
USD=$(jexp "$OUT/cur.json" "[c['id'] for c in d['results'] if c['code']=='USD'][0]")
BODY=$(printf '{"from_currency":%s,"to_currency":%s,"rate_date":"2030-12-31","rate_type":"spot","multiply":"7.00000000","divide":"1.00000000"}' "$USD" "$CNY")
req "期末汇率 USD→CNY 7.0" 201 "$OUT/rate2030.json" -X POST "$BASE/api/common/conversion-rates/create/" "${C[@]}" -d "$BODY"
BODY=$(printf '{"direction":"sales","doc_date":"2030-12-01","partner":%s,"currency":%s,"conversion_rate":"7.1","description":"M1E2E-SI-USD","lines":[{"product":%s,"sku":%s,"quantity":"1","unit_price":"100.00","tax_rate":"0.13"}]}' "$CUST" "$USD" "$PID" "$SKUID")
req "创建 USD 销售发票" 201 "$OUT/siusd.json" -X POST "$BASE/api/accounting/invoices/create/" "${C[@]}" -d "$BODY"
SIUSD=$(jget "$OUT/siusd.json" "['id']")
req "USD 发票过账" 200 "$OUT/siusd_done.json" -X POST "$BASE/api/accounting/invoices/$SIUSD/action/" "${C[@]}" -d '{"action":"complete"}'
req "2030 期间列表" 200 "$OUT/plist2030.json" "${C[@]}" "$BASE/api/accounting/periods/?year=2030"
P2030_12=$(jexp "$OUT/plist2030.json" "[p['id'] for p in d['results'] if p['period_no']==12][0]")
req "调汇试算" 200 "$OUT/fx_dry.json" -X POST "$BASE/api/accounting/periods/$P2030_12/fx-revaluation/" "${C[@]}" -d '{"dry_run":true}'
ast_eq "试算调汇损失 11.30" "11.30" "$(jget "$OUT/fx_dry.json" "['loss']")"
ast_eq "试算调整 1 笔" 1 "$(jexp "$OUT/fx_dry.json" "len(d['adjusted'])")"
ast_eq "试算不落凭证" None "$(jget "$OUT/fx_dry.json" "['journal_id']")"
req "执行调汇" 200 "$OUT/fx_apply.json" -X POST "$BASE/api/accounting/periods/$P2030_12/fx-revaluation/" "${C[@]}" -d '{"dry_run":false}'
ast_eq "调汇损失 11.30" "11.30" "$(jget "$OUT/fx_apply.json" "['loss']")"
ast_has "调汇凭证已生成" "GL" "$(jget "$OUT/fx_apply.json" "['journal_no']")"
req "调汇重算幂等" 200 "$OUT/fx_again.json" -X POST "$BASE/api/accounting/periods/$P2030_12/fx-revaluation/" "${C[@]}" -d '{"dry_run":false}'
FXCHK=$("$PY" "$BACK_DIR/manage.py" shell -c "
from accounting.models import Journal
print('FXJ=%d' % Journal.objects.filter(period__year=2030, description__startswith='[调汇]').count())
" 2>&1 | grep '^FXJ=' | tail -1)
ast_eq "[调汇] 仅 1 张" "FXJ=1" "$FXCHK"

echo "== 26. M1-8b 预算与预算控制 =="
req "科目 6602" 200 "$OUT/acc6602.json" "${C[@]}" "$BASE/api/accounting/accounts/?search=6602"
A6602=$(jexp "$OUT/acc6602.json" "[a['id'] for a in d['results'] if a['code']=='6602'][0]")
BODY=$(printf '{"code":"M1E2E-BUD","name":"M1E2E-管理费用预算","year":2030,"control_mode":"block","lines":[{"account":%s,"period_no":0,"amount":"100.00"}]}' "$A6602")
req "创建预算" 201 "$OUT/budget.json" -X POST "$BASE/api/accounting/budgets/create/" "${C[@]}" -d "$BODY"
BUD=$(jget "$OUT/budget.json" "['id']")
req "启用预算" 200 "$OUT/budget_on.json" -X POST "$BASE/api/accounting/budgets/$BUD/action/" "${C[@]}" -d '{"action":"activate"}'
ast_eq "预算启用" "active" "$(jget "$OUT/budget_on.json" "['status']")"
BODY=$(printf '{"doc_date":"2030-06-15","description":"M1E2E-预算内","lines":[{"account":%s,"debit":"100.00"},{"account":%s,"credit":"100.00"}]}' "$A6602" "$GL_BANK")
req "创建预算内凭证" 201 "$OUT/bj1.json" -X POST "$BASE/api/accounting/journals/create/" "${C[@]}" -d "$BODY"
BJ1=$(jget "$OUT/bj1.json" "['id']")
req "预算内过账" 200 "$OUT/bj1_done.json" -X POST "$BASE/api/accounting/journals/$BJ1/action/" "${C[@]}" -d '{"action":"complete"}'
BODY=$(printf '{"doc_date":"2030-06-16","description":"M1E2E-预算超支","lines":[{"account":%s,"debit":"1.00"},{"account":%s,"credit":"1.00"}]}' "$A6602" "$GL_BANK")
req "创建超支凭证" 201 "$OUT/bj2.json" -X POST "$BASE/api/accounting/journals/create/" "${C[@]}" -d "$BODY"
BJ2=$(jget "$OUT/bj2.json" "['id']")
req "超支过账→400" 400 "$OUT/bj2_bad.json" -X POST "$BASE/api/accounting/journals/$BJ2/action/" "${C[@]}" -d '{"action":"complete"}'
ast_has "拦截提示" "预算超支" "$(cat "$OUT/bj2_bad.json")"
req "删除超支草稿" 204 "$OUT/bj2_del.json" -X DELETE "$BASE/api/accounting/journals/$BJ2/" "${C[@]}"
req "预算执行情况" 200 "$OUT/bexec.json" "${C[@]}" "$BASE/api/accounting/budgets/$BUD/execution/"
ast_eq "预算合计 100" "100.00" "$(jget "$OUT/bexec.json" "['totals']['budget']")"
ast_eq "实际发生 100" "100.00" "$(jget "$OUT/bexec.json" "['totals']['actual']")"
ast_eq "可用余额 0" "0.00" "$(jget "$OUT/bexec.json" "['totals']['available']")"

echo "== 27. M1-8c 费用分摊 =="
req "科目 6603" 200 "$OUT/acc6603.json" "${C[@]}" "$BASE/api/accounting/accounts/?search=6603"
A6603=$(jexp "$OUT/acc6603.json" "[a['id'] for a in d['results'] if a['code']=='6603'][0]")
BODY=$(printf '{"code":"M1E2E-DIST","name":"M1E2E-分摊","doc_date":"2030-06-30","source_account":%s,"total_amount":"100.00","description":"M1E2E-分摊测试","lines":[{"account":%s,"percentage":"100"}]}' "$A6602" "$A6603")
req "创建分摊单" 201 "$OUT/dist.json" -X POST "$BASE/api/accounting/distributions/create/" "${C[@]}" -d "$BODY"
DIST=$(jget "$OUT/dist.json" "['id']")
req "执行分摊" 200 "$OUT/dist_run.json" -X POST "$BASE/api/accounting/distributions/$DIST/action/" "${C[@]}" -d '{"action":"execute"}'
ast_eq "分摊已执行" "executed" "$(jget "$OUT/dist_run.json" "['status']")"
ast_has "分摊凭证已生成" "GL" "$(jget "$OUT/dist_run.json" "['journal_no']")"
req "重置分摊" 200 "$OUT/dist_reset.json" -X POST "$BASE/api/accounting/distributions/$DIST/action/" "${C[@]}" -d '{"action":"reset"}'
ast_eq "分摊已重置" "draft" "$(jget "$OUT/dist_reset.json" "['status']")"

echo "== 28. M1-8d 专款基金 =="
BODY=$(printf '{"code":"M1E2E-FUND","name":"M1E2E-专项基金","purpose":"e2e","total_amount":"1000.00","currency":%s}' "$CNY")
req "创建基金" 201 "$OUT/fund.json" -X POST "$BASE/api/finance/funds/" "${C[@]}" -d "$BODY"
FUND=$(jget "$OUT/fund.json" "['id']")
BODY=$(printf '{"direction":"pay","partner":%s,"amount":"300.00","method":"bank","fund":%s,"doc_date":"2030-06-10","note":"M1E2E-基金付款"}' "$SUP" "$FUND")
req "基金付款 300" 201 "$OUT/fpay.json" -X POST "$BASE/api/finance/payments/" "${C[@]}" -d "$BODY"
FPAY=$(jget "$OUT/fpay.json" "['id']")
req "基金占用流水" 200 "$OUT/fusages.json" "${C[@]}" "$BASE/api/finance/funds/$FUND/usages/"
ast_eq "占用 1 笔 300" "300.00" "$(jexp "$OUT/fusages.json" "d['results'][0]['amount']")"
req "基金余额" 200 "$OUT/fund2.json" "${C[@]}" "$BASE/api/finance/funds/$FUND/"
ast_eq "已用 300" "300.00" "$(jget "$OUT/fund2.json" "['used_amount']")"
ast_eq "余额 700" "700.00" "$(jget "$OUT/fund2.json" "['remaining']")"
BODY=$(printf '{"direction":"pay","partner":%s,"amount":"800.00","method":"bank","fund":%s,"doc_date":"2030-06-11"}' "$SUP" "$FUND")
req "超基金余额→400" 400 "$OUT/fpay_bad.json" -X POST "$BASE/api/finance/payments/" "${C[@]}" -d "$BODY"
ast_has "基金超额提示" "超出额度" "$(cat "$OUT/fpay_bad.json")"
req "冲销基金付款" 200 "$OUT/fpay_rev.json" -X POST "$BASE/api/finance/payments/$FPAY/reverse/" "${C[@]}"
req "基金余额释放" 200 "$OUT/fund3.json" "${C[@]}" "$BASE/api/finance/funds/$FUND/"
ast_eq "已用回退 0" "0.00" "$(jget "$OUT/fund3.json" "['used_amount']")"
ast_eq "余额恢复 1000" "1000.00" "$(jget "$OUT/fund3.json" "['remaining']")"

echo "== 29. 终清理（残留核验 + 取号还原） =="
CLEANOUT=$(cleanup_prefix); echo "  $CLEANOUT"
ast_eq "残留清零" "LEFTOVER=0/0/0/0/0/0/0/0/0/0/0/0/0/0/0/0/0/0/0" "$CLEANOUT"
SEQOUT=$(seq_restore); echo "  $SEQOUT"
ast_eq "取号序列还原 11 项" "SEQRESTORED=11" "$SEQOUT"

echo
echo "========================================"
echo "M1 财务会计 E2E 结果：PASS=$PASS FAIL=$FAIL"
echo "========================================"
[ "$FAIL" -eq 0 ] && exit 0 || exit 1
