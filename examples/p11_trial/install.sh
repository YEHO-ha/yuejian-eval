#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
WHEEL="$(ls "$ROOT"/dist_p11/yuejian_eval-0.8.0rc1-*.whl 2>/dev/null | head -n 1 || true)"
if [ -z "$WHEEL" ]; then
  echo "未找到 dist_p11/yuejian_eval-0.8.0rc1-*.whl；请先构建候选 wheel。" >&2
  exit 1
fi
python -m pip install --force-reinstall "$WHEEL"
echo "Done. Run: yuejian-agent --version"
