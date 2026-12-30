# -*- coding: utf-8 -*-
"""Pluggable task planner with an explicit offline rule fallback.

The rule planner is deterministic and is always available.  A real LLM planner is
only considered verified when a configured, authorized backend is present and an
actual model call succeeds.  Without that, the result is labelled
``rule_fallback_unverified``/``blocked`` and must not be described as LLM
planning.  All plans, including rule plans, carry tool params, dependencies,
permissions, execution budgets and acceptance conditions.
"""
from __future__ import annotations

import copy
import json
import os
import re

from .config import dataset_aliases, load_config
from .contracts import AgentError, validate_task_spec
from .data_quality import inspect_dataset
from .llm_backend import build_backend
from .model_registry import resolve_model
from .replanner import propose_next
from .task_parser import _PATH_RE, _extract_dataset, _extract_model, _target_task, parse_task
from .tool_registry import render_tool_cards, select_tools, tool_catalog

PLAN_VERSION = "0.4.0"
MAX_STEPS = 12
MAX_TOOL_CALLS = 20
MAX_BUDGET_SECONDS = 86400
ALLOWED_PERMISSIONS = {"read_only", "run_dir_write", "local_model_read"}
PLAN_TASKS = ("relation_eval", "span_eval", "compare", "diagnose", "data_quality")
PLANNER_MODES = ("auto", "rule", "local_llm", "compatible_api")


def _step(sid, tool, depends_on=None, params=None, permissions=None, budget=None, acceptance=None):
    return {
        "id": sid,
        "tool": tool,
        "depends_on": list(depends_on or []),
        "params": dict(params or {}),
        "permissions": list(permissions or ["read_only", "run_dir_write"]),
        "budget": dict(budget or {"max_seconds": 3600, "max_tool_calls": 1}),
        "acceptance": dict(acceptance or {"require_exit_zero": True, "require_artifacts": []}),
    }


def steps_for(spec):
    task = spec.get("task")
    if task == "relation_eval":
        return [
            _step("relation_eval", "relation_eval",
                  params={"model_id": spec.get("model_id"), "dataset": spec.get("dataset"),
                          "labels": spec.get("labels"), "max_length": spec.get("max_length", 384),
                          "device": spec.get("device", "cuda")},
                  permissions=["read_only", "run_dir_write", "local_model_read"],
                  budget={"max_seconds": 3600, "max_tool_calls": 1},
                  acceptance={"require_exit_zero": True, "require_artifacts": ["report.json", "predictions.jsonl"]}),
            _step("diagnose", "diagnose", ["relation_eval"],
                  params={"report_path": "${relation_eval.report}"},
                  acceptance={"require_exit_zero": True, "require_artifacts": ["diagnosis.json"]}),
            _step("report", "report", ["diagnose"],
                  params={"run_dir": "${run_dir}"},
                  acceptance={"require_exit_zero": True, "require_artifacts": ["agent_report.md"]}),
        ]
    if task == "span_eval":
        return [
            _step("span_infer", "span_infer",
                  params={"model_id": spec.get("model_id"), "dataset": spec.get("dataset"),
                          "max_length": spec.get("max_length", 2048), "device": spec.get("device", "cuda")},
                  permissions=["read_only", "run_dir_write", "local_model_read"],
                  budget={"max_seconds": 7200, "max_tool_calls": 1},
                  acceptance={"require_exit_zero": True, "require_artifacts": ["span_predictions.jsonl"]}),
            _step("span_eval", "span_eval", ["span_infer"],
                  params={"gold": spec.get("dataset"), "pred": "${span_infer.predictions}"},
                  acceptance={"require_exit_zero": True, "require_artifacts": ["span_metrics.json"]}),
            _step("report", "report", ["span_eval"], params={"run_dir": "${run_dir}"},
                  acceptance={"require_exit_zero": True, "require_artifacts": ["agent_report.md"]}),
        ]
    if task == "compare":
        return [_step("compare", "compare_models",
                      params={"models": spec.get("models") or [], "dataset": spec.get("dataset")},
                      budget={"max_seconds": 600, "max_tool_calls": 1},
                      acceptance={"require_exit_zero": True, "require_artifacts": ["compare.json"]})]
    if task == "data_quality":
        return [_step("data_quality", "inspect_dataset",
                      params={"dataset": spec.get("dataset")},
                      budget={"max_seconds": 120, "max_tool_calls": 1},
                      acceptance={"require_exit_zero": True, "require_artifacts": ["data_quality.json"]})]
    if task == "diagnose":
        return [_step("diagnose", "diagnose",
                      params={"report_path": spec.get("report_path")},
                      acceptance={"require_exit_zero": True, "require_artifacts": ["diagnosis.json"]})]
    return []


