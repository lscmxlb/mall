#!/bin/bash
# mall dev 测试服务器部署脚本（在 47.89.177.195 上执行，由 GitHub Actions push dev 触发）
#
#   bash /www/wwwroot/dev-mall/repo/scripts/deploy_dev.sh
#
# 共享生产机约束：只动 mall-dev-* 容器与自己的 nginx vhost；端口全绑 127.0.0.1；
# 前端串行构建并限内存（本机 2 核 / 可用内存约 2.9G / 无 swap）。
set -euo pipefail

BASE=/www/wwwroot/dev-mall
REPO="$BASE/repo"
ENV_FILE="$BASE/.env"
COMPOSE_FILE="$REPO/docker-compose.dev-server.yml"
NGINX_VHOST=/www/server/panel/vhost/nginx/dev-mall.top66.net.conf
CERT_DIR=/www/server/panel/vhost/cert/dev-mall.top66.net
DOMAIN=dev-mall.top66.net
STAMP=$(date +%Y%m%d-%H%M%S)
LOG="${MALL_DEPLOY_LOG:-$BASE/logs/deploy-$STAMP.log}"

mkdir -p "$BASE/logs" "$BASE/backup"
# exec 重跑（BUG-014）时 MALL_DEPLOY_LOG 已带过来，fd 1/2 也已经指向上一轮的 tee；
# 这时再套一层 tee 会让同一行往日志里写两遍，所以只在首轮建管道。
if [ -z "${MALL_DEPLOY_LOG:-}" ]; then
  exec > >(tee -a "$LOG") 2>&1
fi

echo "===== mall dev 部署 $STAMP ====="

# 同一时刻只允许一个部署（Actions 并发 push 时排队而非互相踩）
exec 9>"$BASE/.deploy.lock"
if ! flock -n 9; then
  echo "!! 已有部署在跑，等待锁（最多 10 分钟）"
  flock -w 600 9
fi

cd "$REPO"
PREV_SHA=$(git rev-parse HEAD)
echo "== 拉取 origin/dev（当前 $PREV_SHA）=="
# 不带 refspec：宿主 git 版本旧，`fetch origin dev` 只写 FETCH_HEAD 不更新 origin/dev，
# 会让下面的 reset 落到上一次的提交
git fetch --prune origin
git reset --hard origin/dev
NEW_SHA=$(git rev-parse HEAD)
echo "== 部署目标 $NEW_SHA =="
if [ "$PREV_SHA" = "$NEW_SHA" ]; then
  echo "（代码无变化，仍按幂等流程重跑）"
fi

# ---------- 用「本次要部署的提交」里的脚本重跑一次 ----------
# bash 是边读边执行，而且 git reset 换文件走的是 unlink+create：正在执行的 fd 仍指向
# 旧 inode，所以本次跑完的其实是上一次部署留下的旧脚本。后果是「部署侧的修复永远晚一个
# commit 生效」——BUG-007 的 sync_env_flag 就是这么被漏掉的（2aec421 已把代码推上线，
# 但线上 DEBUG 仍为 True，因为那轮跑的是 c443638 版脚本，没同步服务器 .env）。
# 这里把新脚本拷到 git 不会碰的路径再 exec 一次（MALL_DEPLOY_RESYNC 只做一次，不会递归），
# 既消除 inode 错位，也让部署脚本的改动当场生效。
if [ -z "${MALL_DEPLOY_RESYNC:-}" ] && [ -f "$REPO/scripts/deploy_dev.sh" ]; then
  RUN_SCRIPT="$BASE/.deploy_dev.run.sh"
  cp "$REPO/scripts/deploy_dev.sh" "$RUN_SCRIPT"
  chmod +x "$RUN_SCRIPT"
  export MALL_DEPLOY_RESYNC="$NEW_SHA"
  export MALL_DEPLOY_LOG="$LOG"
  echo "== 切换到 $NEW_SHA 版部署脚本重新执行：$RUN_SCRIPT =="
  exec bash "$RUN_SCRIPT"
