#!/usr/bin/env bash
# 后端接口冒烟：遍历 admin 前端实际调用的 GET 端点，记录 HTTP 状态与数据量
# 用法：BASE=https://dev-mall.top66.net SMOKE_USER=admin SMOKE_PASS='<本机账号文档里的口令>' bash api_smoke.sh [输出文件]
set -uo pipefail
BASE="${BASE:-https://dev-mall.top66.net}"
SMOKE_USER="${SMOKE_USER:-admin}"
# 口令不入库：必须通过环境变量传入，未设置直接报错退出
if [ -z "${SMOKE_PASS:-}" ]; then
  echo "!! 请先 export SMOKE_PASS=<口令>（口令见本机 ~/Documents/mall-本地测试账号与端口用途.md，不要写进仓库）" >&2
  exit 2
fi
OUT="${1:-api_smoke_result.tsv}"
MAXT="${MAXT:-25}"

TOKEN=$(curl -s --max-time "$MAXT" -X POST "$BASE/api/auth/login/" \
  -H 'Content-Type: application/json' \
  -d "{\"username\":\"$SMOKE_USER\",\"password\":\"$SMOKE_PASS\"}" | sed -n 's/.*"token": "\([^"]*\)".*/\1/p')
if [ -z "$TOKEN" ]; then echo "登录失败，无法取得 token" >&2; exit 2; fi
echo "# token acquired for $SMOKE_USER" >&2

printf "endpoint\thttp\tresult\n" > "$OUT"
while read -r p; do
  [ -z "$p" ] && continue
  # api_smoke.paths 是从 admin/src/services/api.ts 抄出来的调用点，早期那批抄成了
  # `/api/xxx/`（即 BUG-005 的双前缀写法），拼上这里的 `$BASE/api` 就变成
  # `/api/api/xxx/` → 18 个假 404。这里按前缀归一，两类写法都能跑。
  case "$p" in
    /api/*) url="$BASE$p" ;;
    *) url="$BASE/api$p" ;;
  esac
  body=$(curl -s --max-time "$MAXT" -w '\n%{http_code}' -H "Authorization: Token $TOKEN" "$url")
  code=$(printf '%s' "$body" | tail -n1)
  payload=$(printf '%s' "$body" | sed '$d' | head -c 400)
  case "$payload" in
    *'"count"'*) info="count=$(printf '%s' "$payload" | sed -n 's/.*"count": \([0-9]*\).*/\1/p')";;
    *'<!DOCTYPE'*) info="HTML(非JSON)";;
    *'"detail"'*) info="detail=$(printf '%s' "$payload" | sed -n 's/.*"detail": "\([^"]*\).*/\1/p' | head -c 80)";;
    *) info=$(printf '%s' "$payload" | head -c 60 | tr -d '\n');;
  esac
  printf "%s\t%s\t%s\n" "$p" "$code" "$info" >> "$OUT"
  printf "%-58s %s  %s\n" "$p" "$code" "$info"
done < "${PATHS_FILE:-api_smoke.paths}"
echo "# 汇总" | tee -a "$OUT"
awk -F'\t' 'NR>1 && $2 {c[$2]++} END {for (k in c) printf "HTTP %s: %d\n", k, c[k]}' "$OUT" | tee -a "$OUT"