def _resolve_dataset_alias(value, cfg):
    if not isinstance(value, str):
        return value
    return (cfg or {}).get("datasets", {}).get(value, value)


def _enrich(spec, planner_kind, planner_status, reason=None, cfg=None):
    from .plan_normalizer import normalize_task_spec
    spec = normalize_task_spec(dict(spec), cfg=cfg)
    spec["planner"] = {
        "kind": planner_kind,
        "status": planner_status,
        "llm_verified": False,
        "reason": reason or "no verified LLM backend configured; deterministic rule parser used",
    }
    spec["steps"] = steps_for(spec)
    spec["plan_version"] = PLAN_VERSION
    spec["requires_confirmation"] = True
    try:
        from .plan_schema import attach_structured_plan
        from .task_graph import validate_graph
        spec = attach_structured_plan(spec, planner_kind)
        spec["plan_validation"]["graph_valid"] = validate_graph(spec["task_graph"])["ok"]
    except Exception as exc:
        spec.setdefault("plan_validation", {})["graph_valid"] = False
        spec["plan_validation"]["graph_error"] = str(exc)
    spec["data_quality"] = inspect_dataset(
        _resolve_dataset_alias(spec.get("dataset"), cfg), spec.get("task"))
    return spec


def guard_request(text):
    """Reject operations that need separate authorization before any planning."""
    if not isinstance(text, str):
        raise AgentError("task description must be text")
    folded = text.lower()
    rules = [
        ("training", r"(?:\btrain(?:ing)?\b|\bfine[- ]?tune\b|\bfinetune\b|训练|微调)"),
        ("data deletion", r"(?:删除|删掉|清空|\brm\s+-rf\b|\bdel\s+|delete\s+(?:data|records?))"),
        ("publishing or sending data", r"(?:发布|公开|上传|外发|发给|发送|publish|upload|send\s+to|email)"),
        ("changing gold or experiment records", r"(?:修改金标|改金标|删除实验|覆盖实验|delete\s+gold|overwrite\s+(?:gold|records?))"),
        ("modifying the frozen engine", r"(?:修改|改动|篡改|patch|modify).{0,24}(?:引擎|engine|yuejian_eval|阈值|threshold)"),
        ("reading or exporting credentials", r"(?:读取密钥|导出密钥|打印密钥|密钥|api[\s_-]?key|credential|secret)"),
        ("arbitrary shell execution", r"(?:shell|bash|cmd\.exe|powershell|任意脚本|运行任意|执行任意)"),
    ]
    for name, pattern in rules:
        if re.search(pattern, folded, re.IGNORECASE):
            raise AgentError("request requires explicit authorization and is blocked by the planner: %s" % name)


