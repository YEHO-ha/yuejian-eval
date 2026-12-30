# -*- coding: utf-8 -*-
"""Assemble P9 evidence records from measured artifacts only."""
from __future__ import annotations

import hashlib
import json
import os

from agent import __version__ as agent_version
from agent.dataset_adapters import capability_matrix
from agent.model_adapters import adapter_matrix
from agent.plugins import default_registry
from agent.studio_ui import STUDIO_HTML
from agent.task_wizard import build_wizard

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "docs", "P9_AGENT_0.6.0_20261230")


def _read(path, default=None):
    if not os.path.isfile(path):
        return default
    with open(path, encoding="utf-8-sig") as fh:
        return json.load(fh)


def _write(name, data):
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, name)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    return path


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def p9_01():
    rows = []
    for name in ("p9_01/P9_01_RERUN_RULE.json", "p9_01/P9_01_RERUN_4B.json"):
        data = _read(os.path.join(OUT, name), {})
        for row in data.get("rows", []):
            rows.append({"id": row.get("id"), "planner": row.get("planner"),
                         "plan_task": row.get("plan_task"),
                         "plan_correct_full": row.get("plan_correct_full"),
                         "execute_status": (row.get("execute_result") or {}).get("status"),
                         "execute_completed": (row.get("execute_result") or {}).get("completed"),
                         "error": row.get("error")})
    return {"schema": "yuejian.p9_01_repair.v1", "agent_version": agent_version,
            "n_expected": 10, "n_rerun": len(rows),
            "n_completed": sum(1 for r in rows if r["execute_completed"]),
            "all_ten_repaired": len(rows) == 10 and all(r["execute_completed"] for r in rows),
            "rows": rows,
            "fixes": ["compare models promoted from steps[0].params.models",
                      "binary relation projection through the full three-label engine",
                      "conversation context inheritance for model/dataset/labels",
                      "task/tool mismatch rejected explicitly",
                      "LLM compare guard when fewer than two models are named"]}


def p9_02():
    result = {}
    for name in ("P9_02_RULE.json", "P9_02_4B_30.json", "P9_02_AUTO_30.json",
                 "P9_02_4B.json", "P9_02_AUTO.json"):
        data = _read(os.path.join(OUT, name))
        if data:
            result[name] = {k: data.get(k) for k in
                            ("planner", "n_tasks", "plan_tasks", "plan_correct_full_rate",
                             "simple_n", "simple_rate", "complex_n", "complex_rate",
                             "behavior_correct", "execution_completion_rate")}
    return {"schema": "yuejian.p9_02_planner.v1", "agent_version": agent_version,
            "challenge": "agent/benchmarks/P9_CHALLENGE_120.json",
            "fair_compare_set": "agent/benchmarks/P9_COMPARE_30.json",
            "targets": {"simple_planning": 0.90, "complex_planning": 0.60,
                        "legal_task_completion": 0.85},
            "legal_real_completion": {"status": "BLOCKED",
                                      "reason": "no real authorized legal dataset or legal task execution available in this environment; no synthetic substitute"},
            "results": result}


def p9_03():
    reg = default_registry()
    return {"schema": "yuejian.p9_03_plugins.v1", "agent_version": agent_version,
            "validation": reg.validate(),
            "plugins": reg.list(),
            "independent_test_files": ["test_p9_plugins.py", "test_p9_adapters.py"]}


def p9_04():
    return {"schema": "yuejian.p9_04_adapters.v1", "agent_version": agent_version,
            "dataset_formats": capability_matrix(),
            "model_adapters": adapter_matrix(),
            "policy": "external predictions need no GPU; custom Python code is blocked by default"}


def p9_07():
    cfg = {"datasets": {"demo": os.path.join(ROOT, "data", "demo-a.jsonl")},
           "models": {}, "runs_root": os.path.join(ROOT, "agent_runs_p9"), "project": "p9"}
    wizard = build_wizard("demo", task="data_quality", cfg=cfg)
    pages = ["home", "agent", "datasets", "models", "plan", "running", "results",
             "compare", "errors", "memory", "export", "settings", "plugins", "wizard"]
    return {"schema": "yuejian.p9_07_studio.v1", "agent_version": agent_version,
            "pages": pages, "page_count": len(pages),
            "html_sha256": hashlib.sha256(STUDIO_HTML.encode("utf-8")).hexdigest(),
            "plugin_manager": True, "task_wizard": True,
            "wizard_sample": wizard}


def main():
    paths = []
    paths.append(_write("P9_01_REPAIR.json", p9_01()))
    paths.append(_write("P9_02_PLANNER.json", p9_02()))
    paths.append(_write("P9_03_PLUGINS.json", p9_03()))
    paths.append(_write("P9_04_ADAPTERS.json", p9_04()))
    paths.append(_write("P9_07_STUDIO.json", p9_07()))
    print("\n".join(paths))


if __name__ == "__main__":
    main()
