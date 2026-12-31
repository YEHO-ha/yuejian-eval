# -*- coding: utf-8 -*-
"""Generate or verify the product feature catalog."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agent.feature_catalog import audit, summary, write_catalog


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)
    if args.check:
        result = audit()
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result["ok"] else 1
    path = write_catalog(args.out)
    result = summary()
    print(json.dumps({"written": path, "summary": result}, ensure_ascii=False, indent=2))
    return 0 if result["audit"]["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
