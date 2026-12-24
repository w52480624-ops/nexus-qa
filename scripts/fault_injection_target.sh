#!/usr/bin/env bash
# 独立 QA 受控故障注入目标（默认关闭；仅用于 QA 隔离 staging 验收）。
#
# 安全边界：
# - 必须显式设置 QA_ALLOW_FAULT_TARGET=1 才允许启动
# - 拒绝 8000/8001 等正式端口，只允许显式隔离端口（默认 18087）
# - 仅对 intelligence 预算注入低 token 上限，不修改 NEXUS 业务代码
# - 必须由调用方提供隔离目标的 NEXUS_TARGET_DIR 与测试库环境（DATABASE_URL 等）
set -euo pipefail

PORT="${FAULT_PORT:-18087}"
TARGET="${NEXUS_TARGET_DIR:-}"
TOKEN_LIMIT="${FAULT_TOKEN_LIMIT:-1}"

if [[ "${QA_ALLOW_FAULT_TARGET:-}" != "1" ]]; then
  echo "故障注入目标默认关闭；需要显式 QA_ALLOW_FAULT_TARGET=1" >&2
  exit 2
fi
if [[ -z "$TARGET" || ! -d "$TARGET/backend" ]]; then
  echo "需要 NEXUS_TARGET_DIR 指向隔离的 NEXUS 工作树" >&2
  exit 2
fi
case "$PORT" in
  8000|8001|8080|5432)
    echo "拒绝在正式/基础设施端口 $PORT 上启动故障注入目标" >&2
    exit 2
    ;;
esac
PYTHON="${NEXUS_PYTHON:-/Users/wangchao/nexus-agent/backend/.venv/bin/python}"
if [[ ! -x "$PYTHON" ]]; then
  echo "找不到 NEXUS Python 解释器: $PYTHON" >&2
  exit 2
fi

cd "$TARGET/backend"
export INTELLIGENCE_MAX_TOKENS="$TOKEN_LIMIT"
export API_PORT="$PORT"
exec "$PYTHON" -m uvicorn app.main:app --host 127.0.0.1 --port "$PORT"
