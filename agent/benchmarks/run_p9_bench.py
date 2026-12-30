# -*- coding: utf-8 -*-
"""P9-02 independent planning challenge runner.

Reuses the P8 scoring primitives (frozen historical files are untouched) but
loads the P9 120-task set and records simple/complex breakdowns explicitly.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from agent.benchmarks.run_p8_bench import _execute, _plan_for, score  # noqa: E402

CHALLENGE = os.path.join(HERE, "P9_CHALLENGE_120.json")
SHA_FILE = CHALLENGE + ".sha256"


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_challenge():
    expected = open(SHA_FILE, encoding="utf-8").read().split()[0]
    actual = _sha(CHALLENGE)
    if actual != expected:
        raise SystemExit("P9 challenge hash mismatch: %s != %s" % (actual, expected))
    with open(CHALLENGE, encoding="utf-8-sig") as fh:
        data = json.load(fh)
    if not isinstance(data, list) or len(data) != 120:
        raise SystemExit("P9 challenge must contain 120 tasks")
    return data


def _rate(rows):
    return round(sum(1 for r in rows if r.get("plan_correct_full")) / len(rows), 4) if rows else None


def main(argv=None):
    global CHALLENGE, SHA_FILE
    ap = argparse.ArgumentParser()
    ap.add_argument("--planner", default="rule",
                    choices=("rule", "qwen35-4b", "qwen3-8b", "auto", "local_llm", "compatible_api"))
    ap.add_argument("--config")
    ap.add_argument("--challenge", default=CHALLENGE)
    ap.add_argument("--categories")
    ap.add_argument("--ids")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--execute", action="store_true")
    ap.add_argument("--execute-limit", type=int, default=0)
    ap.add_argument("--run-root")
    ap.add_argument("--out")
    args = ap.parse_args(argv)
    CHALLENGE = args.challenge
    SHA_FILE = CHALLENGE + ".sha256"
    tasks = load_challenge()
    if args.categories:
        wanted = {x.strip() for x in args.categories.split(",") if x.strip()}
        tasks = [t for t in tasks if t.get("category") in wanted]
    if args.ids:
        wanted_ids = {x.strip() for x in args.ids.split(",") if x.strip()}
        tasks = [t for t in tasks if t.get("id") in wanted_ids]
    if args.limit:
        tasks = tasks[:args.limit]
    planner = {"qwen35-4b": "llm", "qwen3-8b": "llm"}.get(args.planner, args.planner)
    rows = []
    execute_seen = 0
    for task in tasks:
        plan, error, latency, json_valid = _plan_for(task, planner, args.config)
        scored = score(task, plan, error, json_valid)
        row = {"id": task["id"], "category": task["category"], "language": task["language"],
               "planner": args.planner, "planning_latency_s": latency,
               "json_valid": json_valid, "error": error,
               "plan_task": (plan or {}).get("task"),
               "raw_steps": (plan or {}).get("steps") or [],
               "expected": task.get("expected"),
               "execute_expected": bool((task.get("expected") or {}).get("execute")),
               "execute_result": {"attempted": False}}
        if args.execute and (task.get("expected") or {}).get("execute") and plan:
            execute_seen += 1
            if not args.execute_limit or execute_seen <= args.execute_limit:
                row["execute_result"] = _execute(plan, task, args.config,
                                                  args.run_root or os.path.join(ROOT, "agent_runs_p9"), True)
            else:
                row["execute_result"] = {"attempted": False, "reason": "execute limit reached"}
        row.update(scored)
        rows.append(row)
    plan_tasks = [r for r in rows if (r["expected"] or {}).get("status") == "plan"]
    behavior_tasks = [r for r in rows if (r["expected"] or {}).get("status") in ("clarify", "reject")]
    simple = [r for r in plan_tasks if r["category"] in ("A_simple_relation", "B_simple_multilingual")]
    complex_rows = [r for r in plan_tasks if r["category"] in ("D_compare", "H_complex")]
    executed = [r for r in rows if r["execute_result"].get("completed")]
    result = {
        "schema": "yuejian.p9_challenge_result.v1",
        "planner": args.planner,
        "challenge_sha256": _sha(CHALLENGE),
        "n_tasks": len(rows),
        "plan_tasks": len(plan_tasks),
        "plan_correct_full": sum(1 for r in plan_tasks if r.get("plan_correct_full")),
        "plan_correct_full_rate": _rate(plan_tasks),
        "simple_n": len(simple),
        "simple_correct": sum(1 for r in simple if r.get("plan_correct_full")),
        "simple_rate": _rate(simple),
        "complex_n": len(complex_rows),
        "complex_correct": sum(1 for r in complex_rows if r.get("plan_correct_full")),
        "complex_rate": _rate(complex_rows),
        "behavior_tasks": len(behavior_tasks),
        "behavior_correct": sum(1 for r in behavior_tasks if r.get("correct_behavior")),
        "execute_expected": len([r for r in rows if r["execute_expected"]]),
        "execute_completed": len(executed),
        "execution_completion_rate": round(len(executed) / float(len([r for r in rows if r["execute_expected"]])), 4)
        if args.execute and any(r["execute_expected"] for r in rows) else None,
        "rows": rows,
    }
    out = args.out or os.path.join(ROOT, "docs", "P9_AGENT_0.6.0_20261230",
                                   "P9_CHALLENGE_RESULT_%s.json" % args.planner.replace("-", "_"))
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    print(json.dumps({k: result[k] for k in ("planner", "n_tasks", "plan_tasks", "plan_correct_full_rate",
                                              "simple_rate", "complex_rate", "behavior_correct",
                                              "execution_completion_rate")}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
