# -*- coding: utf-8 -*-
"""Deterministic natural-language task understanding (offline fallback).

This is deliberately a rule parser, not an LLM planner.  It extracts only
explicit facts and asks for clarification when a required fact is missing.  Model
and dataset aliases come from the local config; no internal server path is
hard-coded here.
"""
from __future__ import annotations

import os
import re

from .config import dataset_aliases, load_config
from .contracts import AgentError, validate_task_spec
from .model_registry import resolve_model

_PATH_RE = re.compile(r"((?:[A-Za-z]:[\\/]|/)[^\s，,。；;]+?\.(?:jsonl|json))")
_DATASET_KV_RE = re.compile(r"(?:数据集|数据|dataset)\s*[=:：]\s*([^\s，,。；;]+)")
_MODEL_KV_RE = re.compile(r"(?:模型|model)\s*[=:：]\s*([^\s，,。；;]+)")
_OUTPUT_RE = re.compile(r"(?:输出到|输出目录|output(?:\s+dir)?)\s*[=:：]?\s*([^\s，,。；;]+)")


def _target_task(text):
    t = text.lower()
    if any(x in t for x in ("数据质量", "质量检查", "数据集质量", "质量审计", "标签分布",
                            "唯一性", "缺失字段", "完整性检查", "字段质量", "data quality", "dataset quality",
                            "data audit", "數據質量", "數據品質", "資料品質", "质量", "質量")):
        return "data_quality"
    if any(x in t for x in ("span", "字符", "片段")):
        return "span_eval"
    if any(x in t for x in ("对比", "比较", "compare")):
        return "compare"
    if any(x in t for x in ("关系", "三态", "三類", "三分类", "分類", "分类", "relation", "classif")):
        return "relation_eval"
    if any(x in t for x in ("只诊断", "diagnose")):
        return "diagnose"
    return "relation_eval"


def _extract_model(text, cfg=None):
    names = {name.lower() for name in (cfg or load_config()).get("models", {})}
    for token in re.findall(r"[A-Za-z][A-Za-z0-9_-]*", text):
        if token.lower() in names:
            return token.lower()
    m = _MODEL_KV_RE.search(text)
    if m:
        return m.group(1)
    return None


def _extract_dataset(text, cfg=None):
    m = _PATH_RE.search(text)
    if m:
        return m.group(1)
    m = _DATASET_KV_RE.search(text)
    if m:
        raw = m.group(1)
        return (cfg or load_config()).get("datasets", {}).get(raw.lower(), raw)
    aliases = dataset_aliases(cfg)
    for name in aliases:
        if re.search(r"(?<![A-Za-z0-9_])" + re.escape(name) + r"(?![A-Za-z0-9_])", text, re.IGNORECASE):
            return aliases[name]
    return None


def _extract_output(text):
    m = _OUTPUT_RE.search(text)
    return m.group(1) if m else "agent_runs"


def parse_task(text, cfg=None):
    if not isinstance(text, str) or not text.strip():
        raise AgentError("empty task description")
    cfg = cfg or load_config()
    task = _target_task(text)
    model_ref = _extract_model(text, cfg)
    dataset = _extract_dataset(text, cfg)
    if task in ("relation_eval", "span_eval"):
        if not model_ref:
            raise AgentError("cannot determine configured model; say e.g. '用 g330 ...'")
        model = resolve_model(model_ref, cfg)
        if model.get("task") and model.get("task") != task:
            raise AgentError("model %s is configured for %s, not %s" % (model_ref, model.get("task"), task))
        if not dataset:
            raise AgentError("cannot determine dataset; say e.g. '在 dev2 上' or dataset=/path.jsonl")
        labels = ["supports", "refutes", "insufficient"] if task == "relation_eval" else None
        binary_hint = bool(re.search(r"二分类|binary|两类|兩類|supports\s*(?:/|和|与|、)\s*refutes", text, re.IGNORECASE))
        trinary_hint = bool(re.search(r"三分类|三分類|三态|三態|three-way|trinary|insufficient", text, re.IGNORECASE))
        if task == "relation_eval" and binary_hint and not trinary_hint:
            labels = ["supports", "refutes"]
        spec = {
            "task": task,
            "model_id": model.get("alias") or model_ref,
            "model_path": model["path"],
            "dataset": dataset,
            "labels": labels,
            "max_length": 384 if task == "relation_eval" else 2048,
            "device": "cuda",
            "positive_label": 1 if task == "span_eval" else None,
            "requested_output": _extract_output(text),
            "source_text": text,
            "plan": ["relation_eval", "diagnose", "report"] if task == "relation_eval"
                    else ["span_infer", "span_eval", "report"],
            "requires_confirmation": True,
        }
        return validate_task_spec(spec)
    if task == "compare":
        names = {name.lower() for name in (cfg or load_config()).get("models", {})}
        found = []
        for token in re.findall(r"[A-Za-z][A-Za-z0-9_-]*", text):
            key = token.lower()
            if key in names and key not in found:
                found.append(key)
        dataset = _extract_dataset(text, cfg)
        if len(found) < 2:
            raise AgentError("compare needs at least two configured model aliases")
        if not dataset:
            raise AgentError("compare needs a dataset alias or .jsonl path")
        return validate_task_spec({"task": "compare", "dataset": dataset,
                                   "models": [{"name": n, "path": n} for n in found],
                                   "labels": ["supports", "refutes", "insufficient"],
                                   "max_length": 384, "device": "cuda",
                                   "source_text": text, "plan": ["compare_models"],
                                   "requires_confirmation": True})
    if task == "data_quality":
        if not dataset:
            raise AgentError("data_quality needs a dataset alias or .jsonl path")
        return validate_task_spec({"task": "data_quality", "dataset": dataset,
                                   "source_text": text, "plan": ["inspect_dataset"],
                                   "requires_confirmation": True})
    if task == "diagnose":
        m = _PATH_RE.search(text)
        if not m:
            raise AgentError("diagnose needs an explicit report JSON path")
        return validate_task_spec({"task": "diagnose", "report_path": m.group(1),
                                   "source_text": text, "plan": ["diagnose", "report"],
                                   "requires_confirmation": False})
    raise AgentError("unsupported task")
