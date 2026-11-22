#!/bin/bash
# M6 大宗交易总验收：T1–T6 菜单/权限/编号 + T5 报表 + T6 地磅模拟联调。
#
# 本脚本不启动 HTTP 服务：`m6_trade_e2e.py` 用 Django APIClient
# （Token 认证）走真实 URL/序列化/权限，所有写操作落在 **副本库** 上。
#
# 前置：本机已存在 back/db.sqlite3（开发库），或显式指定源库：
#   SRC_DB=/path/to/db.sqlite3 bash back/docs/test/m6_trade_e2e.sh
#
# 流程：
#   1 复制源库 → /tmp/m6_trade_e2e.sqlite3
#   2 在副本库上执行 migrate（补齐 T5 菜单/编号种子）
#   3 跑 trade 单测门禁（T1–T6）
#   4 跑验收检查脚本（菜单/权限/编号 + T6 三入口 + T5 报表与计划）
#   5 删除副本库
#
# 数据约定：所有数据带 M6ACC- / m6acc_ 前缀，运行前后自清理并还原取号
# 序列；模拟地磅队列只存进程内。中途失败可重跑。
#
# 兼容：macOS 自带 bash 3.2（不使用关联数组/嵌套转义引号）。

set -u

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
BACK_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
PY="$BACK_DIR/.venv/bin/python"
SRC_DB=${SRC_DB:-$BACK_DIR/db.sqlite3}
TMP_DB=${TMP_DB:-/tmp/m6_trade_e2e.sqlite3}

if [ ! -f "$SRC_DB" ]; then
  echo "源库不存在：$SRC_DB（用 SRC_DB=... 指定）" >&2
  exit 1
fi
if [ ! -x "$PY" ]; then
  echo "虚拟环境缺失：$PY" >&2
  exit 1
fi

echo "== 复制源库 → $TMP_DB =="
rm -f "$TMP_DB"
cp "$SRC_DB" "$TMP_DB" || exit 1

export SQLITE_DB_NAME="$TMP_DB"
export PYTEST_VERSION=1
export M6_ACCEPTANCE=1
export TRADE_WEIGH_SIMULATOR_ENABLED=1

STATUS=0

echo
echo "== A. 副本库迁移（补齐 T5/T6 种子） =="
"$PY" "$BACK_DIR/manage.py" migrate --noinput --verbosity=0
A=$?
[ "$A" -eq 0 ] || STATUS=1

echo
echo "== B. trade 单测门禁（T1–T6） =="
"$PY" "$BACK_DIR/manage.py" test trade --verbosity=1
B=$?
[ "$B" -eq 0 ] || STATUS=1

echo
echo "== C. M6 验收检查 =="
"$PY" "$SCRIPT_DIR/m6_trade_e2e.py"
C=$?
[ "$C" -eq 0 ] || STATUS=1

echo
rm -f "$TMP_DB"
if [ "$STATUS" -eq 0 ]; then
  echo "== M6 验收通过（migrate/trade tests/acceptance 全绿） =="
else
  echo "== M6 验收失败（A=$A B=$B C=$C） ==" >&2
fi
exit "$STATUS"