fi
if [ -n "${MALL_DEPLOY_RESYNC:-}" ]; then
  echo "== 本轮执行的是 $MALL_DEPLOY_RESYNC 版部署脚本 =="
fi

COMPOSE="docker compose -f $COMPOSE_FILE --env-file $ENV_FILE"

# ---------- 服务器 .env 关键开关同步（BUG-007）----------
# dev 机历史上手工写着 DJANGO_DEBUG=true（当时支付/短信/小程序 mock 依赖 DEBUG），
# 导致任意 500 都把 traceback 和 settings 变量表暴露到公网。mock 已拆到
# MOCK_EXTERNAL_SERVICES 独立开关，这里幂等落两个键：compose 的默认值会被
# .env 里的旧值覆盖，不同步就等于修复不生效。
sync_env_flag() {
  local key="$1" value="$2"
  if [ ! -f "$ENV_FILE" ]; then
    echo "!! $ENV_FILE 不存在，跳过 $key 同步"
    return
  fi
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

# ---------- 后端镜像 ----------
# 保留上一版镜像为 :prev，健康检查失败可一条命令回滚
if docker image inspect mall-dev-backend:latest >/dev/null 2>&1; then
  docker tag mall-dev-backend:latest mall-dev-backend:prev
fi
echo "== 构建后端镜像 =="
IMAGE_TAG=latest $COMPOSE build backend

# ---------- 后端运行态先行（BUG-015 的连带掩盖防线）----------
# 起容器 + 迁移 + collectstatic 原本排在三次前端构建之后。前端一旦出问题（磁盘、
# 内存、npm 源），set -euo pipefail 会当场终止整轮部署，后端镜像和迁移也跟着不更新，
# 于是「站点 200、内容全是旧的」同时成立且无人察觉。先落运行态，前端构建失败时
# 后端至少是新版，问题也只会以「前端未更新」这一种形态暴露。
deploy_backend_runtime() {
  echo "== 起 postgres/redis/backend/worker/beat =="
  IMAGE_TAG=latest $COMPOSE up -d

  # static/media 是 bind mount，容器内以 uid 1000 运行；宿主目录若由 docker 自动创建会是 root 所有
  mkdir -p "$BASE/static" "$BASE/media"
  chown -R 1000:1000 "$BASE/static" "$BASE/media"

  echo "== 迁移：租户平面 + 控制平面 + 全租户 =="
  # exec 的 -T 会转发 stdin；脚本经 ssh 调用时 stdin 是会话通道，必须堵住
  $COMPOSE exec -T backend python manage.py migrate --noinput </dev/null
  $COMPOSE exec -T backend python manage.py migrate --database=control --noinput </dev/null
  $COMPOSE exec -T backend python manage.py migrate_all_tenants </dev/null

  echo "== collectstatic =="
  $COMPOSE exec -T backend python manage.py collectstatic --noinput </dev/null

  echo "== 重启 worker/beat 以加载新代码 =="
  $COMPOSE restart worker beat
}
deploy_backend_runtime

# ---------- 前端产物（串行 + 限内存 + node_modules 缓存）----------
# 用 Debian 版 node 而非 alpine：本机 libseccomp 2.3.1 会让 musl 的新 syscall 吃到 EPERM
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
  # 构建成功才替换线上产物，旧产物留档可回滚
  mkdir -p "$BASE/backup/$STAMP"
  if [ -d "$BASE/$dest" ]; then
    mv "$BASE/$dest" "$BASE/backup/$STAMP/$dest"
  fi
  mkdir -p "$BASE/$dest"
  cp -a "$REPO/$name/$src_out/." "$BASE/$dest/"
  echo "== $name 产物就位：$BASE/$dest =="
}

