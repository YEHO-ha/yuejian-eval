#!/usr/bin/env bash
# Run all offline demos -> examples/_out/ (POSIX)
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
PY="${PYTHON:-python3}"
exec "$PY" "$HERE/run_demos.py"
