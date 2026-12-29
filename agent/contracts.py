# -*- coding: utf-8 -*-
"""Task/result contracts for the Evaluation Agent.

The agent is intentionally read-only with respect to the frozen evaluation engine.
All task specs are JSON-serializable and all execution results carry provenance.
"""
from __future__ import annotations

import copy

TASK_TYPES = ("relation_eval", "span_eval", "compare", "diagnose", "data_quality")
RELATION_LABELS = ["supports", "refutes", "insufficient"]


class AgentError(ValueError):
    """A user-facing agent error (never a traceback success)."""


def default_constraints():
    return {
        "no_training": True,
        "no_data_deletion": True,
        "no_external_network": True,
        "no_engine_modification": True,
        "no_auto_publish": True,
    }


def validate_task_spec(spec):
    if not isinstance(spec, dict):
        raise AgentError("task spec must be a JSON object")
    task = str(spec.get("task") or "").strip()
    if task not in TASK_TYPES:
        raise AgentError("unsupported task %r; expected one of %s" % (task, list(TASK_TYPES)))
    if task in ("relation_eval", "span_eval"):
        if not (spec.get("model_path") or spec.get("model_id")):
            raise AgentError("%s needs model_path or configured model_id" % task)
        if not spec.get("dataset"):
            raise AgentError("%s needs dataset" % task)
    if task == "compare":
        models = spec.get("models")
        if not isinstance(models, list) or len(models) < 2:
            raise AgentError("compare needs at least two models")
    if task == "diagnose":
        if not spec.get("report_path"):
            raise AgentError("diagnose needs report_path")
    if task == "data_quality":
        if not spec.get("dataset"):
            raise AgentError("data_quality needs dataset")
    constraints = dict(default_constraints())
    constraints.update(spec.get("constraints") or {})
    for key in ("no_training", "no_data_deletion", "no_external_network",
                "no_engine_modification", "no_auto_publish"):
        if constraints.get(key) is not True:
            raise AgentError("constraint %s must be true" % key)
    out = copy.deepcopy(spec)
    out["task"] = task
    out["constraints"] = constraints
    if task == "relation_eval":
        labels = out.get("labels") or RELATION_LABELS
        if not isinstance(labels, list) or len(labels) not in (2, 3) or len(set(labels)) != len(labels):
            raise AgentError("relation labels must be 2 or 3 distinct names")
        out["labels"] = labels
        out.setdefault("max_length", 384)
        out.setdefault("device", "cuda")
    if task == "span_eval":
        out.setdefault("max_length", 2048)
        out.setdefault("device", "cuda")
        out.setdefault("positive_label", 1)
    out.setdefault("requires_confirmation", True)
    return out


def validate_run_record(record):
    required = ("run_id", "status", "task", "command", "exit_code",
                "engine_sha_before", "engine_sha_after")
    if not isinstance(record, dict):
        raise AgentError("run record must be an object")
    missing = [k for k in required if k not in record]
    if missing:
        raise AgentError("run record missing: %s" % missing)
    if record["status"] not in ("completed", "failed", "planned"):
        raise AgentError("invalid run status %r" % record["status"])
    return record
