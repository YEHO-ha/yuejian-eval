# -*- coding: utf-8 -*-
"""Unified tool inventory and hierarchical tool selection for Agent 0.4.

The 120 files under ``tools/`` are research/engineering tools, not automatically
callable by an LLM.  This module records every one of them, while the planner
only sees the small, explicitly audited ``agent_tools`` subset after retrieval.
"""
from __future__ import annotations

import ast
import json
import os
import re
from pathlib import Path

from .contracts import AgentError

REPO_ROOT = Path(__file__).resolve().parents[1]
TOOLS_DIR = REPO_ROOT / "tools"
INVENTORY_PATH = Path(__file__).resolve().parent / "tool_inventory.json"

# Only these tools may be emitted by a planner and executed by the Agent.
AGENT_TOOLS = {
    "relation_eval": {
        "purpose": "run frozen yuejian_eval.py relation evaluation",
        "input_schema": {"model_id": "configured alias", "dataset": "configured alias or path",
                         "labels": "2 or 3 labels", "max_length": "int", "device": "cuda|cpu"},
        "output_schema": {"report": "report.json", "predictions": "predictions.jsonl"},
        "preconditions": ["model authorized", "dataset under data_roots", "frozen engine matches"],
        "risk_level": "local_model_read",
        "dependencies": ["yuejian_eval.py"],
        "resource_need": {"gpu": True, "cpu": True, "max_seconds": 3600},
        "entrypoint": "python yuejian_eval.py",
    },
    "span_infer": {
        "purpose": "run frozen character-span inference",
        "input_schema": {"model_id": "configured alias", "dataset": "configured alias or path",
                         "max_length": "int", "device": "cuda|cpu", "positive_label": "int"},
        "output_schema": {"predictions": "span_predictions.jsonl"},
        "preconditions": ["model authorized", "dataset under data_roots", "frozen engine matches"],
        "risk_level": "local_model_read",
        "dependencies": ["agent.span_runner", "span_backend.py"],
        "resource_need": {"gpu": True, "cpu": True, "max_seconds": 7200},
        "entrypoint": "python -m agent.span_runner",
    },
    "span_eval": {
        "purpose": "character-span metrics from gold and predictions",
        "input_schema": {"gold": "jsonl", "pred": "jsonl"},
        "output_schema": {"metrics": "span_metrics.json", "markdown": "span_report.md"},
        "preconditions": ["gold readable", "pred readable"],
        "risk_level": "read_only",
        "dependencies": ["tools/span_eval.py"],
        "resource_need": {"gpu": False, "cpu": True, "max_seconds": 120},
        "entrypoint": "python tools/span_eval.py",
    },
    "diagnose": {
        "purpose": "read report items and compute error slices",
        "input_schema": {"report_path": "report.json"},
        "output_schema": {"diagnosis": "diagnosis.json"},
        "preconditions": ["report readable"],
        "risk_level": "read_only",
        "dependencies": ["agent.diagnose"],
        "resource_need": {"gpu": False, "cpu": True, "max_seconds": 60},
        "entrypoint": "python -m agent.cli diagnose",
    },
    "report": {
        "purpose": "render markdown from raw run and diagnosis",
        "input_schema": {"run_dir": "directory"},
        "output_schema": {"report": "agent_report.md"},
        "preconditions": ["run.json readable"],
        "risk_level": "run_dir_write",
        "dependencies": ["agent.report"],
        "resource_need": {"gpu": False, "cpu": True, "max_seconds": 30},
        "entrypoint": "python -m agent.cli report",
    },
    "compare_models": {
        "purpose": "compare configured relation models on one dataset",
        "input_schema": {"models": "two or more name/path pairs", "dataset": "jsonl"},
        "output_schema": {"compare": "compare.json"},
        "preconditions": ["at least two authorized models", "dataset readable"],
        "risk_level": "local_model_read",
        "dependencies": ["agent.compare_runner", "tools/compare_models.py"],
        "resource_need": {"gpu": True, "cpu": True, "max_seconds": 7200},
        "entrypoint": "python -m agent.compare_runner",
    },
    "inspect_model": {
        "purpose": "read-only model path and config check",
        "input_schema": {"model_id": "configured alias"},
        "output_schema": {"inspection": "model metadata"},
        "preconditions": ["model configured"],
        "risk_level": "read_only",
        "dependencies": ["agent.model_registry"],
        "resource_need": {"gpu": False, "cpu": True, "max_seconds": 10},
        "entrypoint": "agent.model_registry",
    },
    "inspect_dataset": {
        "purpose": "read-only dataset shape and label check",
        "input_schema": {"dataset": "configured alias or path"},
        "output_schema": {"inspection": "dataset metadata"},
        "preconditions": ["dataset under data_roots"],
        "risk_level": "read_only",
        "dependencies": ["agent.data_quality"],
        "resource_need": {"gpu": False, "cpu": True, "max_seconds": 30},
        "entrypoint": "agent.data_quality",
    },
    "data_quality": {
        "purpose": "deterministic dataset quality check",
        "input_schema": {"dataset": "configured alias or path"},
        "output_schema": {"quality": "data_quality.json"},
        "preconditions": ["dataset under data_roots"],
        "risk_level": "read_only",
        "dependencies": ["agent.data_quality_runner"],
        "resource_need": {"gpu": False, "cpu": True, "max_seconds": 60},
        "entrypoint": "python -m agent.data_quality_runner",
    },
}

