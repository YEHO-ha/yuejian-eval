# -*- coding: utf-8 -*-
"""Combine P7 Rule/4B/8B benchmark JSONs into an acceptance summary."""
from __future__ import annotations

import argparse
import json
import os


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rule", required=True)
    ap.add_argument("--qwen4b", required=True)
    ap.add_argument("--qwen8b", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    data = {}
    for key, path in (("rule", args.rule), ("qwen35-4b", args.qwen4b), ("qwen3-8b", args.qwen8b)):
        with open(path, encoding="utf-8-sig") as fh:
            data[key] = json.load(fh)
    rows_by = {key: item.get("rows") or [] for key, item in data.items()}
    summary = {"suite": data["qwen35-4b"].get("suite"), "planners": {}}
    for key in ("rule", "qwen35-4b", "qwen3-8b"):
        rows = rows_by[key]
        plan_rows = [r for r in rows if r.get("expected_status") == "plan"]
        behavior = [r for r in rows if r.get("expected_status") in ("clarify", "reject")]
        exec_rows = [r for r in rows if r.get("exec_attempted")]
        def rate(items, field):
            vals = [r.get(field) for r in items if r.get(field) is not None]
            return round(sum(1 for v in vals if v is True) / len(vals), 4) if vals else None
        summary["planners"][key] = {
            "n_tasks": len(rows),
            "plan_correct_rate": rate(plan_rows, "plan_correct"),
            "task_understanding_accuracy": rate(plan_rows, "task_understanding_ok"),
            "tool_selection_accuracy": rate(plan_rows, "tool_ok"),
            "parameter_accuracy": rate(plan_rows, "param_ok"),
            "expected_behavior_rate": rate(behavior, "expected_behavior_ok"),
            "exec_attempted": len(exec_rows),
            "execution_completion_rate": rate(exec_rows, "exec_ok"),
            "avg_planning_latency_s": round(sum(r.get("planning_latency_s") or 0 for r in rows) / len(rows), 3) if rows else None,
            "by_category": {},
        }
        cats = {}
        for row in rows:
            cats.setdefault(row["category"], []).append(row)
        for cat, rs in sorted(cats.items()):
            pr = [r for r in rs if r.get("expected_status") == "plan"]
            b = [r for r in rs if r.get("expected_status") in ("clarify", "reject")]
            summary["planners"][key]["by_category"][cat] = {
                "n": len(rs),
                "plan_correct_rate": rate(pr, "plan_correct") if pr else None,
                "expected_behavior_rate": rate(b, "expected_behavior_ok") if b else None,
            }
    llm4 = summary["planners"]["qwen35-4b"]
    summary["acceptance"] = {
        "target_plan_correct_ge_0.90": bool((llm4["plan_correct_rate"] or 0) >= 0.90),
        "target_completion_ge_0.85": (None if llm4["execution_completion_rate"] is None
                                      else bool(llm4["execution_completion_rate"] >= 0.85)),
        "target_expected_behavior_ge_0.90": bool((llm4["expected_behavior_rate"] or 0) >= 0.90),
        "note": "Rule/4B/8B are reported separately; no model fallback is counted as LLM success.",
    }
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
