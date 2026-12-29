# -*- coding: utf-8 -*-
"""CLI runner for the deterministic data-quality task."""
from __future__ import annotations

import argparse
import json
import os

from .data_quality import inspect_dataset


def main(argv=None):
    ap = argparse.ArgumentParser(description="Inspect a JSONL dataset for the Evaluation Agent")
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--task", default="data_quality")
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    result = inspect_dataset(args.dataset, args.task)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)
    print(json.dumps({"wrote": args.out, "readable": result["readable"],
                      "n_rows": result["n_rows"], "fatal": result["fatal"],
                      "warnings": result["warnings"]}, ensure_ascii=False))
    return 0 if result["readable"] and not result["fatal"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