_TASK_DEFAULT_TOOLS = {
    "relation_eval": ["relation_eval", "diagnose", "report"],
    "span_eval": ["span_infer", "span_eval", "report"],
    "compare": ["compare_models"],
    "data_quality": ["data_quality"],
    "diagnose": ["diagnose", "report"],
}


def _first_docstring(path):
    try:
        tree = ast.parse(path.read_text(encoding="utf-8-sig"))
    except (OSError, SyntaxError):
        return ""
    doc = ast.get_docstring(tree) or ""
    return doc.strip().splitlines()[0].strip() if doc.strip() else ""


def _argparse_flags(path):
    text = path.read_text(encoding="utf-8-sig")
    flags = sorted(set(re.findall(r"add_argument\(\s*['\"](--[A-Za-z0-9_-]+)", text)))
    return flags


def _risk(name, text):
    lowered = (name + " " + text).lower()
    if any(x in lowered for x in ("delete", "remove", "purge", "archive_sweep", "cleanup")):
        return "destructive"
    if any(x in lowered for x in ("train", "fine_tune", "finetune", "ab_seeds", "stress_build")):
        return "training"
    if any(x in lowered for x in ("http", "download", "network", "api_backend")):
        return "network"
    if any(x in lowered for x in ("model", "eval", "infer", "predict", "probe")):
        return "local_model_read"
    return "run_dir_write" if any(x in lowered for x in ("report", "write", "dump")) else "read_only"


def build_inventory():
    """Scan tools/*.py (excluding __init__.py) and attach audited agent tools."""
    if not TOOLS_DIR.is_dir():
        raise AgentError("tools directory not found: %s" % TOOLS_DIR)
    entries = []
    for path in sorted(TOOLS_DIR.glob("*.py")):
        if path.name == "__init__.py":
            continue
        name = path.stem
        purpose = _first_docstring(path) or ("tool module %s" % name)
        entries.append({
            "tool_id": name,
            "module": "tools/%s.py" % name,
            "purpose": purpose,
            "input_schema": {"argv_flags": _argparse_flags(path)},
            "output_schema": {"kind": "stdout_or_file"},
            "preconditions": ["local file access only", "explicit CLI arguments"],
            "risk_level": _risk(name, purpose),
            "dependencies": [],
            "resource_need": {"gpu": False, "cpu": True},
            "entrypoint": "python tools/%s.py" % name,
            "callable_by_agent": False,
            "notes": "inventory entry; not exposed to LLM unless separately audited",
        })
    agent_entries = []
    for name, spec in sorted(AGENT_TOOLS.items()):
        item = dict(spec)
        item.update({"tool_id": name, "module": "agent", "callable_by_agent": True,
                     "notes": "audited Agent tool"})
        agent_entries.append(item)
    return {
        "schema_version": "1.0",
        "existing_tool_count": len(entries),
        "agent_tool_count": len(agent_entries),
        "tools": entries,
        "agent_tools": agent_entries,
    }


