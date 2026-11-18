#!/bin/bash
# M4-15 总验收：Spec §8.15 九项 + M4 新增域（资产/工作流/打印/CRM/薪资/
# 工单/绩效/知识库/竞拍/培训/告警/导入导出）+ M4 单测门禁。
#
# 本脚本不启动 HTTP 服务：`m4_acceptance_checks.py` 用 Django APIClient
# （Token 认证）走真实 URL/序列化/权限，所有写操作落在 **副本库** 上。
#
# 前置：本机已存在 back/db.sqlite3（开发库），或显式指定源库：
#   SRC_DB=/path/to/db.sqlite3 bash back/docs/test/m4_acceptance_e2e.sh
#
# 流程：
#   1 复制源库 → /tmp/m4_acceptance.sqlite3
#   2 以副本库环境跑 M4 单测门禁（asset/workflow/print_engine/crm/hr/
#     request/performance/knowledge/auction/project/alerting/impexp/production）
#   3 跑验收检查脚本（菜单/权限/编号/beat + 九项业务链路 + 终清理）
#   4 删除副本库
#
# 数据约定：所有数据带 M4ACC- / m4acc_ 前缀，运行前后自清理并还原取号
# 序列；媒体文件写入临时目录。中途失败可重跑。
#
# 兼容：macOS 自带 bash 3.2（不使用关联数组/嵌套转义引号）。

set -u

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
BACK_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
PY="$BACK_DIR/.venv/bin/python"
SRC_DB=${SRC_DB:-$BACK_DIR/db.sqlite3}
TMP_DB=${TMP_DB:-/tmp/m4_acceptance.sqlite3}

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
export M4_ACCEPTANCE=1

STATUS=0

echo
echo "== A. M4 单测门禁 =="
"$PY" "$BACK_DIR/manage.py" test \
  asset workflow.tests_m4_workflow workflow.tests_m4_doc_approval print_engine crm hr request performance \
  knowledge auction project alerting impexp production workflow.tests \
  --settings=django_project.settings --verbosity=1
A=$?
[ "$A" -eq 0 ] || STATUS=1

echo
echo "== B. 九项验收 + M4 新增域 =="
"$PY" "$BACK_DIR/docs/test/m4_acceptance_checks.py"
B=$?
[ "$B" -eq 0 ] || STATUS=1

echo
echo "== 清理副本库 =="
rm -f "$TMP_DB"
echo "  removed $TMP_DB"

echo
if [ "$STATUS" -eq 0 ]; then
  echo "========== M4 总验收：全部通过 =========="
else
  echo "========== M4 总验收：存在失败（单测=$A 验收=$B） =========="
fi
exit "$STATUS"
