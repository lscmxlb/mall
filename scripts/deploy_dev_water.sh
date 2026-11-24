#!/bin/bash
# dev-water 部署脚本（与 dev-mall 同机隔离：独立 project / 端口 / 目录 / vhost）
#
#   bash /www/wwwroot/dev-water/repo/scripts/deploy_dev_water.sh
#
# 由 push dev 触发，在 dev-mall 部署完成后串行执行。共享生产机只有 2 核，
# 前后端构建一律串行并限内存；只动 water-dev-* 容器与自己的 nginx vhost。
set -euo pipefail

BASE=/www/wwwroot/dev-water
REPO="$BASE/repo"
ENV_FILE="$BASE/.env"
COMPOSE_FILE="$REPO/docker-compose.dev-water.yml"
NGINX_VHOST=/www/server/panel/vhost/nginx/dev-water.top66.net.conf
CERT_DIR=/www/server/panel/vhost/cert/dev-water.top66.net
DOMAIN=dev-water.top66.net
STAMP=$(date +%Y%m%d-%H%M%S)
LOG="${WATER_DEPLOY_LOG:-$BASE/logs/deploy-$STAMP.log}"

mkdir -p "$BASE/logs" "$BASE/backup"
if [ -z "${WATER_DEPLOY_LOG:-}" ]; then
  exec > >(tee -a "$LOG") 2>&1
fi

echo "===== dev-water 部署 $STAMP ====="

exec 9>"$BASE/.deploy.lock"
if ! flock -n 9; then
  echo "!! 已有部署在跑，等待锁（最多 10 分钟）"
  flock -w 600 9
fi

cd "$REPO"
PREV_SHA=$(git rev-parse HEAD)
echo "== 拉取 origin/dev（当前 $PREV_SHA）=="
# 宿主 git 1.8 无 refspec 的 fetch 只写 FETCH_HEAD，不会更新 origin/dev
git fetch --prune origin
git reset --hard origin/dev
NEW_SHA=$(git rev-parse HEAD)
echo "== 部署目标 $NEW_SHA =="
if [ "$PREV_SHA" = "$NEW_SHA" ]; then
  echo "（代码无变化，仍按幂等流程重跑）"
fi

# 用本轮提交里的脚本重跑一次，避免脚本自身的修复晚一个 commit 生效
if [ -z "${WATER_DEPLOY_RESYNC:-}" ] && [ -f "$REPO/scripts/deploy_dev_water.sh" ]; then
  RUN_SCRIPT="$BASE/.deploy_dev_water.run.sh"
  cp "$REPO/scripts/deploy_dev_water.sh" "$RUN_SCRIPT"
  chmod +x "$RUN_SCRIPT"
  export WATER_DEPLOY_RESYNC="$NEW_SHA"
  export WATER_DEPLOY_LOG="$LOG"
  echo "== 切换到 $NEW_SHA 版部署脚本重新执行：$RUN_SCRIPT =="
  exec bash "$RUN_SCRIPT"
fi
if [ -n "${WATER_DEPLOY_RESYNC:-}" ]; then
  echo "== 本轮执行的是 $WATER_DEPLOY_RESYNC 版部署脚本 =="
fi

COMPOSE="docker compose -f $COMPOSE_FILE --env-file $ENV_FILE"

sync_env_flag() {
  local key="$1" value="$2"
  [ -f "$ENV_FILE" ] || { echo "!! $ENV_FILE 不存在，跳过 $key 同步"; return; }
  if grep -q "^${key}=" "$ENV_FILE"; then
    local cur
    cur=$(grep -m1 "^${key}=" "$ENV_FILE")
    [ "$cur" = "${key}=${value}" ] && { echo "== $key 已是 ${value}"; return; }
    sed -i "s|^${key}=.*|${key}=${value}|" "$ENV_FILE"
    echo "== $key 由 [$cur] 改为 ${key}=${value}"
  else
    printf '%s=%s\n' "$key" "$value" >> "$ENV_FILE"
    echo "== $key=${value} 追加到 $ENV_FILE"
  fi
}
sync_env_flag DJANGO_DEBUG false
sync_env_flag MOCK_EXTERNAL_SERVICES true