def write_inventory(path=None):
    path = Path(path or INVENTORY_PATH)
    data = build_inventory()
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    return data


def load_inventory():
    if not INVENTORY_PATH.is_file():
        return build_inventory()
    with open(INVENTORY_PATH, encoding="utf-8-sig") as fh:
        return json.load(fh)


def validate_inventory(data=None):
    data = data or load_inventory()
    tools = data.get("tools") or []
    agent_tools = data.get("agent_tools") or []
    if len(tools) < 120:
        raise AgentError("tool inventory must preserve at least 120 existing tools, got %d" % len(tools))
    ids = [str(t.get("tool_id")) for t in tools]
    if len(ids) != len(set(ids)):
        raise AgentError("tool inventory has duplicate tool_id")
    required = ("purpose", "input_schema", "output_schema", "preconditions", "risk_level",
                "dependencies", "resource_need", "callable_by_agent")
    for item in tools + agent_tools:
        missing = [key for key in required if key not in item]
        if missing:
            raise AgentError("tool %s missing fields: %s" % (item.get("tool_id"), missing))
        if item.get("risk_level") not in ("read_only", "run_dir_write", "local_model_read",
                                          "network", "training", "destructive"):
            raise AgentError("tool %s has invalid risk_level" % item.get("tool_id"))
    if {str(t.get("tool_id")) for t in agent_tools} != set(AGENT_TOOLS):
        raise AgentError("agent tool set does not match audited allowlist")
    return True


def tool_catalog():
    """Backward-compatible small catalog used by existing planner validation."""
    return {name: {
        "description": spec["purpose"],
        "training": spec["risk_level"] == "training",
        "network": spec["risk_level"] == "network",
        "writes": "run_dir",
    } for name, spec in AGENT_TOOLS.items()}


def assert_agent_tool(name):
    if name not in AGENT_TOOLS:
        raise AgentError("tool not allowed for Agent execution: %s" % name)


def _score(item, text, task_type):
    text_l = (text or "").lower()
    hay = ("%s %s %s" % (item.get("tool_id", ""), item.get("purpose", ""),
                         " ".join(item.get("notes", "") if isinstance(item.get("notes"), list) else [str(item.get("notes", ""))]))).lower()
    score = 0
    if task_type:
        if item.get("tool_id") in _TASK_DEFAULT_TOOLS.get(task_type, []):
            score += 10
        if task_type.lower() in hay:
            score += 3
    for token in re.findall(r"[A-Za-z][A-Za-z0-9_-]{2,}|[\u4e00-\u9fff]{2,}", text_l):
        if token in hay:
            score += 1
    return score


def select_tools(text, task_type=None, k=8, include_noncallable=False):
    """Return at most k tool cards, never the full 120-item inventory."""
    data = load_inventory()
    candidates = list(data.get("agent_tools") or [])
    if include_noncallable:
        candidates += list(data.get("tools") or [])
    else:
        candidates = [x for x in candidates if x.get("callable_by_agent")]
    ranked = sorted(candidates, key=lambda x: (-_score(x, text, task_type), str(x.get("tool_id"))))
    # Always include the task's audited defaults, then fill by relevance.
    out, seen = [], set()
    for name in _TASK_DEFAULT_TOOLS.get(task_type or "", []):
        for item in ranked:
            if item.get("tool_id") == name and name not in seen:
                out.append(item)
                seen.add(name)
    for item in ranked:
        if len(out) >= int(k):
            break
        if item.get("tool_id") not in seen:
            out.append(item)
            seen.add(item.get("tool_id"))
    return out[:max(1, int(k))]


def render_tool_cards(items):
    lines = []
    for item in items:
        lines.append("- tool_id: %s\n  purpose: %s\n  input: %s\n  output: %s\n  risk: %s" % (
            item.get("tool_id"), item.get("purpose"), item.get("input_schema"),
            item.get("output_schema"), item.get("risk_level")))
    return "\n".join(lines)


if __name__ == "__main__":
    data = write_inventory()
    print(json.dumps({"existing_tool_count": data["existing_tool_count"],
                      "agent_tool_count": data["agent_tool_count"]}, ensure_ascii=False))