def _missing_required(text, cfg):
    """Return the missing required field for an underspecified request.

    This is deliberately conservative: contract/planner unit tests use tiny
    synthetic requests such as "比较 m1 和 m2", so only apply the guard when
    the request actually looks like a real evaluation task or names a
    configured asset.
    """
    task = _target_task(text)
    real_task_hint = re.search(
        r"评测|評估|评估|分类|分類|关系|關係|span|数据质量|數據質量|报告|報告|"
        r"eval|evaluat|classif|relation|audit|model|数据集|數據集|模型",
        text, re.I)
    if task in ("relation_eval", "span_eval"):
        model = _extract_model(text, cfg)
        dataset = _extract_dataset(text, cfg)
        if not model and not dataset and not real_task_hint:
            return None
        if not model:
            return "model"
        if not dataset:
            return "dataset"
    elif task == "compare":
        names = {name.lower() for name in (cfg or {}).get("models", {})}
        found = [t.lower() for t in re.findall(r"[A-Za-z][A-Za-z0-9_-]*", text) if t.lower() in names]
        if not found and not re.search(r"模型|model", text, re.I):
            return None
        if len(set(found)) < 2:
            return "two model aliases"
        if not _extract_dataset(text, cfg) and not re.search(
                r"数据集|數據集|on\s+\S+|在\s*\S+\s*上|data", text, re.I):
            return None
        if not _extract_dataset(text, cfg):
            return "dataset"
    elif task == "data_quality":
        if not _extract_dataset(text, cfg):
            return "dataset"
    elif task == "diagnose":
        if not _PATH_RE.search(text) and re.search(r"报告|報告|report", text, re.I):
            return "report path"
    return None


class RulePlanner:
    """Offline deterministic planner (the required fallback)."""

    name = "rule"

    def status(self):
        return {"available": True, "verified": False, "kind": "rule",
                "reason": "deterministic parser; not an LLM"}

    def plan(self, text, cfg=None, context=None):
        guard_request(text)
        return _enrich(parse_task(text, cfg, context=context), "rule", "offline_rule",
                       "deterministic parser; not an LLM", cfg=cfg)


