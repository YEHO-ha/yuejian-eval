# -*- coding: utf-8 -*-
"""Pluggable task planner with an explicit offline rule fallback.

The rule planner is deterministic and is always available.  A real LLM planner
is intentionally not claimed: it is only considered verified when a configured,
authorized endpoint is present and an actual model call is made.  Without that,
the result is labelled ``rule_fallback_unverified`` and must not be described as
LLM planning.
"""
from __future__ import annotations

import os
import time

from .config import load_config
from .contracts import AgentError
from .data_quality import inspect_dataset
from .model_registry import resolve_model
from .replanner import propose_next
from .task_parser import parse_task


def steps_for(spec):
    task = spec.get("task")
    if task == "relation_eval":
        return [
            {"id": "relation_eval", "tool": "relation_eval", "depends_on": []},
            {"id": "diagnose", "tool": "diagnose", "depends_on": ["relation_eval"]},
            {"id": "report", "tool": "report", "depends_on": ["diagnose"]},
        ]
    if task == "span_eval":
        return [
            {"id": "span_infer", "tool": "span_infer", "depends_on": []},
            {"id": "span_eval", "tool": "span_eval", "depends_on": ["span_infer"]},
            {"id": "report", "tool": "report", "depends_on": ["span_eval"]},
        ]
    if task == "compare":
        return [{"id": "compare", "tool": "compare_models", "depends_on": []}]
    return []


def _enrich(spec, planner_kind, planner_status, reason=None):
    spec = dict(spec)
    spec["planner"] = {
        "kind": planner_kind,
        "status": planner_status,
        "llm_verified": False,
        "reason": reason or "no verified LLM backend configured; deterministic rule parser used",
    }
    spec["steps"] = steps_for(spec)
    spec["data_quality"] = inspect_dataset(spec.get("dataset"), spec.get("task"))
    spec["requires_confirmation"] = True
    spec["plan_version"] = "0.2.0"
    return spec


class RulePlanner:
    """Offline deterministic planner (the required fallback)."""

    name = "rule"

    def status(self):
        return {"available": True, "verified": False, "kind": "rule",
                "reason": "deterministic parser; not an LLM"}

    def plan(self, text, cfg=None):
        return _enrich(parse_task(text), "rule", "offline_rule",
                       "deterministic parser; not an LLM")


class LLMPlanner:
    """Optional planner shell.

    It does not silently fall back and it never pretends to be verified.  The
    actual call is intentionally gated on an explicitly configured endpoint and
    ``YJ_AGENT_ALLOW_LLM=1``; absent those conditions it reports unavailable.
    """

    name = "llm"

    def __init__(self, cfg=None):
        self.cfg = cfg or load_config()
        section = self.cfg.get("llm") or {}
        self.endpoint = section.get("endpoint") if isinstance(section, dict) else None
        self.model = section.get("model") if isinstance(section, dict) else None
        self.api_key_env = section.get("api_key_env") if isinstance(section, dict) else None
        self.authorized = bool(isinstance(section, dict) and section.get("authorized") is True)
        self.allow = os.environ.get("YJ_AGENT_ALLOW_LLM") == "1"

    def status(self):
        if not (self.endpoint and self.model and self.api_key_env):
            return {"available": False, "verified": False, "kind": "llm",
                    "reason": "no configured LLM endpoint/model/api_key_env"}
        if not self.authorized or not self.allow:
            return {"available": False, "verified": False, "kind": "llm",
                    "reason": "LLM endpoint is configured but not authorized for this run"}
        return {"available": True, "verified": False, "kind": "llm",
                "reason": "endpoint configured; a real verified call is required before claiming LLM results"}

    def plan(self, text, cfg=None):
        status = self.status()
        if not status["available"]:
            raise AgentError("LLM planner unavailable: %s" % status["reason"])
        # Deliberately not implemented as an untested network call.  A real
        # adapter must be wired and verified separately before returning a plan.
        raise AgentError("LLM planner requires a verified adapter; use rule fallback")


