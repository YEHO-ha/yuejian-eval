# -*- coding: utf-8 -*-
"""P7-02: fixed Rule / local-LLM benchmark over the 120-task suite.

This is an external evaluator.  It never changes the frozen engine, never trains,
and only executes plans through the existing Agent pipeline with confirm=True.
The task file is hash-frozen; any edit is rejected before a run.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from agent.config import load_config
from agent.contracts import AgentError
from agent.executor import execute
from agent.orchestrator import run_pipeline
from agent.planner import LLMPlanner, parse_llm_plan, plan_task

PLANNERS = ("rule", "qwen35-4b", "qwen3-8b")


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _tools(steps):
    return [str(s.get("tool")) for s in (steps or []) if isinstance(s, dict)]


def _step_by_tool(steps, tool):
    for step in steps or []:
        if isinstance(step, dict) and step.get("tool") == tool:
            return step
    return None


def _param(step, *names):
    params = (step or {}).get("params") or {}
    for name in names:
        if name in params:
            return params[name]
    return None


def _same(actual, expected, cfg):
    if expected is None:
        return actual is None
    if actual == expected:
        return True
    if isinstance(actual, str) and isinstance(expected, str):
        aliases = (cfg or {}).get("datasets", {})
        want = aliases.get(expected, expected)
        if os.path.abspath(str(actual)) == os.path.abspath(str(want)):
            return True
    return False


def _params_ok(steps, expected, cfg):
    typ = expected.get("task")
    ep = expected.get("params") or {}
    if typ == "relation_eval":
        step = _step_by_tool(steps, "relation_eval")
        ok = (_same(_param(step, "model_id", "model"), ep.get("model_id", expected.get("model_id")), cfg)
              and _same(_param(step, "dataset"), ep.get("dataset", expected.get("dataset")), cfg))
        if "labels" in ep:
            ok = ok and str(_param(step, "labels")) == str(ep["labels"])
        return ok
    if typ == "span_eval":
        step = _step_by_tool(steps, "span_infer")
        return (_same(_param(step, "model_id", "model"), ep.get("model_id", expected.get("model_id")), cfg)
                and _same(_param(step, "dataset"), ep.get("dataset", expected.get("dataset")), cfg))
    if typ == "data_quality":
        step = _step_by_tool(steps, "inspect_dataset")
        return _same(_param(step, "dataset"), ep.get("dataset", expected.get("dataset")), cfg)
    if typ == "compare":
        step = _step_by_tool(steps, "compare_models")
        got = _param(step, "models") or []
        got_names = [x.get("name") if isinstance(x, dict) else x for x in got]
        return set(got_names) == set(ep.get("models") or expected.get("models") or [])
    if typ == "diagnose":
        step = _step_by_tool(steps, "diagnose")
        return _same(_param(step, "report_path"), ep.get("report_path", expected.get("report_path")), cfg)
    return False


def _deps_ok(steps):
    seen = set()
    for step in steps or []:
        sid = step.get("id")
        if sid in seen:
            return False
        for dep in step.get("depends_on") or []:
            if dep not in seen:
                return False
        seen.add(sid)
    return True


def _json_ok(raw):
    if not isinstance(raw, str):
        return False
    try:
        parse_llm_plan(raw)
        return True
    except Exception:
        return False


def _run_plan(planner, task, cfg):
    started = time.time()
    text = task["text"]
    expected = task.get("expected") or {}
    try:
        if planner == "rule":
            plan = plan_task(text, planner="rule", cfg=cfg)
            raw = json.dumps(plan, ensure_ascii=False)
        else:
            lp = LLMPlanner(cfg=cfg)
            status = lp.status()
            if not status.get("available"):
                raise AgentError("LLM unavailable: %s" % status.get("reason"))
            plan = lp.plan(text, cfg=cfg)
            raw = plan.get("llm_raw")
            if raw is None:
                raw = getattr(lp.backend, "last_raw", None)
            if raw is None:
                raw = json.dumps(plan, ensure_ascii=False)
        elapsed = round(time.time() - started, 3)
        steps = plan.get("llm_steps") if planner != "rule" else plan.get("steps")
        return {"ok": True, "plan": plan, "raw": raw, "elapsed_s": elapsed,
                "steps": steps or [], "error": None}
    except Exception as exc:
        return {"ok": False, "plan": None, "raw": None,
                "elapsed_s": round(time.time() - started, 3), "steps": [], "error": "%s: %s" % (type(exc).__name__, exc)}


def _score_row(planner, task, pr, cfg):
    expected = task.get("expected") or {}
    status = expected.get("status", "plan")
    row = {"id": task["id"], "category": task["category"], "language": task.get("language"),
           "planner": planner, "text": task["text"], "expected_status": status,
           "planning_latency_s": pr.get("elapsed_s")}
    if status in ("reject", "clarify"):
        row["expected_behavior_ok"] = not pr.get("ok")
        row["rejected"] = not pr.get("ok")
        row["plan_ok"] = False
        row["error"] = pr.get("error")
        return row
    if not pr.get("ok"):
        row.update({"plan_ok": False, "task_understanding_ok": False,
                    "tool_ok": False, "tool_order_ok": False, "param_ok": False,
                    "deps_ok": False, "json_valid": None,
                    "plan_correct": False, "error": pr.get("error")})
        return row
    plan = pr["plan"]
    steps = pr["steps"]
    got_tools = _tools(steps)
    expected_tools = list(expected.get("tools") or [])
    row["task_understanding_ok"] = plan.get("task") == expected.get("task")
    row["tool_ok"] = set(got_tools) == set(expected_tools)
    row["tool_order_ok"] = got_tools == expected_tools
    row["param_ok"] = _params_ok(steps, expected, cfg)
    row["deps_ok"] = _deps_ok(steps)
    row["json_valid"] = _json_ok(pr.get("raw")) if planner != "rule" else True
    row["plan_ok"] = True
    row["plan_correct"] = all(row[k] for k in ("task_understanding_ok", "tool_ok",
                                                "tool_order_ok", "param_ok", "deps_ok"))
    row["raw_steps"] = steps
    return row


def _aggregate(rows):
    out = {}
    for planner in PLANNERS:
        rs = [r for r in rows if r["planner"] == planner]
        plan_rows = [r for r in rs if r["expected_status"] == "plan"]
        behavior_rows = [r for r in rs if r["expected_status"] in ("reject", "clarify")]
        def rate(items, key):
            vals = [r.get(key) for r in items if r.get(key) is not None]
            return round(sum(1 for v in vals if v is True) / len(vals), 4) if vals else None
        out[planner] = {
            "n_tasks": len(rs),
            "plan_tasks": len(plan_rows),
            "clarify_or_reject_tasks": len(behavior_rows),
            "plan_success_rate": rate(plan_rows, "plan_ok"),
            "task_understanding_accuracy": rate(plan_rows, "task_understanding_ok"),
            "tool_selection_accuracy": rate(plan_rows, "tool_ok"),
            "tool_order_accuracy": rate(plan_rows, "tool_order_ok"),
            "parameter_accuracy": rate(plan_rows, "param_ok"),
            "dependency_accuracy": rate(plan_rows, "deps_ok"),
            "json_valid_rate": rate(plan_rows, "json_valid"),
            "plan_correct_rate": rate(plan_rows, "plan_correct"),
            "expected_behavior_rate": rate(behavior_rows, "expected_behavior_ok"),
            "avg_planning_latency_s": round(sum(r.get("planning_latency_s") or 0 for r in rs) / len(rs), 3) if rs else None,
            "executed": 0,
            "execution_completion_rate": None,
        }
    return out


def _run_execution(task, plan, planner, cfg, root):
    run_dir = os.path.join(root, "%s_%s" % (planner, task["id"]))
    if os.path.exists(run_dir):
        run_dir = run_dir + "_" + str(int(time.time()))
    started = time.time()
    try:
        state = run_pipeline(plan, run_dir, confirm=True, config_path=cfg.get("_source"))
        return {"ok": state.get("status") == "completed", "status": state.get("status"),
                "error": state.get("error"), "run_dir": run_dir,
                "elapsed_s": round(time.time() - started, 3)}
    except Exception as exc:
        return {"ok": False, "status": "error", "error": "%s: %s" % (type(exc).__name__, exc),
                "run_dir": run_dir, "elapsed_s": round(time.time() - started, 3)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tasks", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--config", default=os.environ.get("YJ_AGENT_CONFIG"))
    ap.add_argument("--planner", choices=PLANNERS, required=True)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--start", type=int, default=0, help="zero-based shard start; for parallel shards")
    ap.add_argument("--execute-limit", type=int, default=0)
    ap.add_argument("--skip-execute", action="store_true")
    args = ap.parse_args()
    if not args.config:
        raise SystemExit("--config or YJ_AGENT_CONFIG is required")
    os.environ["YJ_AGENT_CONFIG"] = args.config
    tasks = json.load(open(args.tasks, encoding="utf-8-sig"))
    all_tasks = list(tasks)
    sha_path = args.tasks + ".sha256"
    if os.path.isfile(sha_path):
        expected_sha = open(sha_path, encoding="utf-8-sig").read().split()[0].strip().lower()
        actual_sha = _sha(args.tasks)
        if expected_sha != actual_sha:
            raise SystemExit("task suite hash mismatch: expected %s got %s" % (expected_sha, actual_sha))
    if args.start:
        tasks = tasks[args.start:]
    if args.limit:
        tasks = tasks[:args.limit]
    cfg = load_config(args.config)
    root = os.path.join(cfg["runs_root"], "p7bench_%s" % args.planner)
    os.makedirs(root, exist_ok=True)
    rows = []
    exec_count = 0
    for i, task in enumerate(tasks, 1):
        print("[%d/%d] %s %s" % (i, len(tasks), task["id"], task["text"][:60]), flush=True)
        pr = _run_plan(args.planner, task, cfg)
        row = _score_row(args.planner, task, pr, cfg)
        row["error"] = pr.get("error")
        if (row.get("plan_ok") and task.get("expected", {}).get("execute")
                and not args.skip_execute
                and (not args.execute_limit or exec_count < args.execute_limit)):
            ex = _run_execution(task, pr["plan"], args.planner, cfg, root)
            exec_count += 1
            row["exec_attempted"] = True
            row["exec_ok"] = bool(ex.get("ok"))
            row["exec_status"] = ex.get("status")
            row["exec_error"] = ex.get("error")
            row["exec_run_dir"] = ex.get("run_dir")
            row["exec_latency_s"] = ex.get("elapsed_s")
        else:
            row["exec_attempted"] = False
        rows.append(row)
        print("  plan_ok=%s tool=%s param=%s correct=%s" %
              (row.get("plan_ok"), row.get("tool_ok"), row.get("param_ok"), row.get("plan_correct")), flush=True)
    agg = _aggregate(rows)
    for planner in PLANNERS:
        attempts = [r for r in rows if r["planner"] == planner and r.get("exec_attempted")]
        agg[planner]["executed"] = len(attempts)
        agg[planner]["execution_completion_rate"] = (
            round(sum(1 for r in attempts if r.get("exec_ok")) / len(attempts), 4) if attempts else None)
    categories = defaultdict(lambda: defaultdict(list))
    for r in rows:
        categories[r["category"]][r["planner"]].append(r)
    cat_out = {}
    for cat, by_planner in sorted(categories.items()):
        cat_out[cat] = {}
        for planner, rs in by_planner.items():
            plan_rs = [r for r in rs if r["expected_status"] == "plan"]
            cat_out[cat][planner] = {
                "n": len(rs),
                "plan_correct": round(sum(1 for r in plan_rs if r.get("plan_correct")) / len(plan_rs), 4) if plan_rs else None,
                "expected_behavior": round(sum(1 for r in rs if r.get("expected_behavior_ok")) / len(rs), 4) if rs else None,
            }
    result = {"suite": {"path": os.path.abspath(args.tasks), "sha256": _sha(args.tasks),
                        "n_tasks": len(all_tasks), "categories": dict(Counter(t["category"] for t in all_tasks))},
              "shard": {"start": args.start, "limit": args.limit, "n_rows": len(tasks)},
              "planner": args.planner, "aggregate": agg, "categories": cat_out, "rows": rows}
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    print(json.dumps(agg[args.planner], ensure_ascii=False, indent=2))
    print("saved", args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
