# -*- coding: utf-8 -*-
"""Multi-step Evaluation Agent pipeline with persistent state and safety controls.

Closed loop: goal/spec -> preflight -> inference/evaluation -> diagnosis -> report
-> artifact acceptance -> next-action proposal.  It never starts training and
does not execute any high-risk step without ``confirm=True``.
"""
from __future__ import annotations

import hashlib
import json
import os
import time

from .acceptance import build_acceptance
from .config import load_config
from .contracts import AgentError
from .diagnose import diagnose_relation_report, diagnose_span_predictions
from .executor import execute, preflight
from .experiment_memory import record_experiment
from .failure import classify_failure
from .report import write_report
from .replanner import propose_next, replan_after_failure

STATE_FILE = "pipeline_state.json"


def _write(path, obj):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=2)


def _load(path):
    with open(path, encoding="utf-8-sig") as fh:
        return json.load(fh)


def _new_state(run_dir, spec, max_attempts, max_steps):
    return {
        "pipeline_id": time.strftime("%Y%m%d-%H%M%S") + "-" + hashlib.sha256(
            (json.dumps(spec, sort_keys=True, ensure_ascii=False)).encode("utf-8")).hexdigest()[:8],
        "run_dir": os.path.abspath(run_dir),
        "spec": spec,
        "status": "running",
        "control": {"pause_requested": False, "cancel_requested": False},
        "budget": {"max_attempts": int(max_attempts), "max_steps": int(max_steps), "steps_started": 0},
        "steps": [],
        "artifacts": {},
        "next": {},
        "error": None,
        "started_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "finished_at": None,
    }


def load_state(path):
    if not os.path.isfile(path):
        raise AgentError("pipeline state not found: %s" % path)
    return _load(path)


def request_control(state_path, action):
    if action not in ("pause", "cancel"):
        raise AgentError("unknown pipeline control %r" % action)
    state = load_state(state_path)
    if state.get("status") in ("completed", "cancelled", "budget_exhausted"):
        return state
    state.setdefault("control", {})["%s_requested" % action] = True
    _write(state_path, state)
    return state


def _step(state, name, status, **extra):
    rec = {"name": name, "status": status}
    rec.update(extra)
    state["steps"].append(rec)
    return rec


