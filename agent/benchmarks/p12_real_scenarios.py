# -*- coding: utf-8 -*-
"""P12-04: five real scientific Agent scenarios.

These are not template-planning fixtures.  Each scenario produces a real artifact
under the output directory (metrics/predictions/JSON) and records the concrete
failure or recovery.  The planner comparison is reported separately because an
LLM arm without an authorized endpoint must be marked BLOCKED, not faked.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from agent.contracts import AgentError  # noqa: E402
from agent.generic_eval import load_task, run_task  # noqa: E402
from agent.planner import plan_task  # noqa: E402
from tools.compare_models import score  # noqa: E402

ROOT = HERE
RAG = os.path.join(ROOT, "examples", "ragtruth_generic")
RAG_TASKS = os.path.join(RAG, "generic_tasks.json")
CANTO_A = os.path.join(ROOT, "examples", "canto_selection_controlled", "probs_g05v4_yue.jsonl")
CANTO_B = os.path.join(ROOT, "examples", "canto_selection_controlled", "probs_s4500_s17_yue.jsonl")


def _load_jsonl(path):
    with open(path, encoding="utf-8-sig") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def _details(rows):
    out = []
    for r in rows:
        order, probs = r.get("order") or [], r.get("probs") or []
        if not order or not probs:
            continue
        rank = sorted(zip(order, probs), key=lambda kv: kv[1], reverse=True)
        out.append({"id": r.get("id"), "gold": r.get("gold"), "pred": rank[0][0],
                    "confidence": round(float(rank[0][1]), 6),
                    "correct": r.get("gold") is None or rank[0][0] == r.get("gold")})
    return out


def scenario_compare(out_dir):
    a = _load_jsonl(CANTO_A)
    b = _load_jsonl(CANTO_B)
    sa, sb = score(a), score(b)
    da, db = _details(a), _details(b)
    by_a = {x["id"]: x for x in da}
    degraded = []
    disagreements = []
    for row in db:
        other = by_a.get(row["id"])
        if other and other["pred"] != row["pred"]:
            disagreements.append({"id": row["id"], "gold": row["gold"],
                                  "model_a": other["pred"], "model_b": row["pred"],
                                  "a_correct": other["correct"], "b_correct": row["correct"]})
        if row["gold"] is not None and not row["correct"]:
            degraded.append(row)
    payload = {"scenario": "compare_degraded", "status": "COMPLETED",
               "inputs": {"model_a": os.path.relpath(CANTO_A, ROOT), "model_b": os.path.relpath(CANTO_B, ROOT)},
               "model_a": sa, "model_b": sb,
               "n_disagreements": len(disagreements),
               "disagreements_sample": disagreements[:10],
               "degraded_samples": degraded[:10], "artifacts": []}
    path = os.path.join(out_dir, "01_compare_degraded.json")
    _write(path, payload)
    payload["artifacts"].append(path)
    return payload


def scenario_historical(out_dir):
    run_dir = os.path.join(out_dir, "runs", "historical_ragtruth_cls")
    record = run_task(RAG_TASKS, "ragtruth_cls", out_dir=run_dir, confirm=True)
    historical_path = os.path.join(RAG, "runs", "ragtruth_cls", "metrics.json")
    historical = json.load(open(historical_path, encoding="utf-8-sig")) if os.path.isfile(historical_path) else None
    current = record["metrics"]
    delta = {}
    if historical:
        for key in ("accuracy", "macro_f1"):
            if historical.get(key) is not None and current.get(key) is not None:
                delta[key] = round(float(current[key]) - float(historical[key]), 6)
    payload = {"scenario": "historical_continuation", "status": "COMPLETED",
               "historical_metrics": os.path.relpath(historical_path, ROOT) if historical else None,
               "current_metrics": current, "delta": delta,
               "note": "same generic task rerun on the same real fixture; deterministic baseline, no training",
               "artifacts": [os.path.join(run_dir, "metrics.json"), os.path.join(run_dir, "run.json")]}
    path = os.path.join(out_dir, "02_historical_continuation.json")
    _write(path, payload)
    payload["artifacts"].append(path)
    return payload


def scenario_incompatible(out_dir):
    with tempfile.TemporaryDirectory() as tmp:
        bad = os.path.join(tmp, "claim_evidence_rows.jsonl")
        with open(bad, "w", encoding="utf-8", newline="\n") as fh:
            for i in range(4):
                fh.write(json.dumps({"id": "b%d" % i, "claim": "claim %d" % i,
                                     "evidence": "evidence %d" % i, "gold": i % 2}, ensure_ascii=False) + "\n")
        raw = json.load(open(RAG_TASKS, encoding="utf-8-sig"))
        task = raw["tasks"]["ragtruth_cls"]
        broken = dict(task)
        broken["dataset"] = bad
        broken["fields"] = {"id": "id", "text": "text", "context": "context", "label": "label"}
        broken_cfg = os.path.join(tmp, "broken_config.json")
        _write(broken_cfg, {"tasks": {"broken": broken}})
        detected = []
        loaded = load_task(broken_cfg, "broken")
        sample = _load_jsonl(bad)[0]
        for name, field in loaded["fields"].items():
            if field not in sample:
                detected.append({"field": name, "expected": field, "available": sorted(sample)})
        fixed = dict(broken)
        fixed["fields"] = {"id": "id", "text": "claim", "context": "evidence", "label": "gold"}
        fixed_cfg = os.path.join(tmp, "fixed_config.json")
        _write(fixed_cfg, {"tasks": {"fixed": fixed}})
        run_dir = os.path.join(out_dir, "runs", "incompatible_fixed")
        record = run_task(fixed_cfg, "fixed", out_dir=run_dir, confirm=True)
        payload = {"scenario": "data_format_incompatible", "status": "RECOVERED",
                   "detected": detected,
                   "proposed_fix": {"fields": fixed["fields"],
                                    "reason": "claim/evidence/gold columns need explicit field mapping"},
                   "fixed_run": record["metrics"],
                   "artifacts": [os.path.join(run_dir, "metrics.json"), os.path.join(run_dir, "run.json")]}
    path = os.path.join(out_dir, "03_data_format_incompatible.json")
    _write(path, payload)
    payload["artifacts"].append(path)
    return payload


def scenario_failure_recovery(out_dir):
    with tempfile.TemporaryDirectory() as tmp:
        raw = json.load(open(RAG_TASKS, encoding="utf-8-sig"))
        broken = json.loads(json.dumps(raw["tasks"]["ragtruth_cls"]))
        broken["dataset"] = os.path.join(RAG, "ragtruth_generic_dev.jsonl")
        broken["adapter"] = {"type": "precomputed", "name": "missing-model",
                             "predictions": os.path.join(tmp, "does_not_exist.jsonl")}
        broken_cfg = os.path.join(tmp, "broken.json")
        _write(broken_cfg, {"tasks": {"broken": broken}})
        failure = None
        try:
            run_task(broken_cfg, "broken", out_dir=os.path.join(out_dir, "runs", "failure_before"),
                     confirm=True)
        except Exception as exc:
            failure = "%s: %s" % (type(exc).__name__, exc)
        fixed = json.loads(json.dumps(broken))
        fixed["adapter"] = {"type": "builtin", "name": "lexical_overlap_classifier",
                            "params": {"threshold": 0.6}}
        fixed_cfg = os.path.join(tmp, "fixed.json")
        _write(fixed_cfg, {"tasks": {"fixed": fixed}})
        run_dir = os.path.join(out_dir, "runs", "failure_after")
        recovered = run_task(fixed_cfg, "fixed", out_dir=run_dir, confirm=True)
        payload = {"scenario": "failure_recovery", "status": "RECOVERED" if failure and recovered else "FAILED",
                   "failure": failure, "recovery": {"adapter": "lexical_overlap_classifier",
                                                    "metrics": recovered["metrics"]},
                   "artifacts": [os.path.join(run_dir, "metrics.json"), os.path.join(run_dir, "run.json")]}
    path = os.path.join(out_dir, "04_failure_recovery.json")
    _write(path, payload)
    payload["artifacts"].append(path)
    return payload


def _planner_cfg(tmp):
    data = os.path.join(RAG, "ragtruth_generic_dev.jsonl")
    model_dir = os.path.join(ROOT, "examples", "p11_model")
    cfg = {
        "models": {
            "m1": {"path": model_dir, "task": "relation_eval", "authorization": {"approved": True, "scope": "p12_scenario"}},
            "m2": {"path": model_dir, "task": "relation_eval", "authorization": {"approved": True, "scope": "p12_scenario"}},
        },
        "datasets": {"dev": data, "broken": data},
        "allowed_roots": [os.path.join(ROOT, "examples")],
        "data_roots": [RAG],
        "runs_root": os.path.join(tmp, "runs"),
    }
    path = os.path.join(tmp, "planner_config.json")
    _write(path, cfg)
    return path


def scenario_goal_change(out_dir):
    with tempfile.TemporaryDirectory() as tmp:
        cfg_path = _planner_cfg(tmp)
        cfg = json.load(open(cfg_path, encoding="utf-8"))
        initial = plan_task("用 m1 在 dev 上做三态评测", planner="rule", cfg=cfg)
        changed = plan_task("比较 m1 和 m2 在 dev 上，只看 supports/refutes", planner="rule", cfg=cfg)
        # Real execution of both generic tasks after the goal change (the plan
        # change is from relation_eval to compare; execution uses local fixtures).
        run_cls = run_task(RAG_TASKS, "ragtruth_cls", out_dir=os.path.join(out_dir, "runs", "goal_cls"),
                           confirm=True)
        run_span = run_task(RAG_TASKS, "ragtruth_span", out_dir=os.path.join(out_dir, "runs", "goal_span"),
                            confirm=True)
        compare_a = score(_load_jsonl(CANTO_A))
        compare_b = score(_load_jsonl(CANTO_B))
        payload = {"scenario": "goal_change_replan", "status": "COMPLETED",
                   "initial_plan": {"task": initial.get("task"), "model": initial.get("model_id"),
                                    "dataset": initial.get("dataset"), "labels": initial.get("labels")},
                   "changed_plan": {"task": changed.get("task"), "models": [m.get("name") for m in changed.get("models") or []],
                                    "dataset": changed.get("dataset"), "labels": changed.get("labels")},
                   "executed_after_change": {"classification": run_cls["metrics"],
                                             "character_span": run_span["metrics"],
                                             "comparison": {"model_a": compare_a, "model_b": compare_b}},
                   "artifacts": [os.path.join(out_dir, "runs", "goal_cls", "metrics.json"),
                                 os.path.join(out_dir, "runs", "goal_span", "metrics.json")]}
    path = os.path.join(out_dir, "05_goal_change_replan.json")
    _write(path, payload)
    payload["artifacts"].append(path)
    return payload


def planner_comparison(out_dir):
    with tempfile.TemporaryDirectory() as tmp:
        cfg_path = _planner_cfg(tmp)
        cfg = json.load(open(cfg_path, encoding="utf-8"))
        texts = ["比较 m1 和 m2 在 dev 上", "用 m1 在 dev 上做三态评测",
                 "检查 broken 数据质量", "用 m1 在 dev 上做关系评测",
                 "用 m1 在 dev 上做三态评测"]
        arms = {}
        for planner in ("rule", "auto", "llm"):
            rows = []
            for text in texts:
                started = time.perf_counter()
                try:
                    plan = plan_task(text, planner=planner, cfg=cfg)
                    rows.append({"text": text, "ok": True, "task": plan.get("task"),
                                 "planner": plan.get("planner"),
                                 "planner_kind": plan.get("planner_kind"),
                                 "llm_calls": plan.get("llm_calls", 0),
                                 "latency_s": round(time.perf_counter() - started, 4)})
                except Exception as exc:
                    rows.append({"text": text, "ok": False, "error": "%s: %s" % (type(exc).__name__, exc),
                                 "latency_s": round(time.perf_counter() - started, 4)})
            arms[planner] = rows
        if all(not r["ok"] for r in arms["llm"]):
            arms["llm"] = {"status": "BLOCKED_NO_AUTHORIZED_LLM_ENDPOINT", "rows": arms["llm"]}
        payload = {"scenario": "planner_fair_comparison", "status": "COMPLETED",
                   "note": "rule and auto run offline; llm is blocked if no endpoint is authorized; auto reports rule_fallback with llm_calls=0",
                   "arms": arms}
    path = os.path.join(out_dir, "06_planner_comparison.json")
    _write(path, payload)
    return payload


def _write(path, obj):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=2)
        fh.write("\n")


def run_all(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    results = [scenario_compare(out_dir), scenario_historical(out_dir), scenario_incompatible(out_dir),
               scenario_failure_recovery(out_dir), scenario_goal_change(out_dir), planner_comparison(out_dir)]
    payload = {"schema": "yuejian.p12_real_scenarios.v1", "status": "COMPLETED",
               "out_dir": os.path.abspath(out_dir), "scenarios": results}
    path = os.path.join(out_dir, "scenarios.json")
    _write(path, payload)
    md = ["# P12 real Agent scenarios", "",
          "Generated: %s" % time.strftime("%Y-%m-%dT%H:%M:%S"), "",
          "| scenario | status | artifact |", "|---|---|---|"]
    for item in results:
        md.append("| %s | %s | %s |" % (item["scenario"], item.get("status"),
                                         item.get("artifacts", [""])[0] if item.get("artifacts") else ""))
    with open(os.path.join(out_dir, "scenario_report.md"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(md) + "\n")
    return payload


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args(argv)
    result = run_all(args.out_dir)
    print(json.dumps({"status": result["status"], "out_dir": result["out_dir"],
                      "n_scenarios": len(result["scenarios"])}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
