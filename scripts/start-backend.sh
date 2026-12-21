#!/usr/bin/env bash
# 启动 NEXUS QA 后端（默认 127.0.0.1:18090，同时托管 frontend/dist）
set -euo pipefail
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR/backend"
if [[ ! -x .venv/bin/python ]]; then
  echo "缺少 backend/.venv，请先安装依赖：" >&2
  echo "  python3 -m venv backend/.venv && backend/.venv/bin/pip install -e ." >&2
  exit 1
fi
mkdir -p "$ROOT_DIR/evidence"
HOST="${QA_HOST:-127.0.0.1}"
PORT="${QA_PORT:-18090}"
exec .venv/bin/python -m uvicorn app.main:app --host "$HOST" --port "$PORT"
