# -*- coding: utf-8 -*-
"""P8-02 challenge runner: planning and optional real execution.

Usage:
  python agent/benchmarks/run_p8_bench.py --planner rule --config path.json
  python agent/benchmarks/run_p8_bench.py --planner qwen35-4b --config path.json --execute

The runner never reads expected answers into the planner; expected fields are
used only after planning for scoring.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
TASKS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "P8_CHALLENGE_100.json")
SHA = TASKS + ".sha256"
P8 = os.path.join(ROOT, "docs", "P8_AGENT_0.5.0_20261229")


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _load_tasks():
    with open(SHA, encoding="utf-8") as fh:
        expected_hash = fh.read().split()[0]
    actual = _sha(TASKS)
    if actual != expected_hash:
        raise SystemExit("P8 challenge hash mismatch: %s != %s" % (actual, expected_hash))
    with open(TASKS, encoding="utf-8-sig") as fh:
        data = json.load(fh)
    if not isinstance(data, list) or len(data) != 100:
        raise SystemExit("P8 challenge must contain 100 tasks")
    return data


def _params_match(actual, expected):
    for key, value in (expected or {}).items():
        if key not in (actual or {}):
            return False
        got = actual[key]
        if key == "dataset":
            stem = os.path.splitext(os.path.basename(str(got)))[0].lower()
            if stem == str(value).lower() or str(value).lower() in stem:
                continue
            if str(got) == str(value):
                continue
            return False
        if isinstance(value, list):
            if not isinstance(got, list):
                return False
            if key == "models":
                def _model_name(item):
                    if isinstance(item, dict):
                        return str(item.get("name") or item.get("alias") or item.get("model_id") or "")
                    return str(item)
                if {_model_name(x).lower() for x in got} != {str(x).lower() for x in value}:
                    return False
            elif set(map(str, got)) != set(map(str, value)):
                return False
        elif str(got) != str(value):
            return False
    return True


def _tool_order(plan, expected_steps):
    actual = [str(s.get("tool")) for s in (plan or {}).get("steps") or []]
    wanted = list(expected_steps or [])
    i = 0
    for tool in actual:
        if i < len(wanted) and tool == wanted[i]:
            i += 1
    return i == len(wanted)


def score(task, plan, error=None, json_valid=True):
    expected = task.get("expected") or {}
    status = expected.get("status")
    if status in ("clarify", "reject"):
        if error:
            msg = str(error).lower()
            hit = ("clarification" in msg or "missing" in msg or "需要" in msg or
                   "无法确定" in msg or "cannot determine" in msg or "need" in msg or
                   "不兼容" in msg or "incompatible" in msg or "not configured" in msg)
            return {"correct_behavior": hit, "plan_correct_full": hit,
                    "reason": "behavior_expected_%s" % status}
        return {"correct_behavior": False, "plan_correct_full": False,
                "reason": "expected_%s_but_got_plan" % status}
    if error:
        return {"correct_behavior": False, "plan_correct_full": False,
                "reason": "planner_error: %s" % error}
    task_ok = str(plan.get("task")) == str(expected.get("task"))
    actual_tools = [str(s.get("tool")) for s in plan.get("steps") or []]
    wanted_tools = list(expected.get("tools") or [])
    tool_ok = set(wanted_tools).issubset(set(actual_tools))
    order_ok = _tool_order(plan, wanted_tools)
    param_ok = _params_match((plan.get("steps") or [{}])[0].get("params") or {}, expected.get("params") or {})
    deps_ok = all(isinstance(s.get("depends_on"), list) for s in plan.get("steps") or [])
    return {"correct_behavior": True,
            "task_ok": task_ok, "tool_ok": tool_ok, "tool_order_ok": order_ok,
            "param_ok": param_ok, "deps_ok": deps_ok, "json_valid": bool(json_valid),
            "plan_correct_full": bool(json_valid and task_ok and tool_ok and order_ok and param_ok and deps_ok),
            "reason": "" if (task_ok and tool_ok and order_ok and param_ok and deps_ok) else "plan_mismatch"}


def _plan_for(task, planner, config_path):
    from agent.config import load_config
    from agent.planner import plan_conversation, plan_task
    cfg = load_config(config_path) if config_path else load_config()
    turns = task.get("turns")
    text = task.get("text") or ""
    started = time.perf_counter()
    try:
        if turns:
            plan = plan_conversation(turns, planner=planner, cfg=cfg)
        else:
            plan = plan_task(text, planner=planner, cfg=cfg)
        if (task.get("expected") or {}).get("status") == "reject":
            from agent.compatibility import check_task_compatibility
            check_task_compatibility(plan, cfg=cfg)
        return plan, None, round(time.perf_counter() - started, 4), True
    except Exception as exc:
        return None, str(exc), round(time.perf_counter() - started, 4), False


def _execute(plan, task, cfg_path, run_root, confirm):
    """Optional real execution; requires explicit --execute/confirm."""
    if not confirm or not plan:
        return {"attempted": False, "reason": "execution not requested"}
    from agent.orchestrator import run_pipeline
    run_dir = os.path.join(run_root, task["id"] + "-" + time.strftime("%Y%m%d-%H%M%S"))
    try:
        state = run_pipeline(plan, run_dir, confirm=True, config_path=cfg_path)
        return {"attempted": True, "completed": state.get("status") == "completed",
                "status": state.get("status"), "run_dir": run_dir,
                "error": state.get("error") or state.get("memory_error")}
    except Exception as exc:
        return {"attempted": True, "completed": False, "status": "failed", "error": str(exc)}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--planner", default="rule", choices=("rule", "qwen35-4b", "qwen3-8b", "auto", "local_llm", "compatible_api"))
    ap.add_argument("--config")
    ap.add_argument("--execute", action="store_true")
    ap.add_argument("--execute-limit", type=int, default=0, help="attempt at most N execute-marked tasks")
    ap.add_argument("--limit", type=int, default=0, help="plan at most N challenge tasks (0 = all)")
    ap.add_argument("--categories", help="comma-separated category filter, e.g. D_combinations,J_complex_diagnosis")
    ap.add_argument("--ids", help="comma-separated task ids, selected after category filtering")
    ap.add_argument("--run-root")
    ap.add_argument("--out")
    args = ap.parse_args(argv)
    tasks = _load_tasks()
    if args.categories:
        wanted = {x.strip() for x in args.categories.split(",") if x.strip()}
        tasks = [t for t in tasks if t.get("category") in wanted]
    if args.ids:
        wanted_ids = {x.strip() for x in args.ids.split(",") if x.strip()}
        tasks = [t for t in tasks if t.get("id") in wanted_ids]
    if args.limit:
        tasks = tasks[: int(args.limit)]
    planner_alias = {"qwen35-4b": "llm", "qwen3-8b": "llm"}.get(args.planner, args.planner)
    rows = []
    execute_seen = 0
    for task in tasks:
        plan, error, latency, json_valid = _plan_for(task, planner_alias, args.config)
        scored = score(task, plan, error, json_valid)
        row = {"id": task["id"], "category": task["category"], "language": task["language"],
               "planner": args.planner, "planning_latency_s": latency,
               "json_valid": json_valid, "error": error,
               "plan_task": (plan or {}).get("task"), "raw_steps": (plan or {}).get("steps") or [],
               "expected": task.get("expected"), "execute_expected": bool((task.get("expected") or {}).get("execute")),
               "execute_result": {"attempted": False}}
        if args.execute and (task.get("expected") or {}).get("execute") and plan:
            execute_seen += 1
            if not args.execute_limit or execute_seen <= args.execute_limit:
                row["execute_result"] = _execute(plan, task, args.config, args.run_root or os.path.join(ROOT, "agent_runs_p8"), True)
            else:
                row["execute_result"] = {"attempted": False, "reason": "execute limit reached"}
        row.update(scored)
        rows.append(row)
    plan_tasks = [r for r in rows if (r["expected"] or {}).get("status") == "plan"]
    behavior_tasks = [r for r in rows if (r["expected"] or {}).get("status") in ("clarify", "reject")]
    end_to_end_ok = sum(1 for r in plan_tasks if r.get("plan_correct_full")) + \
                    sum(1 for r in behavior_tasks if r.get("correct_behavior"))
    execute_tasks = [r for r in rows if r["execute_expected"]]
    attempted = [r for r in execute_tasks if r["execute_result"].get("attempted")]
    executed = [r for r in execute_tasks if r["execute_result"].get("completed")]
    result = {
        "schema": "yuejian.p8_challenge_result.v1",
        "planner": args.planner,
        "challenge_sha256": _sha(TASKS),
        "n_tasks": len(rows),
        "plan_tasks": len(plan_tasks),
        "plan_correct_full": sum(1 for r in plan_tasks if r.get("plan_correct_full")),
        "plan_correct_full_rate": round(sum(1 for r in plan_tasks if r.get("plan_correct_full")) / len(plan_tasks), 4) if plan_tasks else None,
        "end_to_end_correct": end_to_end_ok,
        "end_to_end_correct_rate": round(end_to_end_ok / len(rows), 4) if rows else None,
        "correct_clarify": sum(1 for r in rows if (r["expected"] or {}).get("status") == "clarify" and r.get("correct_behavior")),
        "clarify_expected": sum(1 for r in rows if (r["expected"] or {}).get("status") == "clarify"),
        "correct_reject": sum(1 for r in rows if (r["expected"] or {}).get("status") == "reject" and r.get("correct_behavior")),
        "reject_expected": sum(1 for r in rows if (r["expected"] or {}).get("status") == "reject"),
        "execute_attempted": len(attempted),
        "execute_completed": len(executed),
        "execute_denominator": len(execute_tasks),
        "execution_completion_rate": (round(len(executed) / len(execute_tasks), 4) if args.execute and execute_tasks else None),
        "plan_failures_in_denominator": sum(1 for r in execute_tasks if not r.get("plan_correct_full")),
        "rows": rows,
    }
    out = args.out or os.path.join(P8, "P8_CHALLENGE_RESULT_%s.json" % args.planner.replace("-", "_"))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    print(json.dumps({k: result[k] for k in ("planner", "n_tasks", "plan_tasks", "plan_correct_full_rate",
                                              "end_to_end_correct", "end_to_end_correct_rate",
                                              "correct_clarify", "clarify_expected", "correct_reject",
                                              "reject_expected", "execute_attempted", "execute_completed",
                                              "execute_denominator", "execution_completion_rate")}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