def planner_status(planner_name="auto", cfg=None):
    if planner_name == "rule":
        return RulePlanner().status()
    if planner_name == "llm":
        return LLMPlanner(cfg).status()
    return LLMPlanner(cfg).status() if (cfg or load_config()).get("llm") else RulePlanner().status()


def plan_task(text, planner="auto", cfg=None):
    """Return a structured TaskSpec plus planner/data-quality metadata."""
    if planner == "rule":
        return RulePlanner().plan(text, cfg)
    if planner == "llm":
        return LLMPlanner(cfg).plan(text, cfg)
    if planner != "auto":
        raise AgentError("unknown planner %r" % planner)
    # Auto: only use a real LLM if explicitly configured and verified; otherwise
    # make the fallback explicit in the artifact.
    llm = LLMPlanner(cfg)
    if llm.status().get("available"):
        try:
            return llm.plan(text, cfg)
        except AgentError:
            pass
    return _enrich(parse_task(text), "rule", "rule_fallback_unverified",
                   llm.status().get("reason"))


def plan_multi_models(text, models, dataset=None, task="relation_eval", cfg=None):
    """Plan one subtask per model, then a comparison dependency.

    This is a plan only.  Each subtask still needs the normal executor security
    checks and user confirmation before anything runs.
    """
    cfg = cfg or load_config()
    model_list = [str(m).strip() for m in (models or []) if str(m).strip()]
    if len(model_list) < 2:
        raise AgentError("multi-model planning needs at least two model aliases")
    if task not in ("relation_eval", "span_eval"):
        raise AgentError("multi-model planning supports relation_eval or span_eval")
    if not dataset:
        raise AgentError("multi-model planning needs a dataset path/alias")
    subtasks = []
    steps = []
    for i, alias in enumerate(model_list):
        entry = resolve_model(alias, cfg)
        if entry.get("task") and entry.get("task") != task:
            raise AgentError("model %s is configured for %s, not %s" % (alias, entry.get("task"), task))
        sub = {
            "task": task, "model_id": alias, "model_path": entry["path"], "dataset": dataset,
            "labels": ["supports", "refutes", "insufficient"] if task == "relation_eval" else None,
            "max_length": 384 if task == "relation_eval" else 2048,
            "device": "cuda", "positive_label": 1 if task == "span_eval" else None,
            "requires_confirmation": True,
        }
        subtasks.append(sub)
        sid = "model_%d_%s" % (i + 1, alias)
        steps.append({"id": sid, "tool": task, "depends_on": [], "model_id": alias})
    steps.append({"id": "compare_reports", "tool": "compare_models",
                  "depends_on": [s["id"] for s in steps]})
    out = {
        "task": "multi_model", "planner": {"kind": "rule_multi", "status": "offline_rule",
                                            "llm_verified": False,
                                            "reason": "deterministic multi-model decomposition; not an LLM"},
        "source_text": text, "subtasks": subtasks, "steps": steps,
        "data_quality": inspect_dataset(dataset, task), "requires_confirmation": True,
        "plan_version": "0.2.0",
    }
    validate_steps(steps)
    return out


def validate_steps(steps):
    ids = [s.get("id") for s in steps]
    if len(ids) != len(set(ids)):
        raise AgentError("plan contains duplicate step ids")
    seen = set()
    for step in steps:
        for dep in step.get("depends_on") or []:
            if dep not in ids or dep not in seen:
                raise AgentError("step %s has invalid/non-prior dependency %s" % (step.get("id"), dep))
        seen.add(step.get("id"))
    return True


def replan(spec, previous_result, diagnosis=None):
    """Adjust a plan from an intermediate result; execution still needs confirmation."""
    decision = propose_next(previous_result or {}, diagnosis)
    steps = steps_for(spec)
    actions = decision.get("actions") or []
    adjusted = list(steps)
    for action in actions:
        if action not in {s.get("tool") for s in adjusted}:
            adjusted.append({"id": action, "tool": action, "depends_on": []})
    return {"decision": decision.get("decision"), "reason": decision.get("reason"),
            "actions": actions, "steps": adjusted, "steps_valid": validate_steps(adjusted),
            "requires_confirmation": True}
