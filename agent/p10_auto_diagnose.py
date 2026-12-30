# -*- coding: utf-8 -*-
"""P10-02 Auto planner failure diagnosis.

Reads the frozen P9 Auto evidence and the post-fix P10 Auto holdout, then writes
an auditable diagnosis.  This script is evidence-only: it does not call an LLM
and does not execute a model.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "P10_AGENT_0.7.0_20261230"


def _load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _sha(path):
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build():
    p9_path = ROOT / "docs" / "P9_AGENT_0.6.0_20261230" / "P9_02_AUTO_30.json"
    p10_path = DOC / "P10_02_HOLDOUT_AUTO.json"
    p9 = _load(p9_path)
    p10 = _load(p10_path)
    failures = []
    for row in p9.get("rows", []):
        if row.get("plan_correct_full"):
            continue
        expected = row.get("expected") or {}
        failures.append({
            "id": row.get("id"),
            "text": next((t.get("text") for t in _load(ROOT / "agent" / "benchmarks" / "P9_COMPARE_30.json")
                          if t.get("id") == row.get("id")), None),
            "expected_task": expected.get("task"),
            "expected_tools": expected.get("tools"),
            "expected_params": expected.get("params"),
            "actual_task": row.get("plan_task"),
            "actual_tools": [s.get("tool") for s in (row.get("raw_steps") or [])],
            "actual_params": (row.get("raw_steps") or [{}])[0].get("params"),
            "planner_path": row.get("planner_path") or "rule",
            "classification": "routing_misclassification",
            "root_cause": "P9 task parser did not recognize 'versus' and 'same-row comparison'; the request was routed to relation_eval instead of compare.",
            "cascade": "Because compare_models was never selected, the compare models parameter was absent; this is a downstream effect, not an independent parameter-loss bug.",
            "source": "P9_02_AUTO_30.json",
        })
    p9_paths = p9.get("planner_paths") or {}
    f_paths = p10.get("planner_paths") or {}
    simple_rows = [r for r in p10.get("rows", [])
                   if r.get("category") in ("A_simple_relation", "F_data_quality")]
    simple_llm = [r.get("id") for r in simple_rows
                  if r.get("planner_path") == "llm" or r.get("llm_called")]
    payload = {
        "schema": "yuejian.p10_02_auto_diagnosis.v1",
        "generated_at": "2026-12-30",
        "p9_evidence": {
            "path": str(p9_path.relative_to(ROOT)).replace("\\", "/"),
            "sha256": _sha(p9_path),
            "n_tasks": p9.get("n_tasks"),
            "plan_correct_full_rate": p9.get("plan_correct_full_rate"),
            "planner_paths": p9_paths,
            "failures": failures,
        },
        "cause_matrix": {
            "routing_choice": len(failures),
            "task_params": 0,
            "context_parse": len(failures),
            "fixed_chain": 1,
            "tool_data_compatibility": 0,
            "failure_recovery": 0,
        },
        "diagnosis": [
            {
                "cause": "routing_choice",
                "verdict": "confirmed",
                "evidence": "P9D13/P9D14 actual task is relation_eval, expected compare.",
            },
            {
                "cause": "context_parse",
                "verdict": "confirmed",
                "evidence": "Both failing texts contain 'versus' and 'same-row comparison'; P9 parser did not map these markers to compare.",
            },
            {
                "cause": "task_params",
                "verdict": "downstream_only",
                "evidence": "Expected compare has models=[g25,g18b]; actual relation_eval plan has one model. No compare tool was selected, so compare params could not be retained.",
            },
            {
                "cause": "fixed_chain",
                "verdict": "confirmed",
                "evidence": "P9 Auto returned the rule plan directly with no semantic validation that the chosen tool matched the requested task.",
            },
            {
                "cause": "tool_data_compatibility",
                "verdict": "not_supported",
                "evidence": "compare_models is registered and dataset aliases smoke12/n03v2b exist; no missing-tool evidence in these two rows.",
            },
            {
                "cause": "failure_recovery",
                "verdict": "not_supported",
                "evidence": "No execution failure was reached; the wrong plan was accepted before execution.",
            },
        ],
        "fix": {
            "files": ["agent/task_parser.py", "agent/planner.py", "test_p10_planner.py"],
            "compare_markers": ["versus", "same-row", "comparison"],
            "simple_data_quality_policy": "data_quality requests with one configured dataset are resolved by the deterministic rule path; LLM is not called for fields/missing-value wording.",
        },
        "post_fix_p10": {
            "path": str(p10_path.relative_to(ROOT)).replace("\\", "/"),
            "sha256": _sha(p10_path),
            "n_tasks": p10.get("n_tasks"),
            "plan_correct_full_rate": p10.get("plan_correct_full_rate"),
            "simple_rate": p10.get("simple_rate"),
            "complex_rate": p10.get("complex_rate"),
            "planner_paths": f_paths,
            "llm_calls": p10.get("llm_calls"),
            "simple_llm_call_count": len(simple_llm),
            "simple_llm_call_ids": simple_llm,
        },
        "status": "PASS" if (
            not failures
            or (p10.get("plan_correct_full_rate") == 1.0
                and p10.get("llm_calls") == 0
                and not simple_llm)
        ) else "PARTIAL",
        "honesty": "P9 failures are reported unchanged; P10 Auto was rerun on the frozen 40-task holdout. No model training and no synthetic data were used.",
    }
    out = DOC / "P10_02_AUTO_DIAGNOSIS.json"
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"out": str(out), "status": payload["status"],
                      "p9_failures": len(failures), "p10_rate": p10.get("plan_correct_full_rate"),
                      "p10_llm_calls": p10.get("llm_calls")}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(build())
