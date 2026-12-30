# -*- coding: utf-8 -*-
"""P11-5: multi-turn Agent tasks with a fair rule/auto comparison.

The benchmark records only what the planner actually returns.  It does not call a
model unless the normal planner path is configured and authorized; without an
LLM the `auto` planner honestly reports its offline fallback.
"""
from __future__ import annotations

import json
import os

from .contracts import AgentError
from .planner import plan_conversation


def _suffix(value):
    if value is None:
        return None
    return os.path.basename(str(value)).replace(".jsonl", "")


def _actual(plan):
    return {
        "task": plan.get("task"),
        "model": plan.get("model_id"),
        "models": [m.get("name") for m in (plan.get("models") or []) if isinstance(m, dict)],
        "dataset": _suffix(plan.get("dataset")),
        "labels": list(plan.get("labels") or []) if plan.get("labels") else None,
        "status": plan.get("status") or "plan",
    }


def _matches(actual, expected):
    checks = {}
    for key, want in (expected or {}).items():
        got = actual.get(key)
        if key in ("dataset",):
            got = _suffix(got)
        if key in ("models",):
            checks[key] = list(got or []) == list(want or [])
        else:
            checks[key] = got == want
    return checks


def run_cases(cases, planner="rule", cfg=None):
    results = []
    for case in cases or []:
        turns = case.get("turns") or ([case["text"]] if case.get("text") else [])
        try:
            plan = plan_conversation(turns, planner=planner, cfg=cfg)
            actual = _actual(plan)
            checks = _matches(actual, case.get("expected") or {})
            results.append({"id": case.get("id"), "turns": turns,
                            "expected": case.get("expected") or {}, "actual": actual,
                            "checks": checks, "passed": all(checks.values()) if checks else None,
                            "planner": plan.get("planner")})
        except AgentError as exc:
            results.append({"id": case.get("id"), "turns": turns,
                            "expected": case.get("expected") or {}, "actual": None,
                            "checks": {}, "passed": False, "error": str(exc)})
    n = len(results)
    passed = sum(1 for r in results if r.get("passed"))
    return {"planner": planner, "n": n, "passed": passed,
            "pass_rate": (passed / float(n)) if n else None, "results": results}


def compare(cases, cfg=None):
    return {name: run_cases(cases, planner=name, cfg=cfg) for name in ("rule", "auto")}


def load_cases(path):
    if not os.path.isfile(path):
        raise AgentError("multiturn cases not found: %s" % path)
    with open(path, encoding="utf-8-sig") as fh:
        data = json.load(fh)
    if isinstance(data, dict):
        data = data.get("cases") or []
    if not isinstance(data, list) or not data:
        raise AgentError("multiturn cases must be a non-empty list")
    return data


def run_file(path, cfg=None, out_path=None):
    payload = compare(load_cases(path), cfg=cfg)
    payload["schema"] = "yuejian.p11_multiturn.v1"
    payload["cases"] = path
    if out_path:
        os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
        with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
    return payload
