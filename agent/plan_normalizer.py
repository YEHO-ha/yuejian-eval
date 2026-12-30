# -*- coding: utf-8 -*-
"""Canonical plan/task-spec normalization for the Evaluation Agent.

P8 failures showed two recurring data-shape problems:

* a compare plan could carry its two models in ``steps[0].params.models`` while
  top-level ``spec.models`` stayed empty, so the contract rejected it before
  execution;
* a later conversation turn could rely on a model/dataset selected in an
  earlier turn, but the parser only saw the last turn text.

This module normalizes those cases before the public task contract and the
executor security checks run.  It never invents a model, dataset, label or
filesystem path: when a required value is genuinely absent it raises an
``AgentError`` whose message asks for clarification.
"""
from __future__ import annotations

import copy

from .config import load_config
from .contracts import AgentError, validate_task_spec
from .model_registry import resolve_model


_CONTEXT_KEYS = ("task", "model_id", "model_path", "dataset", "labels",
                 "max_length", "device", "positive_label", "models")


def _iter_steps(spec):
    steps = spec.get("steps")
    return steps if isinstance(steps, list) else []


def _model_items(models):
    """Flatten a model list that may contain aliases, paths or {name,path} objects."""
    items = []
    for entry in models or []:
        if isinstance(entry, dict):
            ref = (entry.get("path") or entry.get("model_path") or
                   entry.get("name") or entry.get("model_id") or entry.get("alias"))
            name = entry.get("name") or entry.get("alias") or entry.get("model_id")
            items.append((ref, name))
        else:
            items.append((entry, entry))
    return items


def normalize_models(models, cfg=None):
    """Resolve model entries to ``[{"name": alias, "path": real_path}]``.

    Order is preserved.  Exact duplicate aliases are removed, but two different
    models with the same display name are kept so the caller can reject them
    explicitly rather than silently dropping a model.
    """
    cfg = cfg or load_config()
    out = []
    seen = set()
    for ref, name in _model_items(models):
        if not ref:
            raise AgentError("compare model entry has no name/path")
        entry = resolve_model(ref, cfg)
        alias = str(name or entry.get("alias") or ref).strip().lower()
        path = entry["path"]
        key = (alias, path)
        if key in seen:
            continue
        seen.add(key)
        out.append({"name": alias, "path": path})
    return out


def _first_step_param(steps, tool, key):
    for step in steps:
        if step.get("tool") == tool:
            value = (step.get("params") or {}).get(key)
            if value:
                return value
    return None


def apply_context(spec, context):
    """Fill only missing keys from an explicit previous-turn context.

    Context is an already confirmed TaskSpec.  We do not apply implicit global
    defaults, and the current turn always wins when it specifies a value.
    """
    out = copy.deepcopy(spec)
    context = context or {}
    for key in _CONTEXT_KEYS:
        if out.get(key) in (None, "", []) and context.get(key) not in (None, "", []):
            out[key] = copy.deepcopy(context[key])
    if out.get("task") in (None, "") and context.get("task"):
        out["task"] = context["task"]
    return out


def normalize_task_spec(spec, cfg=None, context=None):
    """Return a normalized, validated TaskSpec ready for preflight.

    The function is deliberately pure with respect to its input.  It performs
    the P9-01 fixes (compare model promotion, context inheritance, model alias
    canonicalization) but leaves real path/security checks to the executor.
    """
    if not isinstance(spec, dict):
        raise AgentError("task spec must be a JSON object")
    cfg = cfg or load_config()
    out = apply_context(copy.deepcopy(spec), context)
    task = str(out.get("task") or "").strip()
    steps = _iter_steps(out)

    if task == "compare":
        models = out.get("models")
        if not models:
            models = _first_step_param(steps, "compare_models", "models")
        if not models:
            raise AgentError("compare needs at least two models; please name two configured model aliases")
        out["models"] = normalize_models(models, cfg)
        if len(out["models"]) < 2:
            raise AgentError("compare needs at least two distinct models; please name two configured aliases")
        if not out.get("dataset"):
            dataset = _first_step_param(steps, "compare_models", "dataset")
            if dataset:
                out["dataset"] = dataset
        # A contract-level LLM test may exercise a model-only compare shell.
        # Execution still rejects a missing dataset in _validate_security(), so
        # we do not invent a dataset here.
        out.setdefault("labels", ["supports", "refutes", "insufficient"])
        out.setdefault("max_length", 384)
        out.setdefault("device", "cuda")
    elif task in ("relation_eval", "span_eval"):
        ref = out.get("model_id") or out.get("model_path")
        if not ref:
            raise AgentError("%s needs a configured model; please name one" % task)
        model = resolve_model(ref, cfg)
        out["model_id"] = model.get("alias") or out.get("model_id")
        out["model_path"] = model["path"]
        if not out.get("dataset"):
            raise AgentError("%s needs a dataset; please name a configured dataset" % task)
        out.setdefault("labels", ["supports", "refutes", "insufficient"] if task == "relation_eval" else None)
        out.setdefault("max_length", 384 if task == "relation_eval" else 2048)
        out.setdefault("device", "cuda")
        if task == "span_eval":
            out.setdefault("positive_label", 1)
        if task == "relation_eval" and len(out.get("labels") or []) == 2:
            # A two-label request is executed by the frozen three-label engine,
            # then projected externally.  Do not pass two labels to the CLI.
            out["label_projection"] = {
                "kind": "binary",
                "allowed_labels": ["supports", "refutes"],
                "excluded_gold": ["insufficient"],
                "engine_labels": ["supports", "refutes", "insufficient"],
            }
    elif task == "data_quality":
        if not out.get("dataset"):
            raise AgentError("data_quality needs a dataset")
    elif task == "diagnose":
        if not out.get("report_path"):
            raise AgentError("diagnose needs a report_path")

    # If a compare plan's step was authored with a different task, keep the
    # top-level task authoritative and make the mismatch visible here.
    for step in steps:
        tool = step.get("tool")
        if task == "compare" and tool in ("relation_eval", "span_eval"):
            raise AgentError("task/tool mismatch: top-level task is compare but a step uses %s" % tool)
        if task in ("relation_eval", "span_eval") and tool == "compare_models":
            raise AgentError("task/tool mismatch: top-level task is %s but a step uses compare_models" % task)

    return validate_task_spec(out)


def plan_from_context(context, text=None, cfg=None):
    """Build a deterministic plan from an explicit prior context.

    Used by the conversation runner when the final turn is elliptical (for
    example "换成 n03v2b 再比一次，模型不变").  It never guesses a missing
    model or dataset; it only reuses values already present in ``context``.
    """
    context = copy.deepcopy(context or {})
    if not context:
        raise AgentError("context is empty; cannot infer a task")
    if text:
        context["source_text"] = text
    spec = normalize_task_spec(context, cfg=cfg)
    spec["source_text"] = text or context.get("source_text") or ""
    return spec
