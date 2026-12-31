#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
PY="${PYTHON:-python3}"
if ! "$PY" -c 'import sys' >/dev/null 2>&1; then
  echo "[X] Python 3.10+ not found; set PYTHON=/path/to/python3" >&2
  exit 1
fi
if ! "$PY" -c 'import agent.studio_server' >/dev/null 2>&1; then
  echo "[X] yuejian-eval is not installed for $PY" >&2
  echo "    $PY -m pip install yuejian_eval-1.0.0b5-py3-none-any.whl" >&2
  exit 1
fi
echo "[i] Starting YueJian Studio at http://127.0.0.1:8877/"
exec "$PY" -m agent.studio_server --port 8877