env_value() {
  grep -m1 "^$1=" "$ENV_FILE" | cut -d= -f2- || true
}
PGUSER=$(env_value POSTGRES_USER)
PGDB=$(env_value POSTGRES_DB)
PGCTRL=$(env_value POSTGRES_CONTROL_DB)
if [ -z "$PGUSER" ] || [ -z "$PGDB" ] || [ -z "$PGCTRL" ]; then
  echo "!! $ENV_FILE 缺少 POSTGRES_USER / POSTGRES_DB / POSTGRES_CONTROL_DB"
  exit 1
fi

# 迁移前备份两个库；保留最近 5 次
backup_database() {
  local db="$1" file="$2" tmp
  tmp="$file.tmp"
  mkdir -p "$(dirname "$file")"
  if ! $COMPOSE exec -T postgres pg_dump -U "$PGUSER" -d "$db" </dev/null | gzip -9 > "$tmp"; then
    rm -f "$tmp"
    echo "!! 数据库 $db 备份失败，终止部署"
    exit 1
  fi
  mv "$tmp" "$file"
  echo "== 已备份 $db → $file"
}
backup_database "$PGDB" "$BASE/backup/db/water-$STAMP.sql.gz"
backup_database "$PGCTRL" "$BASE/backup/db/water_control-$STAMP.sql.gz"
find "$BASE/backup/db" -maxdepth 1 -name 'water-*.sql.gz' -printf '%T@ %p\n' 2>/dev/null \
  | sort -nr | tail -n +6 | cut -d' ' -f2- | xargs -r rm -f
find "$BASE/backup/db" -maxdepth 1 -name 'water_control-*.sql.gz' -printf '%T@ %p\n' 2>/dev/null \
  | sort -nr | tail -n +6 | cut -d' ' -f2- | xargs -r rm -f

if docker image inspect water-dev-backend:latest >/dev/null 2>&1; then
  docker tag water-dev-backend:latest water-dev-backend:prev
fi
echo "== 构建后端镜像 =="
IMAGE_TAG=latest $COMPOSE build backend

echo "== 起 backend（依赖 postgres/redis 保持运行）=="
mkdir -p "$BASE/static" "$BASE/media"
chown -R 1000:1000 "$BASE/static" "$BASE/media"
IMAGE_TAG=latest $COMPOSE up -d --no-build backend

echo "== 等待 backend healthy =="
ok=0
for i in $(seq 1 40); do
  status=$(docker inspect -f '{{.State.Health.Status}}' water-dev-backend 2>/dev/null || true)
  if [ "$status" = "healthy" ]; then ok=1; break; fi
  sleep 3
done
if [ "$ok" != "1" ]; then
  echo "!! backend 未进入 healthy（最后状态 ${status:-unknown}）"
  echo "!! 回滚命令：docker tag water-dev-backend:prev water-dev-backend:latest && IMAGE_TAG=latest $COMPOSE up -d --no-build backend"
  $COMPOSE logs --tail=80 backend
  exit 1
fi
echo "backend healthy"

echo "== 迁移：租户平面 + 控制平面 + 全租户 =="
$COMPOSE exec -T backend python manage.py migrate --noinput </dev/null
$COMPOSE exec -T backend python manage.py migrate --database=control --noinput </dev/null
$COMPOSE exec -T backend python manage.py migrate_all_tenants </dev/null

echo "== collectstatic =="
$COMPOSE exec -T backend python manage.py collectstatic --noinput </dev/null