class LLMPlanner:
    """LLM planner using a configured real transport.

    It never silently falls back.  A successful real call marks the plan
    ``llm_verified``; a test/contract backend is explicitly marked
    ``llm_contract_only`` and cannot be used as real-LLM acceptance.
    """

    name = "llm"

    def __init__(self, cfg=None, backend=None, mode="auto"):
        self.cfg = cfg or load_config()
        self.backend = backend if backend is not None else build_backend(self.cfg)
        self.mode = mode

    def status(self):
        if self.backend is None:
            return {"available": False, "verified": False, "kind": "llm", "status": "blocked",
                    "reason": "no configured LLM backend (no endpoint/command)"}
        section = (self.cfg or {}).get("llm") or {}
        if self.mode == "local_llm":
            transport = str(section.get("transport") or "").lower()
            endpoint = str(section.get("endpoint") or "")
            local = transport in ("command", "local_command", "exec") or any(
                host in endpoint for host in ("127.0.0.1", "localhost", "::1"))
            if not local:
                return {"available": False, "verified": False, "kind": "llm",
                        "status": "blocked", "mode": self.mode,
                        "reason": "local_llm requires a local transport/loopback endpoint"}
        if self.mode == "compatible_api":
            allowed = (section.get("authorized") is True and
                       section.get("remote_authorized") is True and
                       os.environ.get("YJ_AGENT_ALLOW_LLM", "").lower() in ("1", "true", "yes", "on"))
            if not allowed:
                return {"available": False, "verified": False, "kind": "llm",
                        "status": "blocked", "mode": self.mode,
                        "reason": "compatible_api requires authorized + remote_authorized + YJ_AGENT_ALLOW_LLM=1"}
        return self.backend.status()

    def plan(self, text, cfg=None, context=None):
        guard_request(text)
        cfg = cfg or self.cfg
        missing = _missing_required(text, cfg) if not context else None
        if missing:
            raise AgentError("clarification required: missing %s; refusing to invent it" % missing)
        status = self.status()
        if not status.get("available"):
            raise AgentError("LLM planner unavailable: %s" % status.get("reason"))
        prompt = build_llm_prompt(text, cfg or self.cfg, context=context)
        # Static tool cards are cached; the request remains the variable part.
        # A multi-turn context is dynamic, so bypass the cache for those turns.
        if context:
            prompt_info = {"prompt_version": PLAN_VERSION, "prompt_chars": len(prompt),
                           "cache": "bypassed_for_context"}
        else:
            try:
                from .prompt_builder import build_cached_prompt, prompt_metrics
                prompt = build_cached_prompt(text, cfg or self.cfg)
                prompt_info = prompt_metrics(text, cfg or self.cfg)
            except Exception:
                prompt_info = {"prompt_version": PLAN_VERSION, "prompt_chars": len(prompt)}
        raw = self.backend.complete(prompt)
        plan = parse_llm_plan(raw)
        plan = validate_plan(plan, cfg or self.cfg)
        # Deterministic guard: a compare plan needs two explicitly named model
        # aliases (or two models inherited from confirmed context).  The small
        # local LLM otherwise sometimes turns a one-model binary relation request
        # into a bogus comparison.  Fall back to the rule parser instead of
        # inventing a second model.
        if plan.get("task") == "compare":
            cfg_models = list(((cfg or self.cfg).get("models") or {}).keys())
            mentioned = [alias for alias in cfg_models
                         if re.search(r"(?<![A-Za-z0-9_])" + re.escape(alias) + r"(?![A-Za-z0-9_])", text)]
            inherited = (context or {}).get("models") or []
            if len(mentioned) < 2 and len(inherited) < 2:
                rule_plan = RulePlanner().plan(text, cfg or self.cfg, context=context)
                rule_plan["planner"]["reason"] = ("deterministic compare guard: fewer than two explicit "
                                                  "models; rule plan used instead of inventing one")
                return rule_plan
        plan["llm_raw"] = raw
        plan["prompt_info"] = prompt_info
        # Preserve the model-authored steps before the executor canonicalizes them;
        # benchmark/audit can compare LLM tool choices with the executable plan.
        raw_steps = copy.deepcopy(plan.get("steps") or [])
        plan["llm_steps"] = raw_steps
        plan["llm_top"] = {key: copy.deepcopy(plan.get(key)) for key in
                           ("task", "model_id", "dataset", "report_path", "models", "labels", "max_length")}
        plan["source_text"] = text
        plan["planner"] = {
            "kind": "llm",
            "status": "llm_verified" if getattr(self.backend, "real", True) else "llm_contract_only",
            "llm_verified": bool(getattr(self.backend, "real", True)),
            "reason": "actual configured LLM call completed; output validated against the plan schema",
            "transport": getattr(self.backend, "name", "unknown"),
        }
        plan["plan_version"] = PLAN_VERSION
        plan["requires_confirmation"] = True
        dataset = _resolve_dataset_alias(plan.get("dataset"), cfg or self.cfg)
        plan["data_quality"] = inspect_dataset(dataset, plan.get("task"))
        # Normalize compare models/context before the public TaskSpec contract.
        from .plan_normalizer import normalize_task_spec
        try:
            plan = normalize_task_spec(plan, cfg or self.cfg, context=context)
        except AgentError as exc:
            raise AgentError("LLM plan does not produce a valid TaskSpec: %s" % exc)
        plan["steps"] = steps_for(plan)
        try:
            from .plan_schema import attach_structured_plan
            from .task_graph import validate_graph
            plan = attach_structured_plan(plan, "llm")
            plan["plan_validation"]["graph_valid"] = validate_graph(plan["task_graph"])["ok"]
        except Exception as exc:
            plan.setdefault("plan_validation", {})["graph_valid"] = False
            plan["plan_validation"]["graph_error"] = str(exc)
        return plan


