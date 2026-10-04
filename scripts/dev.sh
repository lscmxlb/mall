#!/bin/bash
# mall 本地一键启动：迁移双库后拉起后端 8020 / 管理后台 3300 / H5 商城 3301
# 用法：bash scripts/dev.sh（Ctrl+C 一并停止三个服务）
# 首次运行若 back/.venv 或前端 node_modules 缺失会自动安装。

set -u

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BACK_DIR="$REPO_ROOT/back"
BACK_PORT=${BACK_PORT:-8020}

if [ ! -x "$BACK_DIR/.venv/bin/python" ]; then
  echo "== 未找到 back/.venv，创建虚拟环境并安装依赖 =="
  python3 -m venv "$BACK_DIR/.venv"
  "$BACK_DIR/.venv/bin/pip" install -r "$BACK_DIR/requirements.txt"
fi

PY="$BACK_DIR/.venv/bin/python"

echo "== 迁移双库 =="
(cd "$BACK_DIR" && "$PY" manage.py migrate --noinput && "$PY" manage.py migrate --database=control --noinput)

for app in admin front; do
  if [ ! -d "$REPO_ROOT/$app/node_modules" ]; then
    echo "== 安装 $app 依赖 =="
    (cd "$REPO_ROOT/$app" && npm install)
  fi
done

PIDS=()
cleanup(){
  echo
  echo "== 停止服务 =="
  for pid in "${PIDS[@]}"; do kill "$pid" 2>/dev/null; done
}
trap cleanup INT TERM

(cd "$BACK_DIR" && exec "$PY" manage.py runserver "$BACK_PORT" --noreload) & PIDS+=($!)
(cd "$REPO_ROOT/admin" && exec ./node_modules/.bin/vite) & PIDS+=($!)
(cd "$REPO_ROOT/front" && exec ./node_modules/.bin/vite) & PIDS+=($!)

echo
echo "后端      http://127.0.0.1:$BACK_PORT"
echo "管理后台  http://127.0.0.1:3300"
echo "H5 商城   http://127.0.0.1:3301/h5"
echo "（Ctrl+C 停止全部）"

wait
