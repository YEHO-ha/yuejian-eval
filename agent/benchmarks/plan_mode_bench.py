# -*- coding: utf-8 -*-
"""Cold/warm planner-mode latency benchmark (real calls only when configured)."""
from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


def _pct(values, p):
    if not values:
        return None
    values = sorted(values)
    idx = min(len(values) - 1, max(0, int(round((p / 100.0) * (len(values) - 1)))))
    return round(values[idx], 4)


def run_mode(mode, text, config_path, repeats):
    from agent.config import load_config
    from agent.planner import plan_task, planner_status
    from agent.prompt_builder import clear_cache
    cfg = load_config(config_path) if config_path else load_config()
    status = planner_status(mode, cfg)
    record = {"mode": mode, "status": status, "cold_ms": None, "warm_ms": [],
              "p50_ms": None, "p95_ms": None, "success": 0, "calls": 0,
              "errors": []}
    if not status.get("available"):
        record["blocked"] = True
        return record
    for i in range(int(repeats)):
        if i == 0:
            clear_cache()
        started = time.perf_counter()
        try:
            plan = plan_task(text, planner=mode, cfg=cfg)
            elapsed = (time.perf_counter() - started) * 1000
            record["calls"] += 1
            record["success"] += 1
            if i == 0:
                record["cold_ms"] = round(elapsed, 1)
            else:
                record["warm_ms"].append(round(elapsed, 1))
            if not record.get("sample_plan"):
                record["sample_plan"] = {"task": plan.get("task"),
                                         "tools": [s.get("tool") for s in plan.get("steps") or []],
                                         "planner": plan.get("planner")}
        except Exception as exc:
            record["errors"].append("%s: %s" % (type(exc).__name__, exc))
    if record["warm_ms"]:
        record["p50_ms"] = _pct(record["warm_ms"], 50)
        record["p95_ms"] = _pct(record["warm_ms"], 95)
    elif record["cold_ms"] is not None:
        record["p50_ms"] = record["cold_ms"]
        record["p95_ms"] = record["cold_ms"]
    return record


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--config")
    ap.add_argument("--planners", default="rule,local_llm,compatible_api")
    ap.add_argument("--text", default="用 g25 在 smoke12 上做三态评测并给出报告")
    ap.add_argument("--repeats", type=int, default=3)
    ap.add_argument("--out")
    args = ap.parse_args(argv)
    rows = []
    for mode in [x.strip() for x in args.planners.split(",") if x.strip()]:
        rows.append(run_mode(mode, args.text, args.config, args.repeats))
    result = {"schema": "yuejian.p8.plan_mode_bench.v1", "text": args.text,
              "repeats": args.repeats, "rows": rows}
    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.out:
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text + "\n")
    print(json.dumps({r["mode"]: {k: r.get(k) for k in ("status", "cold_ms", "p50_ms", "p95_ms", "success", "calls")} for r in rows},
                     ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