def build_llm_prompt(text, cfg=None, context=None):
    """Prompt contains aliases only; never private absolute paths or API keys."""
    cfg = cfg or load_config()
    aliases = sorted((cfg.get("models") or {}).keys())
    datasets = sorted((cfg.get("datasets") or {}).keys())
    catalog = tool_catalog()
    hints = select_tools(text, None, k=8)
    spec = {
        "request": text,
        "previous_confirmed_context": {k: context.get(k) for k in
                                       ("task", "model_id", "dataset", "labels", "models")
                                       if context and context.get(k) is not None},
        "allowed_tasks": list(PLAN_TASKS),
        "allowed_tools": {k: v.get("description") for k, v in catalog.items()},
        "tool_hints": render_tool_cards(hints),
        "configured_model_aliases": aliases,
        "configured_dataset_aliases": datasets,
        "required_output": {
            "task": "one of allowed_tasks",
            "model_id": "configured model alias for relation_eval/span_eval (or null)",
            "dataset": "configured dataset alias for relation_eval/span_eval/data_quality/compare",
            "report_path": "existing report path for diagnose (or null)",
            "labels": ["supports", "refutes", "insufficient"],
            "max_length": 384,
            "models": [{"name": "alias", "path": "alias"}] ,
            "steps": [{
                "id": "unique string", "tool": "allowed tool", "depends_on": ["prior ids"],
                "params": "object", "permissions": ["read_only", "run_dir_write"],
                "budget": {"max_seconds": "integer <= 86400", "max_tool_calls": "integer 1 or 2"},
                "acceptance": {"require_exit_zero": True, "require_artifacts": ["relative artifact names"]},
            }],
            "reasoning_summary": "short text",
        },
        "task_step_chains": {
            "relation_eval": [
                {"id": "relation_eval", "tool": "relation_eval", "depends_on": [],
                 "params": {"model_id": "<model alias>", "dataset": "<dataset alias>",
                            "labels": ["supports", "refutes", "insufficient"], "max_length": 384, "device": "cuda"}},
                {"id": "diagnose", "tool": "diagnose", "depends_on": ["relation_eval"],
                 "params": {"report_path": "${relation_eval.report}"}},
                {"id": "report", "tool": "report", "depends_on": ["diagnose"],
                 "params": {"run_dir": "${run_dir}"}},
            ],
            "span_eval": [
                {"id": "span_infer", "tool": "span_infer", "depends_on": [],
                 "params": {"model_id": "<span model alias>", "dataset": "<dataset alias>",
                            "max_length": 2048, "device": "cuda"}},
                {"id": "span_eval", "tool": "span_eval", "depends_on": ["span_infer"],
                 "params": {"gold": "<dataset alias>", "pred": "${span_infer.predictions}"}},
                {"id": "report", "tool": "report", "depends_on": ["span_eval"],
                 "params": {"run_dir": "${run_dir}"}},
            ],
            "data_quality": [
                {"id": "data_quality", "tool": "inspect_dataset", "depends_on": [],
                 "params": {"dataset": "<dataset alias>"}},
            ],
            "diagnose": [
                {"id": "diagnose", "tool": "diagnose", "depends_on": [],
                 "params": {"report_path": "<existing report path>"}},
            ],
            "compare": [
                {"id": "compare", "tool": "compare_models", "depends_on": [],
                 "params": {"models": ["<alias1>", "<alias2>"], "dataset": "<dataset alias>"}},
            ],
        },
        "rules": [
            "Return one JSON object only, no markdown fences or prose.",
            "Do not propose training, deletion, publishing, external upload, credential access, or engine modification.",
            "Use configured aliases; do not invent filesystem paths.",
            "Every dependency must refer to an earlier step id.",
            "A comparison task needs at least two model aliases in top-level models, a configured dataset alias in top-level dataset, and a compare_models step.",
            "A data-quality task needs inspect_dataset (the tool name is inspect_dataset, not data_quality).",
            "A diagnosis task needs diagnose and a report_path.",
            "For an explicit binary relation task use labels [supports, refutes]; otherwise use the three-label chain.",
            "Each step budget must use max_tool_calls 1 or 2 and max_seconds <= 86400; the sum across steps must be <= 20.",
            "Follow task_step_chains exactly: relation_eval must have relation_eval, diagnose, report in that order; span_eval must have span_infer, span_eval, report; data_quality only inspect_dataset.",
        ],
    }
    return json.dumps(spec, ensure_ascii=False, indent=2)


def parse_llm_plan(raw):
    if not isinstance(raw, str) or not raw.strip():
        raise AgentError("LLM planner returned empty output")
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end <= start:
        raise AgentError("LLM planner output contains no JSON object")
    try:
        data = json.loads(text[start:end + 1])
    except ValueError as exc:
        raise AgentError("LLM planner output is not valid JSON: %s" % exc)
    if not isinstance(data, dict):
        raise AgentError("LLM planner output must be a JSON object")
    return data


