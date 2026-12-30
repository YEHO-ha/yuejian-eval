# -*- coding: utf-8 -*-
"""Structured planning contracts for Agent 0.6 (P9-02).

The planner is not allowed to invent missing critical values.  This module keeps
the machine-readable intent/graph contract separate from the legacy TaskSpec so
old P8 plans remain readable while P9 can validate a plan before execution.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field, asdict
from typing import Any, Dict, List, Optional

from .contracts import AgentError

PLAN_SCHEMA_VERSION = "0.6.0"
INTENT_FIELDS = ("task", "model_id", "models", "dataset", "labels", "report_path",
                 "requested_outputs", "constraints")


@dataclass
class StructuredIntent:
    task: Optional[str] = None
    model_id: Optional[str] = None
    models: List[Any] = field(default_factory=list)
    dataset: Optional[str] = None
    labels: List[str] = field(default_factory=list)
    report_path: Optional[str] = None
    requested_outputs: List[str] = field(default_factory=list)
    constraints: Dict[str, bool] = field(default_factory=dict)
    missing_fields: List[str] = field(default_factory=list)
    confidence: Optional[float] = None

    def to_dict(self):
        return asdict(self)


def from_task_spec(spec):
    """Create a structured intent from a validated/legacy TaskSpec."""
    spec = spec or {}
    labels = spec.get("labels") or []
    return StructuredIntent(
        task=spec.get("task"),
        model_id=spec.get("model_id"),
        models=copy.deepcopy(spec.get("models") or []),
        dataset=spec.get("dataset"),
        labels=list(labels) if isinstance(labels, (list, tuple)) else [],
        report_path=spec.get("report_path"),
        requested_outputs=list(spec.get("requested_outputs") or []),
        constraints=copy.deepcopy(spec.get("constraints") or {}),
        confidence=spec.get("confidence"),
    )


def missing_required(intent):
    """Return critical fields missing for the declared task."""
    task = intent.get("task") if isinstance(intent, dict) else intent.task
    get = (lambda key: intent.get(key)) if isinstance(intent, dict) else (lambda key: getattr(intent, key))
    missing = []
    if task in ("relation_eval", "span_eval"):
        if not (get("model_id") or get("models")):
            missing.append("model")
        if not get("dataset"):
            missing.append("dataset")
    elif task == "compare":
        models = get("models") or []
        if len(models) < 2:
            missing.append("two_models")
        if not get("dataset"):
            missing.append("dataset")
    elif task == "data_quality":
        if not get("dataset"):
            missing.append("dataset")
    elif task == "diagnose":
        if not get("report_path"):
            missing.append("report_path")
    elif not task:
        missing.append("task")
    return missing


def build_intent(spec):
    intent = from_task_spec(spec)
    intent.missing_fields = missing_required(intent)
    return intent.to_dict()


def validate_intent(intent):
    if not isinstance(intent, dict):
        raise AgentError("intent must be an object")
    task = intent.get("task")
    if not task:
        raise AgentError("clarification required: missing task")
    missing = missing_required(intent)
    if missing:
        raise AgentError("clarification required: missing %s; refusing to invent it" % ", ".join(missing))
    return intent


def build_task_graph(spec):
    """Return a dependency graph view over an existing plan's steps."""
    steps = spec.get("steps") or []
    nodes = []
    for step in steps:
        nodes.append({
            "id": str(step.get("id")),
            "tool": step.get("tool"),
            "depends_on": list(step.get("depends_on") or []),
            "params": copy.deepcopy(step.get("params") or {}),
            "permissions": list(step.get("permissions") or ["read_only", "run_dir_write"]),
            "budget": copy.deepcopy(step.get("budget") or {}),
        })
    return {"version": PLAN_SCHEMA_VERSION, "nodes": nodes}


def attach_structured_plan(spec, planner_kind="rule"):
    """Add structured intent and graph metadata without changing legacy fields."""
    out = copy.deepcopy(spec)
    out["plan_schema_version"] = PLAN_SCHEMA_VERSION
    out["structured_intent"] = build_intent(out)
    out["task_graph"] = build_task_graph(out)
    out.setdefault("plan_validation", {})
    out["plan_validation"]["intent_complete"] = not out["structured_intent"]["missing_fields"]
    out["plan_validation"]["planner_kind"] = planner_kind
    return out
