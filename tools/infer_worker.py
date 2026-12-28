# -*- coding: utf-8 -*-
"""Subprocess inference worker: run a real adapter in an interpreter that has torch/transformers.

The Studio server itself stays dependency-free; this worker is launched only for local ML adapters.
Protocol: stdout lines `PROGRESS\\t<stage>\\t<processed>\\t<total>`; final JSON written to --out.
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from tools import model_adapter as ma  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--adapter", required=True)
    ap.add_argument("--config", required=True, help="path to adapter config JSON")
    ap.add_argument("--samples", required=True, help="samples JSONL")
    ap.add_argument("--task", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    with open(a.config, encoding="utf-8-sig") as f:
        cfg = json.load(f)
    samples = [json.loads(l) for l in open(a.samples, encoding="utf-8-sig") if l.strip()]

    def progress(stage, i, n):
        print("PROGRESS\t%s\t%d\t%d" % (stage, i, n), flush=True)

    try:
        adapter = ma.get_adapter(a.adapter, cfg)
        result = adapter.predict_batch(samples, task=a.task, progress=progress)
        result["ok"] = result.get("status") in ("success", "partial", "cancelled")
        with open(a.out, "w", encoding="utf-8", newline="\n") as f:
            json.dump(result, f, ensure_ascii=False)
        return 0
    except ma.AdapterError as exc:
        with open(a.out, "w", encoding="utf-8", newline="\n") as f:
            json.dump({"ok": False, "error_code": exc.code, "error": exc.message,
                       "fix": exc.fix, "status": "failed"}, f, ensure_ascii=False)
        return 2
    except Exception as exc:  # noqa: BLE001
        with open(a.out, "w", encoding="utf-8", newline="\n") as f:
            json.dump({"ok": False, "error": "%s: %s" % (type(exc).__name__, exc),
                       "status": "failed"}, f, ensure_ascii=False)
        return 3


if __name__ == "__main__":
    sys.exit(main())