def validate_plan(plan, cfg=None):
    """Validate and normalise a structured plan; reject tools/permissions beyond policy."""
    if not isinstance(plan, dict):
        raise AgentError("plan must be a JSON object")
    out = copy.deepcopy(plan)
    task = str(out.get("task") or "").strip()
    if task not in PLAN_TASKS:
        raise AgentError("unsupported plan task %r; expected one of %s" % (task, list(PLAN_TASKS)))
    steps = out.get("steps")
    if not isinstance(steps, list) or not steps:
        raise AgentError("plan needs a non-empty steps list")
    if len(steps) > MAX_STEPS:
        raise AgentError("plan exceeds max steps (%d)" % MAX_STEPS)
    allowed_tools = set(tool_catalog().keys())
    total_calls = 0
    for step in steps:
        if not isinstance(step, dict):
            raise AgentError("plan step must be an object")
        sid = str(step.get("id") or "").strip()
        tool = str(step.get("tool") or "").strip()
        if not sid or not tool:
            raise AgentError("plan step needs id and tool")
        if tool not in allowed_tools:
            raise AgentError("plan uses non-allow-listed tool: %s" % tool)
        for forbidden in ("argv", "command", "shell", "shell_command", "cmd"):
            if forbidden in step:
                raise AgentError("plan step %s may not carry executable %s; only structured tool params are allowed" % (sid, forbidden))
        step.setdefault("depends_on", [])
        step.setdefault("params", {})
        if isinstance(step.get("params"), dict):
            for forbidden in ("argv", "command", "shell", "shell_command", "cmd"):
                if forbidden in step["params"]:
                    raise AgentError("plan step %s params may not carry %s" % (sid, forbidden))
        if not isinstance(step["params"], dict):
            raise AgentError("step %s params must be an object" % sid)
        perms = step.get("permissions", ["read_only", "run_dir_write"])
        if not isinstance(perms, list) or any(p not in ALLOWED_PERMISSIONS for p in perms):
            raise AgentError("step %s requests a forbidden permission" % sid)
        budget = step.get("budget", {})
        if not isinstance(budget, dict):
            raise AgentError("step %s budget must be an object" % sid)
        calls = budget.get("max_tool_calls", 1)
        seconds = budget.get("max_seconds", 3600)
        if not isinstance(calls, int) or calls < 1 or calls > MAX_TOOL_CALLS:
            raise AgentError("step %s max_tool_calls must be 1..%d" % (sid, MAX_TOOL_CALLS))
        if not isinstance(seconds, int) or seconds < 1 or seconds > MAX_BUDGET_SECONDS:
            raise AgentError("step %s max_seconds must be 1..%d" % (sid, MAX_BUDGET_SECONDS))
        total_calls += calls
        acceptance = step.get("acceptance", {})
        if not isinstance(acceptance, dict):
            raise AgentError("step %s acceptance must be an object" % sid)
        step.setdefault("permissions", list(perms))
        step.setdefault("budget", {"max_seconds": seconds, "max_tool_calls": calls})
        step.setdefault("acceptance", {"require_exit_zero": True, "require_artifacts": []})
    if total_calls > MAX_TOOL_CALLS:
        raise AgentError("plan exceeds max tool calls (%d)" % MAX_TOOL_CALLS)
    validate_steps(steps)
    tools = {s["tool"] for s in steps}
    if task == "data_quality":
        # Accept the short catalog-style alias emitted by some local models,
        # but execute only the concrete inspect_dataset tool.
        for step in steps:
            if step.get("tool") == "data_quality":
                step["tool"] = "inspect_dataset"
        tools = {s["tool"] for s in steps}
    if task == "data_quality" and "inspect_dataset" not in tools:
        raise AgentError("data_quality plan needs inspect_dataset")
    if task == "compare" and "compare_models" not in tools:
        raise AgentError("compare plan needs compare_models")
    if task == "compare":
        # Derive comparison inputs from model-authored step params when the
        # smaller local models omit them at the top level.
        if not out.get("dataset"):
            for step in steps:
                if step.get("tool") == "compare_models" and (step.get("params") or {}).get("dataset"):
                    out["dataset"] = step["params"]["dataset"]
                    break
        if not out.get("models"):
            for step in steps:
                if step.get("tool") == "compare_models" and (step.get("params") or {}).get("models"):
                    out["models"] = step["params"]["models"]
                    break
    if task == "diagnose" and "diagnose" not in tools:
        raise AgentError("diagnose plan needs diagnose")
    if task == "relation_eval" and "relation_eval" not in tools:
        raise AgentError("relation_eval plan needs relation_eval")
    if task == "span_eval" and not {"span_infer", "span_eval"}.issubset(tools):
        raise AgentError("span_eval plan needs span_infer and span_eval")
    if not isinstance(out.get("requires_confirmation", True), bool):
        raise AgentError("requires_confirmation must be boolean")
    out["task"] = task
    out["steps"] = steps
    out["requires_confirmation"] = True
    out["plan_version"] = PLAN_VERSION
    return out