# admin/front 的 npm run build 含 tsc，仓库存在 630 项 pre-existing TS 错误，
# 与 CI 一致只跑 vite build（类型检查另案处理）
# 落位目录必须与 nginx vhost 的 root 对齐：/ → h5、/admin/ → admin、/uni/ → uni
build_frontend admin /admin/ dist admin "npx vite build"
build_frontend front / dist h5 "npx vite build"
build_frontend uniapp /uni/ dist/build/h5 uni "npm run build:h5:base"

# 只留最近 3 次前端留档，避免吃满磁盘
ls -1dt "$BASE"/backup/*/ 2>/dev/null | tail -n +4 | xargs -r rm -rf

# ---------- nginx ----------
echo "== 安装 nginx vhost =="
if [ -f "$CERT_DIR/fullchain.pem" ] && [ -f "$CERT_DIR/privkey.pem" ]; then
  cp "$REPO/scripts/docker/nginx/dev-mall.https.conf" "$NGINX_VHOST"
  echo "（证书已就位，启用 HTTPS）"
else
  cp "$REPO/scripts/docker/nginx/dev-mall.http.conf" "$NGINX_VHOST"
  echo "（证书未就位，先用 HTTP；DNS 生效后可签证书）"
fi
nginx -t
nginx -s reload
echo "== nginx 已 reload（只新增自己的 vhost，未动其他站点）=="

# ---------- 健康检查 ----------
echo "== 健康检查 =="
ok=0
for i in $(seq 1 30); do
  code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 8 \
    -H "Host: $DOMAIN" http://127.0.0.1:8120/api/products/ || true)
  if [ "$code" = "200" ]; then ok=1; break; fi
  sleep 3
done
if [ "$ok" != "1" ]; then
  echo "!! 后端健康检查失败（最后状态码 $code）"
  echo "!! 回滚命令：docker tag mall-dev-backend:prev mall-dev-backend:latest && IMAGE_TAG=latest $COMPOSE up -d backend worker beat"
  $COMPOSE logs --tail=60 backend
  exit 1
fi
echo "后端 /api/products/ → 200"

for path in / /admin/ /uni/; do
  code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 8 -H "Host: $DOMAIN" "http://127.0.0.1$path" || true)
  echo "nginx $path → $code"
done

# ---------- 产物一致性断言（BUG-015 的「静默旧版」防线）----------
# 只看 HTTP 200 判断不出「站点活着但喂的是上一版 dist」：nginx 直出的就是 $BASE/admin
# 里遗留的旧文件，探活永远是绿的。这里把本次刚落位的 index.html 里写的入口 JS
# 和线上真正返回的那份做等值比较，不一致就当场红，而不是等测试同学去 grep 包体。
echo "== 断言线上 admin 产物 == 本次产物 =="
want=$(grep -o 'assets/index-[A-Za-z0-9_-]*\.js' "$BASE/admin/index.html" | head -1)
if [ -z "$want" ]; then
  echo "!! 无法从 $BASE/admin/index.html 取到入口 JS，跳过断言（请人工确认产物结构）"
else
  got=""
  for i in 1 2 3; do
    # 必须带 -L：80 上是 301 → https，不跟随跳转只会拿到空响应体，取不到入口 JS
    got=$(curl -sL --max-time 15 -H "Host: $DOMAIN" "http://127.0.0.1/admin/" \
      | grep -o 'assets/index-[A-Za-z0-9_-]*\.js' | head -1)
    [ "$got" = "$want" ] && break
    sleep 4
  done
  if [ "$got" != "$want" ]; then
    echo "!! 线上 admin 入口 JS 是 $got，本次构建产物是 $want —— 部署没把新包送上线"
    echo "!! 请检查 build_frontend 是否真的成功、nginx root 是否指向 $BASE/admin"
    exit 1
  fi
  echo "线上 admin 入口 JS → $got（与本次产物一致）"
fi

echo "== 容器状态 =="
docker ps --filter 'name=mall-dev-' --format '{{.Names}}\t{{.Status}}\t{{.Ports}}'

echo "===== 部署完成 $NEW_SHA（日志 $LOG）====="