build_frontend() {
  local name="$1" base="$2" src_out="$3" dest="$4" cmd="$5"
  echo "== 构建前端 $name（base=$base → $BASE/$dest）=="
  mkdir -p "$BASE/.cache/$name"
  docker run --rm \
    --memory=2g --memory-swap=2g \
    -v "$REPO/$name":/src -w /src \
    -v "$BASE/.cache/$name":/src/node_modules \
    -e VITE_BASE="$base" \
    -e NODE_OPTIONS=--max-old-space-size=1536 \
    -e npm_config_registry=https://registry.npmmirror.com \
    node:20 \
    sh -c "npm install --no-audit --no-fund && $cmd"
  mkdir -p "$BASE/backup/frontend-$STAMP"
  if [ -d "$BASE/$dest" ]; then
    mv "$BASE/$dest" "$BASE/backup/frontend-$STAMP/$dest"
  fi
  mkdir -p "$BASE/$dest"
  cp -a "$REPO/$name/$src_out/." "$BASE/$dest/"
  echo "== $name 产物就位：$BASE/$dest =="
}

build_frontend admin /admin/ dist admin "npx vite build"
build_frontend front / dist h5 "npx vite build"
build_frontend uniapp /uni/ dist/build/h5 uni "npm run build:h5:base"

find "$BASE/backup" -maxdepth 1 -type d -name 'frontend-*' -printf '%T@ %p\n' 2>/dev/null \
  | sort -nr | tail -n +4 | cut -d' ' -f2- | xargs -r rm -rf

echo "== 安装 nginx vhost =="
if [ -f "$CERT_DIR/fullchain.pem" ] && [ -f "$CERT_DIR/privkey.pem" ]; then
  cp "$REPO/scripts/docker/nginx/dev-water.https.conf" "$NGINX_VHOST"
  echo "（证书已就位，启用 HTTPS）"
else
  cp "$REPO/scripts/docker/nginx/dev-water.http.conf" "$NGINX_VHOST"
  echo "（证书未就位，先用 HTTP）"
fi
nginx -t
nginx -s reload
echo "== nginx 已 reload（只更新自己的 vhost）=="

echo "== 健康检查 =="
ok=0
for i in $(seq 1 30); do
  code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 8 \
    -H "Host: $DOMAIN" http://127.0.0.1:8130/api/products/ || true)
  if [ "$code" = "200" ]; then ok=1; break; fi
  sleep 3
done
if [ "$ok" != "1" ]; then
  echo "!! 后端健康检查失败（最后状态码 $code）"
  $COMPOSE logs --tail=60 backend
  exit 1
fi
echo "后端 /api/products/ → 200"

for path in / /admin/ /uni/; do
  code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 8 -H "Host: $DOMAIN" "http://127.0.0.1$path" || true)
  echo "nginx $path → $code"
done

assert_asset() {
  local dest="$1" path="$2" want got
  want=$(grep -o 'assets/index-[A-Za-z0-9_-]*\.js' "$BASE/$dest/index.html" | head -1 || true)
  if [ -z "$want" ]; then
    echo "!! 无法从 $BASE/$dest/index.html 取到入口 JS，跳过断言"
    return
  fi
  got=""
  for i in 1 2 3; do
    got=$(curl -sL --max-time 15 -H "Host: $DOMAIN" "http://127.0.0.1$path" \
      | grep -o 'assets/index-[A-Za-z0-9_-]*\.js' | head -1 || true)
    [ "$got" = "$want" ] && break
    sleep 4
  done
  if [ "$got" != "$want" ]; then
    echo "!! 线上 $path 入口 JS 是 $got，本次产物是 $want —— 部署没把新包送上线"
    exit 1
  fi
  echo "线上 $path 入口 JS → $got（与本次产物一致）"
}
assert_asset admin /admin/
assert_asset h5 /
assert_asset uni /uni/

echo "== 容器状态 =="
docker ps --filter 'name=water-dev-' --format '{{.Names}}\t{{.Status}}\t{{.Ports}}'

echo "===== dev-water 部署完成 $NEW_SHA（日志 $LOG）====="