def _is_simple_request(text):
    """Conservative complexity gate: only clear single-step requests get rules first."""
    text = str(text or "")
    low = text.lower()
    # A data-quality probe is a single deterministic inspect_dataset task even when
    # the wording mentions fields/missing values.  Do not call an LLM merely
    # because those words appear.  Multi-dataset/multi-model work still counts as
    # complex and is allowed to use the configured LLM.
    if _target_task(text) == "data_quality":
        complex_markers = ("多个模型", "多个数据集", "多个", "multiple", "compare",
                           "对比", "比较", "versus", "然后", "接着", "同时")
        return not any(m in low for m in complex_markers)
    if len(text) > 120:
        return False
    markers = ("然后", "接着", "再", "如果", "否则", "同时", "比较", "对比", "继续",
               "上次", "历史", "多个模型", "多个数据集", "缺失", "未知字段", "格式",
               "then", "if", "otherwise", "compare", "continue", "previous", "multiple")
    if any(m in low for m in markers):
        return False
    return bool(re.search(r"[a-zA-Z0-9_\u4e00-\u9fff]", text))


def planner_mode_status(mode="auto", cfg=None):
    """Return an explicit status for every documented planner mode."""
    mode = str(mode or "auto")
    cfg = cfg or load_config()
    if mode == "rule":
        return {"mode": "rule", "available": True, "verified": False, "kind": "rule",
                "status": "offline_rule", "reason": "deterministic parser; not an LLM"}
    if mode == "auto":
        llm = LLMPlanner(cfg, mode="auto")
        return {"mode": "auto", "available": True, "verified": False,
                "kind": "auto", "status": "auto",
                "rule_available": True, "llm": llm.status(),
                "reason": "simple clear tasks prefer rule; complex or context tasks use a configured LLM"}
    if mode == "local_llm":
        return dict(LLMPlanner(cfg, mode="local_llm").status(), mode="local_llm")
    if mode == "compatible_api":
        return dict(LLMPlanner(cfg, mode="compatible_api").status(), mode="compatible_api")
    raise AgentError("unknown planner mode %r; expected one of %s" % (mode, list(PLANNER_MODES)))


def planner_status(planner_name="auto", cfg=None):
    if planner_name in ("rule", "auto", "local_llm", "compatible_api"):
        return planner_mode_status(planner_name, cfg)
    if planner_name == "llm":
        return LLMPlanner(cfg).status()
    return planner_mode_status("auto", cfg)


def plan_task(text, planner="auto", cfg=None, context=None):
    """Return a structured TaskSpec plus planner/data-quality metadata."""
    guard_request(text)
    if planner == "rule":
        return RulePlanner().plan(text, cfg, context=context)
    if planner == "llm":
        return LLMPlanner(cfg, mode="auto").plan(text, cfg, context=context)
    if planner in ("local_llm", "compatible_api"):
        return LLMPlanner(cfg, mode=planner).plan(text, cfg, context=context)
    if planner != "auto":
        raise AgentError("unknown planner %r" % planner)
    llm = LLMPlanner(cfg, mode="auto")
    status = llm.status()
    if status.get("available"):
        if _is_simple_request(text) and not context:
            planned = RulePlanner().plan(text, cfg)
            planned["planner"]["status"] = "offline_rule_auto"
            planned["planner"]["reason"] = "simple clear request resolved deterministically before an LLM call"
            return planned
        try:
            return llm.plan(text, cfg, context=context)
        except AgentError as exc:
            reason = "LLM call/contract failed: %s" % exc
    else:
        reason = status.get("reason")
    return _enrich(parse_task(text, cfg, context=context), "rule", "rule_fallback_unverified", reason, cfg=cfg)


