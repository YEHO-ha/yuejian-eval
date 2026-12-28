# -*- coding: utf-8 -*-
"""Deterministic natural-language task understanding for the Evaluation Agent.

No LLM is required. The parser extracts only explicit facts (task, model, dataset,
metric, limits); anything missing raises AgentError so the agent asks for clarification
instead of guessing.
"""
from __future__ import annotations

import os
import re

from .contracts import AgentError, validate_task_spec
from .model_registry import resolve_model

DATASET_ALIASES = {
    "dev2": "/tmp/yj_soft/evalgen/nat_tristate_dev2_softfull.jsonl",
    "dev2_raw": "/tmp/yj_soft/evalgen/nat_tristate_dev2.jsonl",
    "dev2_strat240": "/tmp/yj_soft/evalgen/nat_tristate_dev2_strat240.jsonl",
    "cfever_test": "/tmp/yj_soft/evalgen/cfever_nat_test_softfull.jsonl",
    "n03v2": "/tmp/yj_soft/evalgen/devN03v2.jsonl",
    "n03v1": "/tmp/yj_soft/evalgen/devN03v1.jsonl",
    "n03v2b": "/tmp/yj_soft/evalgen/devN03v2b.jsonl",
}

_PATH_RE = re.compile(r"((?:[A-Za-z]:[\\/]|/)[^\s，,。；;]+?\.jsonl)")
_DATASET_KV_RE = re.compile(r"(?:数据集|数据|dataset)\s*[=:：]\s*([^\s，,。；;]+)")
_MODEL_KV_RE = re.compile(r"(?:模型|model)\s*[=:：]\s*([^\s，,。；;]+)")
_OUTPUT_RE = re.compile(r"(?:输出到|输出目录|output(?:\s+dir)?)\s*[=:：]?\s*([^\s，,。；;]+)")


def _target_task(text):
    t = text.lower()
    if any(x in t for x in ("span", "字符", "定位", "片段")):
        return "span_eval"
    if any(x in t for x in ("对比", "比较", "compare")):
        return "compare"
    if any(x in t for x in ("只诊断", "诊断报告", "diagnose")):
        return "diagnose"
    return "relation_eval"


def _extract_model(text):
    for token in re.findall(r"[A-Za-z][A-Za-z0-9_-]*", text):
        key = token.lower()
        if key in ("g25", "g330", "h0", "l24"):
            return key
    m = _MODEL_KV_RE.search(text)
    if m:
        return m.group(1)
    for token in re.findall(r"[A-Za-z][A-Za-z0-9_-]*", text):
        if token.lower().startswith(("g25", "g330", "h0", "l24")):
            return token.lower()
    return None


def _extract_dataset(text):
    m = _PATH_RE.search(text)
    if m:
        return m.group(1)
    m = _DATASET_KV_RE.search(text)
    if m:
        raw = m.group(1)
        return DATASET_ALIASES.get(raw.lower(), raw)
    for name in DATASET_ALIASES:
        if re.search(r"(?<![A-Za-z0-9_])" + re.escape(name) + r"(?![A-Za-z0-9_])", text, re.IGNORECASE):
            return DATASET_ALIASES[name]
    return None


def _extract_output(text):
    m = _OUTPUT_RE.search(text)
    return m.group(1) if m else "agent_runs"


def parse_task(text):
    if not isinstance(text, str) or not text.strip():
        raise AgentError("empty task description")
    task = _target_task(text)
    model_ref = _extract_model(text)
    dataset = _extract_dataset(text)
    if task in ("relation_eval", "span_eval"):
        if not model_ref:
            raise AgentError("cannot determine model; say e.g. '用 g330 ...'")
        model = resolve_model(model_ref)
        if not dataset:
            raise AgentError("cannot determine dataset; say e.g. '在 dev2 上' or dataset=/path.jsonl")
        labels = ["supports", "refutes", "insufficient"] if task == "relation_eval" else None
        spec = {
            "task": task,
            "model_id": model.get("alias") or model_ref,
            "model_path": model["path"],
            "dataset": dataset,
            "labels": labels,
            "max_length": 384 if task == "relation_eval" else 2048,
            "device": "cuda",
            "positive_label": 1 if task == "span_eval" else None,
            "output_dir": _extract_output(text),
            "source_text": text,
            "plan": ["relation_eval", "diagnose", "report"] if task == "relation_eval"
                    else ["span_infer", "span_eval", "report"],
            "requires_confirmation": True,
        }
        return validate_task_spec(spec)
    if task == "compare":
        # A comparison needs explicit probability dumps; refuse to guess them.
        raise AgentError("compare needs explicit models and probability files; use a task spec file")
    if task == "diagnose":
        m = _PATH_RE.search(text)
        if not m:
            raise AgentError("diagnose needs an explicit report JSON path")
        return validate_task_spec({"task": "diagnose", "report_path": m.group(1),
                                   "source_text": text, "plan": ["diagnose", "report"],
                                   "requires_confirmation": False})
    raise AgentError("unsupported task")
