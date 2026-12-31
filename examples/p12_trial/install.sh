#!/usr/bin/env bash
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
WHEEL="$(ls "$ROOT"/dist_p12/yuejian_eval-1.0.0b1-*.whl 2>/dev/null | head -n 1 || true)"
if [ -z "$WHEEL" ]; then echo "P12 wheel not found under dist_p12" >&2; exit 1; fi
python3 -m pip install "numpy>=1.23"
python3 -m pip install --force-reinstall --no-deps "$WHEEL"
echo "Installed $(basename "$WHEEL"). Run: python3 examples/p12_trial/run_trial.py --out-dir trial_out"
