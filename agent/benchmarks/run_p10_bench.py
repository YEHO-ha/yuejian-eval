# -*- coding: utf-8 -*-
"""Run the frozen P10 40-task planner holdout.

This runner is deliberately small and reuses the P8/P9 scoring primitives.  It
records which path Auto actually took (rule vs LLM) so a high score cannot hide
an unwanted LLM call on simple tasks.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from agent.benchmarks.run_p8_bench import _execute, _plan_for, score  # noqa: E402

CHALLENGE = os.path.join(HERE, "P10_CHALLENGE_40.json")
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
        raise SystemExit("P10 holdout hash mismatch: %s != %s" % (actual, expected))
    with open(CHALLENGE, encoding="utf-8-sig") as fh:
        data = json.load(fh)
    if not isinstance(data, list) or len(data) != 40:
        raise SystemExit("P10 holdout must contain 40 tasks")
    return data


def _rate(rows):
    return round(sum(1 for r in rows if r.get("plan_correct_full")) / len(rows), 4) if rows else None


def _planner_path(plan):
    status = str(((plan or {}).get("planner") or {}).get("status") or "")
    if status == "llm_verified":
        return "llm"
    if status == "rule_fallback_unverified":
        return "rule_fallback"
    if status.startswith("offline_rule"):
        return "rule"
    return "unknown"


def main(argv=None):
    global CHALLENGE, SHA_FILE
    ap = argparse.ArgumentParser()
    ap.add_argument("--planner", default="rule", choices=("rule", "qwen35-4b", "qwen3-8b", "auto"))
    ap.add_argument("--config")
    ap.add_argument("--execute", action="store_true")
    ap.add_argument("--execute-limit", type=int, default=0)
    ap.add_argument("--run-root")
    ap.add_argument("--out")
    args = ap.parse_args(argv)
    CHALLENGE = args.challenge if hasattr(args, "challenge") else CHALLENGE
    SHA_FILE = CHALLENGE + ".sha256"
    tasks = load_challenge()
    planner = {"qwen35-4b": "llm", "qwen3-8b": "llm"}.get(args.planner, args.planner)
    rows = []
    execute_seen = 0
    for task in tasks:
        plan, error, latency, json_valid = _plan_for(task, planner, args.config)
        row = {"id": task["id"], "category": task["category"], "language": task["language"],
               "planner": args.planner, "planning_latency_s": latency,
               "json_valid": json_valid, "error": error,
               "plan_task": (plan or {}).get("task"),
               "planner_path": _planner_path(plan),
               "planner_status": ((plan or {}).get("planner") or {}).get("status"),
               "llm_called": _planner_path(plan) == "llm",
               "raw_steps": (plan or {}).get("steps") or [], "expected": task.get("expected"),
               "execute_expected": bool((task.get("expected") or {}).get("execute")),
               "execute_result": {"attempted": False}}
        row.update(score(task, plan, error, json_valid))
        if args.execute and (task.get("expected") or {}).get("execute") and plan:
            execute_seen += 1
            if not args.execute_limit or execute_seen <= args.execute_limit:
                row["execute_result"] = _execute(plan, task, args.config,
                                                 args.run_root or os.path.join(ROOT, "agent_runs_p10"), True)
            else:
                row["execute_result"] = {"attempted": False, "reason": "execute limit reached"}
        rows.append(row)
    plan_rows = [r for r in rows if (r.get("expected") or {}).get("status") == "plan"]
    simple = [r for r in plan_rows if r["category"] in ("A_simple_relation", "F_data_quality")]
    complex_rows = [r for r in plan_rows if r["category"] in ("C_context", "D_compare")]
    paths = {}
    for r in rows:
        paths[r["planner_path"]] = paths.get(r["planner_path"], 0) + 1
    result = {
        "schema": "yuejian.p10_challenge_result.v1",
        "planner": args.planner, "challenge_sha256": _sha(CHALLENGE),
        "n_tasks": len(rows), "plan_tasks": len(plan_rows),
        "plan_correct_full": sum(1 for r in plan_rows if r.get("plan_correct_full")),
        "plan_correct_full_rate": _rate(plan_rows),
        "simple_n": len(simple), "simple_rate": _rate(simple),
        "complex_n": len(complex_rows), "complex_rate": _rate(complex_rows),
        "behavior_tasks": 0,
        "planner_paths": paths,
        "llm_calls": sum(1 for r in rows if r["llm_called"]),
        "rule_path_tasks": sum(1 for r in rows if r["planner_path"] == "rule"),
        "fallback_tasks": sum(1 for r in rows if r["planner_path"] == "rule_fallback"),
        "execute_expected": sum(1 for r in rows if r["execute_expected"]),
        "execute_completed": sum(1 for r in rows if r["execute_result"].get("completed")),
        "rows": rows,
    }
    out = args.out or os.path.join(ROOT, "docs", "P10_AGENT_0.7.0_20261230",
                                   "P10_02_HOLDOUT_%s.json" % args.planner.replace("-", "_"))
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    print(json.dumps({k: result[k] for k in ("planner", "n_tasks", "plan_tasks",
                                              "plan_correct_full_rate", "simple_rate", "complex_rate",
                                              "planner_paths", "llm_calls")}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