def _stop_requested(state, state_path):
    control = state.get("control") or {}
    if control.get("cancel_requested"):
        state["status"] = "cancelled"
        state["finished_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        _write(state_path, state)
        return True
    if control.get("pause_requested"):
        state["status"] = "paused"
        _write(state_path, state)
        return True
    return False


def _under(path, root):
    try:
        return os.path.commonpath([os.path.normcase(os.path.realpath(path)),
                                   os.path.normcase(os.path.realpath(root))]) == os.path.normcase(
                                       os.path.realpath(root))
    except ValueError:
        return False


def _run_dir_for_resume(run_dir, cfg):
    candidate = os.path.abspath(run_dir)
    root = os.path.abspath(cfg["runs_root"])
    if not _under(candidate, root) or os.path.normcase(candidate) == os.path.normcase(root):
        raise AgentError("pipeline run directory is outside runs_root or is the root itself: %s" % candidate)
    if not os.path.isdir(candidate):
        raise AgentError("pipeline run directory does not exist: %s" % candidate)
    return candidate


def _diagnose(run_record, spec):
    task = spec.get("task")
    if task == "relation_eval":
        raw = run_record.get("raw") or {}
        return diagnose_relation_report(raw.get("report") or os.path.join(run_record["run_dir"], "report.json"),
                                        spec.get("dataset"))
    if task == "span_eval":
        raw = run_record.get("raw") or {}
        pred = raw.get("predictions") or os.path.join(run_record.get("run_dir", ""), "span_predictions.jsonl")
        return diagnose_span_predictions(spec.get("dataset"), pred)
    return None


def run_pipeline(spec, run_dir, confirm=False, config_path=None, max_attempts=2, max_steps=20,
                 resume=False):
    """Run the pipeline and record one append-only experiment memory entry.

    Memory is a side index over real artifacts.  A memory write failure must not
    turn a completed evaluation into a failed one; it is surfaced as
    ``memory_error`` on the state instead.
    """
    cfg = load_config(config_path)
    state = _run_pipeline_impl(spec, run_dir, confirm=confirm, config_path=config_path,
                               max_attempts=max_attempts, max_steps=max_steps, resume=resume)
    if state.get("status") in ("failed", "budget_exhausted") and not state.get("next"):
        failed = next((s for s in (state.get("steps") or [])
                       if s.get("status") == "failed"), {})
        state["next"] = replan_after_failure(state, failed.get("failure"))
        try:
            _write(os.path.join(state["run_dir"], STATE_FILE), state)
        except OSError:
            pass
    try:
        if cfg.get("project"):
            from .memory_store import MemoryStore
            MemoryStore(cfg.get("runs_root"), cfg.get("project")).record_state(
                state, run_dir=state.get("run_dir") or run_dir)
        else:
            record_experiment(state, run_dir=state.get("run_dir") or run_dir, config=cfg)
    except Exception as exc:
        state["memory_error"] = "%s: %s" % (type(exc).__name__, exc)
    return state


def _run_pipeline_impl(spec, run_dir, confirm=False, config_path=None, max_attempts=2, max_steps=20,
                       resume=False):
    """Run the relation/span closed loop and persist state after every step.

    A non-empty existing run directory is refused unless ``resume=True`` and it
    already contains ``pipeline_state.json``.
    """
    if not confirm:
        raise AgentError("pipeline execution requires confirm=True")
    cfg = load_config(config_path)
    if resume:
        state_path = os.path.join(os.path.abspath(run_dir), STATE_FILE)
        state = load_state(state_path)
        run_dir = _run_dir_for_resume(state["run_dir"], cfg)
        spec = state.get("spec") or spec
        if state.get("status") in ("completed", "cancelled", "budget_exhausted"):
            return state
        state["status"] = "running"
        state["error"] = None
    else:
        run_dir = os.path.abspath(run_dir)
        root = os.path.abspath(cfg["runs_root"])
        if not _under(run_dir, root) or os.path.normcase(run_dir) == os.path.normcase(root):
            raise AgentError("pipeline run directory is outside runs_root or is the root itself: %s" % run_dir)
        if os.path.isdir(run_dir) and os.listdir(run_dir):
            raise AgentError("pipeline run directory is not empty; refusing to overwrite: %s" % run_dir)
        os.makedirs(run_dir, exist_ok=True)
        state = _new_state(run_dir, spec, max_attempts, max_steps)
        state_path = os.path.join(run_dir, STATE_FILE)
        _write(state_path, state)

    if _stop_requested(state, state_path):
        return state
    try:
        pf = preflight(spec, config_path=config_path)
        spec = pf["spec"]
        state["spec"] = spec
        state["preflight"] = {"ok": True, "security": pf["security"], "engine_sha": pf["engine_sha"]}
        _step(state, "preflight", "completed")
        _write(state_path, state)
    except AgentError as exc:
        state["status"] = "failed"
        state["error"] = "preflight: %s" % exc
        _step(state, "preflight", "failed", error=str(exc))
        state["finished_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        _write(state_path, state)
        return state

    if state["budget"]["steps_started"] >= state["budget"]["max_steps"]:
        state["status"] = "budget_exhausted"
        _write(state_path, state)
        return state
    if _stop_requested(state, state_path):
        return state

    eval_done = any(s.get("name") == "eval" and s.get("status") == "completed" for s in state["steps"])
    eval_dir = state.get("artifacts", {}).get("eval_dir")
    eval_record = None
    if eval_done and eval_dir and os.path.isfile(os.path.join(eval_dir, "run.json")):
        try:
            eval_record = _load(os.path.join(eval_dir, "run.json"))
            eval_record["run_dir"] = eval_dir
        except (OSError, ValueError):
            eval_record = None
    if eval_record is None:
        for attempt in range(1, int(max_attempts) + 1):
            if _stop_requested(state, state_path):
                return state
            if state["budget"]["steps_started"] >= state["budget"]["max_steps"]:
                state["status"] = "budget_exhausted"
                _write(state_path, state)
                return state
            state["budget"]["steps_started"] += 1
            attempt_dir = os.path.join(run_dir, "eval" if attempt == 1 else "eval_retry%d" % attempt)
            _step(state, "eval", "running", attempt=attempt, run_dir=attempt_dir)
            _write(state_path, state)
            try:
                rec = execute(spec, attempt_dir, confirm=True, config_path=config_path)
            except AgentError as exc:
                rec = {"status": "failed", "error": str(exc), "run_dir": attempt_dir}
            state["steps"][-1]["status"] = "completed" if rec.get("status") == "completed" else "failed"
            state["steps"][-1]["exit_code"] = rec.get("exit_code")
            state["steps"][-1]["error"] = rec.get("error")
            if rec.get("status") != "completed":
                state["steps"][-1]["failure"] = classify_failure(
                    Exception(rec.get("error") or "evaluation failed"),
                    exit_code=rec.get("exit_code"), stage="eval")
            state["artifacts"]["eval_dir"] = attempt_dir
            state["artifacts"]["eval_run_json"] = os.path.join(attempt_dir, "run.json")
            _write(state_path, state)
            if rec.get("status") == "completed":
                rec["run_dir"] = attempt_dir
                eval_record = rec
                break
        if eval_record is None or eval_record.get("status") != "completed":
            state["status"] = "failed"
            state["error"] = "evaluation failed after %d attempt(s)" % int(max_attempts)
            state["finished_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
            _write(state_path, state)
            return state

    if _stop_requested(state, state_path):
        return state

    # Diagnosis
    try:
        diag = _diagnose(eval_record, spec)
        diag_path = os.path.join(run_dir, "diagnosis.json")
        _write(diag_path, diag)
        state["artifacts"]["diagnosis"] = diag_path
        _step(state, "diagnose", "completed")
    except Exception as exc:  # diagnose is read-only; failure is a real stop, not silent success
        state["status"] = "failed"
        state["error"] = "diagnosis failed: %s" % exc
        _step(state, "diagnose", "failed", error=str(exc))
        state["finished_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        _write(state_path, state)
        return state
    _write(state_path, state)
    if _stop_requested(state, state_path):
        return state

    # Deterministic report
    try:
        report_path = os.path.join(run_dir, "agent_report.md")
        write_report(eval_record, diag, report_path)
        state["artifacts"]["report"] = report_path
        _step(state, "report", "completed")
    except Exception as exc:
        state["status"] = "failed"
        state["error"] = "report failed: %s" % exc
        _step(state, "report", "failed", error=str(exc))
        state["finished_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        _write(state_path, state)
        return state
    _write(state_path, state)
    if _stop_requested(state, state_path):
        return state

    # Acceptance reads real predictions and provenance.
    try:
        acc = build_acceptance([eval_record.get("run_dir") or eval_dir])
        acc_path = os.path.join(run_dir, "acceptance.json")
        _write(acc_path, acc)
        state["artifacts"]["acceptance"] = acc_path
        state["artifacts"]["acceptance_ok"] = acc["ok"]
        _step(state, "acceptance", "completed" if acc["ok"] else "failed")
    except Exception as exc:
        state["status"] = "failed"
        state["error"] = "acceptance failed: %s" % exc
        _step(state, "acceptance", "failed", error=str(exc))
        state["finished_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        _write(state_path, state)
        return state

    try:
        state["next"] = propose_next(eval_record, diag)
    except Exception as exc:
        state["next"] = {"decision": "stop_and_inspect", "reason": "next-action proposal failed: %s" % exc}
    state["status"] = "completed" if state["artifacts"].get("acceptance_ok") else "failed"
    state["finished_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    _write(state_path, state)
    return state