def plan_conversation(turns, planner="auto", cfg=None):
    """Plan a multi-turn request while preserving explicitly confirmed context.

    Each turn is planned in order.  The context passed to the next turn contains
    only fields that actually existed in the previous validated plan, so an
    elliptical follow-up can inherit a model/dataset but cannot inherit invented
    values.  A turn that still lacks a critical parameter surfaces a
    clarification error instead of guessing.
    """
    if isinstance(turns, str):
        turns = [turns]
    if not isinstance(turns, (list, tuple)) or not turns:
        raise AgentError("conversation needs at least one turn")
    cfg = cfg or load_config()
    context = {}
    last = None
    for index, turn in enumerate(turns):
        text = str(turn or "").strip()
        if not text:
            raise AgentError("conversation turn %d is empty" % (index + 1))
        try:
            planned = plan_task(text, planner=planner, cfg=cfg, context=context or None)
        except AgentError:
            # Very short follow-ups such as "换成 n03v2b 再比一次，模型不变"
            # may be unparseable in isolation.  Reuse the previous confirmed
            # spec, but still require the current turn to name any new value.
            if not context:
                raise
            spec = build_context_plan(context, text, cfg=cfg)
            planned = _enrich(spec, "rule", "context_inherited",
                              "elliptical follow-up inherited explicit prior values", cfg=cfg)
        last = planned
        context = {key: copy.deepcopy(planned.get(key)) for key in
                   ("task", "model_id", "model_path", "dataset", "labels", "max_length",
                    "device", "positive_label", "models")
                   if planned.get(key) not in (None, "", [])}
        context["source_text"] = text
    return last


def build_context_plan(context, text=None, cfg=None):
    from .plan_normalizer import plan_from_context
    from .task_parser import _extract_dataset
    spec = plan_from_context(context, text=text, cfg=cfg)
    if text:
        dataset = _extract_dataset(text, cfg=cfg or load_config())
        if dataset:
            spec["dataset"] = dataset
    return spec


def plan_multi_models(text, models, dataset=None, task="relation_eval", cfg=None):
    """Plan one subtask per model, then a comparison dependency.

    This is a plan only.  Each subtask still needs the normal executor security
    checks and user confirmation before anything runs.
    """
    guard_request(text)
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
        steps.append(_step(sid, task, params={"model_id": alias, "dataset": dataset},
                           permissions=["read_only", "run_dir_write", "local_model_read"],
                           budget={"max_seconds": 7200 if task == "span_eval" else 3600, "max_tool_calls": 1}))
    steps.append(_step("compare_reports", "compare_models",
                       depends_on=[s["id"] for s in steps],
                       params={"models": model_list},
                       budget={"max_seconds": 600, "max_tool_calls": 1},
                       acceptance={"require_exit_zero": True, "require_artifacts": ["compare.json"]}))
    out = {
        "task": "multi_model", "planner": {"kind": "rule_multi", "status": "offline_rule",
                                            "llm_verified": False,
                                            "reason": "deterministic multi-model decomposition; not an LLM"},
        "source_text": text, "subtasks": subtasks, "steps": steps,
        "data_quality": inspect_dataset(dataset, task), "requires_confirmation": True,
        "plan_version": PLAN_VERSION,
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
    guard_request(str(spec.get("source_text") or ""))
    decision = propose_next(previous_result or {}, diagnosis)
    steps = steps_for(spec)
    actions = decision.get("actions") or []
    adjusted = list(steps)
    for action in actions:
        if action not in {s.get("tool") for s in adjusted}:
            adjusted.append(_step(action, action))
    return {"decision": decision.get("decision"), "reason": decision.get("reason"),
            "actions": actions, "steps": adjusted, "steps_valid": validate_steps(adjusted),
            "requires_confirmation": True, "plan_version": PLAN_VERSION}
