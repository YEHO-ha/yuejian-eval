# -*- coding: utf-8 -*-
"""Local-only interactive Agent Studio.

This is a real localhost server: natural-language plan -> approval -> actual
pipeline execution through agent.orchestrator -> live state -> metrics / span
highlighting / report export.  It is not a static dashboard and it does not
re-implement the evaluation engine in JavaScript.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import threading
import time
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from agent.config import dataset_aliases, load_config, model_aliases
from agent.contracts import AgentError
from agent.dataset_profile import profile_all
from agent.experiment_memory import load_records, memory_path, summarize_records
from agent.memory_store import MemoryStore
from agent.orchestrator import load_state, request_control, run_pipeline
from agent.planner import plan_task, planner_status, validate_plan
from agent import p14_workspace

_JOBS = {}
_LOCK = threading.Lock()
_HTML = None


def _json_default(o):
    return str(o)


def _safe_name(text):
    text = re.sub(r"[^0-9A-Za-z_.\-\u4e00-\u9fff]+", "-", str(text or "")).strip("-")
    return text[:60] or "agent-run"


def _parse_label_order(value):
    if isinstance(value, list):
        return [str(x).strip() for x in value if str(x).strip()]
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return []
        try:
            parsed = json.loads(text)
            if isinstance(parsed, list):
                return [str(x).strip() for x in parsed if str(x).strip()]
        except ValueError:
            pass
        return [x.strip() for x in text.split(",") if x.strip()]
    return []


def _resolve_yuejian_model(body, cfg):
    """Resolve a model alias or an allowed model directory for one request."""
    alias = str(body.get("model_alias") or body.get("model") or "").strip()
    if alias:
        entry = (cfg.get("models") or {}).get(alias) or p14_workspace.get_model(alias, cfg)
        if not entry:
            raise AgentError("YUEJIAN_MODEL_NOT_REGISTERED: %s" % alias)
        path = entry.get("path")
    else:
        path = body.get("model_dir") or ""
    if not path:
        return None
    path = os.path.abspath(os.path.expanduser(str(path)))
    if not os.path.isdir(path):
        raise AgentError("YUEJIAN_MODEL_NOT_FOUND: %s" % path)
    if not alias:
        allowed = [os.path.abspath(os.path.expanduser(str(x))) for x in (cfg.get("allowed_roots") or [])]
        if not any(path == root or path.startswith(root + os.sep) for root in allowed):
            raise AgentError("YUEJIAN_MODEL_OUTSIDE_ALLOWED_ROOTS: %s" % path)
    return path


def _new_run_dir(cfg, requested=""):
    root = os.path.abspath(cfg["runs_root"])
    if requested:
        name = _safe_name(requested)
        candidate = os.path.join(root, name)
        if os.path.abspath(candidate) == root:
            raise AgentError("run name must not be the runs root")
        if os.path.exists(candidate):
            raise AgentError("run name already exists; choose another name")
        return candidate
    name = "agent-" + time.strftime("%Y%m%d-%H%M%S") + "-" + hashlib.sha256(
        str(time.time_ns()).encode()).hexdigest()[:6]
    return os.path.join(root, name)


def _optional_plugins():
    import json
    root = os.environ.get("YJ_PLUGIN_STATE_DIR") or os.path.join(os.path.expanduser("~"), ".yuejian")
    from agent.plugins.state import is_enabled
    out = []
    plugin_dir = os.path.join(root, "plugins")
    if not os.path.isdir(plugin_dir):
        return out
    for name in sorted(os.listdir(plugin_dir)):
        manifest_path = os.path.join(plugin_dir, name, "manifest.json")
        if not os.path.isfile(manifest_path):
            continue
        try:
            with open(manifest_path, encoding="utf-8") as fh:
                data = json.load(fh)
            data["enabled"] = is_enabled(data.get("id") or name, root)
            data["installed_path"] = os.path.join(plugin_dir, name)
            out.append(data)
        except (OSError, ValueError):
            continue
    return out


def _plugins_summary():
    try:
        from agent.plugins import default_registry
        registry = default_registry()
        plugins = registry.list()
        return {"ok": True, "plugins": plugins, "optional_plugins": _optional_plugins(),
                "validation": registry.validate(), "n": len(plugins)}
    except Exception as exc:
        return {"ok": False, "plugins": [], "optional_plugins": [], "error": "%s: %s" % (type(exc).__name__, exc)}


def _feature_catalog_summary():
    try:
        from agent.feature_catalog import summary
        data = summary()
        return {"ok": data["audit"]["ok"], "total": data["total"],
                "categories": data["categories"], "errors": data["audit"]["errors"]}
    except Exception as exc:
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}


def _wizard(dataset, task="relation_eval", model_id=None):
    from agent.task_wizard import build_wizard
    return build_wizard(dataset, task=task, model_id=model_id, cfg=load_config())


def _bootstrap():
    cfg = load_config()
    try:
        ws = p14_workspace.workspace_info(cfg)
    except Exception:
        ws = {"root": p14_workspace.workspace_root(cfg), "datasets": [], "models": [], "predictions": []}
    models = []
    for alias, entry in sorted((cfg.get("models") or {}).items()):
        models.append({"alias": alias, "task": entry.get("task"), "family": entry.get("family"),
                       "path": entry.get("path"), "labels": entry.get("labels"),
                       "max_length": entry.get("max_length"), "source": "legacy_config",
                       "authorized": bool((entry.get("authorization") or {}).get("approved"))})
    for item in ws.get("models") or []:
        models.append({"alias": item.get("alias"), "task": item.get("task"),
                       "family": item.get("family") or item.get("kind"), "path": item.get("path"),
                       "labels": item.get("labels"), "source": "workspace",
                       "kind": item.get("kind"), "authorized": True})
    datasets = [{"alias": k, "path": v, "source": "legacy_config"} for k, v in sorted(dataset_aliases(cfg).items())]
    for item in ws.get("datasets") or []:
        datasets.append({"alias": item.get("alias"), "path": item.get("path"), "source": "workspace",
                         "n_rows": item.get("n_rows"), "fields": item.get("fields"),
                         "roles": item.get("roles"), "sha256": item.get("sha256")})
    return {"ok": True, "models": models, "datasets": datasets,
            "dataset_profiles": profile_all(cfg),
            "workspace": ws,
            "predictions": ws.get("predictions") or [],
            "planner": planner_status("auto", cfg),
            "planners": {mode: planner_status(mode, cfg) for mode in ("auto", "rule", "local_llm", "compatible_api")},
            "runs_root": cfg.get("runs_root"),
            "project": cfg.get("project") or "default",
            "version": "1.0.0b5", "bind": "127.0.0.1",
            "pages": ["home", "agent", "datasets", "models", "plan", "running", "results",
                      "compare", "errors", "memory", "export", "settings", "plugins", "wizard"],
            "plugins": _plugins_summary(),
            "product_modes": ["model_diagnosis", "data_diagnosis", "reliability"],
            "feature_catalog_summary": _feature_catalog_summary(),
            "capabilities": {"real_backend": True, "plan_confirmation": True,
                             "live_progress": True, "resume": True,
                             "experiment_memory": True, "memory_api": "/api/agent/memory",
                             "dataset_profiles": True, "model_connect": True,
                             "plugin_manager": True, "task_wizard": True,
                             "workspace_import": True, "review_queue": True,
                             "claim_check": True, "data_version_compare": True,
                             "report_export": ["md", "json"]}}


def _resolve_dataset(alias_or_path):
    cfg = load_config()
    if alias_or_path in (cfg.get("datasets") or {}):
        return cfg["datasets"][alias_or_path]
    item = p14_workspace.get_dataset(alias_or_path, cfg)
    if item:
        return item.get("path")
    return alias_or_path


def _plan(body):
    text = (body.get("text") or "").strip()
    if not text:
        raise AgentError("请输入自然语言任务")
    planner = body.get("planner") or "auto"
    plan_text = text
    if body.get("dataset") and (body.get("task") == "data_quality"
                                or "数据质量" in text or "质量检查" in text
                                or "data quality" in text.lower()):
        # The rule parser requires a dataset in the request itself for data-quality tasks.
        plan_text = text + " 数据集=" + str(body["dataset"])
    plan = plan_task(plan_text, planner=planner)
    if body.get("model_id"):
        plan["model_id"] = body["model_id"]
        plan.pop("model_path", None)
    if body.get("dataset"):
        plan["dataset"] = _resolve_dataset(body["dataset"])
    if body.get("task") and body["task"] in ("relation_eval", "span_eval", "data_quality"):
        plan["task"] = body["task"]
    for field in ("max_length", "device", "labels"):
        if body.get(field) is not None:
            plan[field] = body[field]
    plan["ui_selection"] = {"model_id": body.get("model_id"), "dataset": body.get("dataset")}
    return plan


def _history():
    cfg = load_config()
    roots = [os.path.abspath(cfg["runs_root"])]
    try:
        roots.append(p14_workspace.runs_root(cfg))
    except Exception:
        pass
    out = []
    seen = set()
    for root in roots:
        if not os.path.isdir(root):
            continue
        for name in sorted(os.listdir(root), reverse=True):
            d = os.path.join(root, name)
            if d in seen or not os.path.isdir(d):
                continue
            seen.add(d)
            st = os.path.join(d, "pipeline_state.json")
            rj = os.path.join(d, "run.json")
            if os.path.isfile(st):
                try:
                    state = load_state(st)
                except (OSError, ValueError):
                    continue
                metrics = {}
                run_json = (state.get("artifacts") or {}).get("eval_run_json")
                if run_json and os.path.isfile(run_json):
                    try:
                        metrics = load_state(run_json).get("metrics") or {}
                    except (OSError, ValueError):
                        pass
                out.append({"id": name, "run_dir": d, "status": state.get("status"),
                            "task": (state.get("spec") or {}).get("task"),
                            "model": (state.get("spec") or {}).get("model_id"),
                            "started_at": state.get("started_at"), "finished_at": state.get("finished_at"),
                            "metrics": {k: metrics.get(k) for k in ("macro_f1", "f1", "precision", "recall",
                                                                     "clean_false_alarm_rate", "n_rows") if k in metrics},
                            "steps": len(state.get("steps") or []), "source": "pipeline"})
            elif os.path.isfile(rj):
                try:
                    rec = load_state(rj)
                except (OSError, ValueError):
                    continue
                out.append({"id": name, "run_dir": d, "run_id": rec.get("run_id") or name,
                            "status": rec.get("status"), "task": rec.get("task"),
                            "model": (rec.get("model") or {}).get("name") if isinstance(rec.get("model"), dict) else rec.get("model"),
                            "started_at": rec.get("started_at"), "finished_at": rec.get("finished_at"),
                            "metrics": rec.get("metrics") or {}, "steps": 0, "source": "run_json",
                            "dataset": rec.get("dataset"), "dataset_sha256": rec.get("dataset_sha256")})
    out.sort(key=lambda x: str(x.get("started_at") or ""), reverse=True)
    return {"ok": True, "runs": out}


def _memory(query=None):
    cfg = load_config()
    query = query or {}
    project = query.get("project") or cfg.get("project")
    if project:
        store = MemoryStore(cfg.get("runs_root"), project)
        records = store.search(keyword=query.get("q"), task=query.get("task"),
                               model=query.get("model"), dataset=query.get("dataset"),
                               status=query.get("status"), tags=query.get("tag"),
                               limit=query.get("limit"))
        return {"ok": True, "project": store.project, "memory": store.path,
                "n": len(records), "records": records,
                "summary": summarize_records(records, group_by="model_id")}
    records = load_records(memory_path(cfg.get("runs_root")))
    return {"ok": True, "project": "default", "memory": memory_path(cfg.get("runs_root")),
            "n": len(records), "records": records[-100:],
            "summary": summarize_records(records, group_by="model_id")}


def _datasets():
    cfg = load_config()
    legacy = profile_all(cfg)
    workspace = p14_workspace.list_datasets(cfg)
    return {"ok": True, "datasets": legacy, "workspace_datasets": workspace,
            "predictions": p14_workspace.list_predictions(cfg)}


def _models():
    cfg = load_config()
    out = []
    for alias, entry in sorted((cfg.get("models") or {}).items()):
        out.append({"alias": alias, "task": entry.get("task"), "family": entry.get("family"),
                    "path": entry.get("path"), "source": "legacy_config",
                    "authorized": bool((entry.get("authorization") or {}).get("approved"))})
    for item in p14_workspace.list_models(cfg):
        out.append({"alias": item.get("alias"), "task": item.get("task"),
                    "family": item.get("family") or item.get("kind"), "path": item.get("path"),
                    "kind": item.get("kind"), "labels": item.get("labels"),
                    "source": "workspace", "authorized": True})
    return {"ok": True, "models": out}


def _errors(job_id=None):
    if job_id:
        data = _result(job_id)
        return {"ok": True, "job_id": job_id, "errors": data.get("errors") or [],
                "diagnosis": data.get("diagnosis") or {}}
    cfg = load_config()
    root = os.path.abspath(cfg["runs_root"])
    best = []
    if os.path.isdir(root):
        for name in sorted(os.listdir(root), reverse=True):
            d = os.path.join(root, name)
            diag = os.path.join(d, "diagnosis.json")
            if os.path.isfile(diag):
                try:
                    obj = load_state(diag)
                except (OSError, ValueError):
                    continue
                best = obj.get("errors") or []
                if best:
                    return {"ok": True, "job_id": name, "errors": best[:50], "diagnosis": obj}
    return {"ok": True, "job_id": None, "errors": best[:50], "diagnosis": {}}


def _job_view(job_id):
    with _LOCK:
        job = _JOBS.get(job_id)
    if not job:
        # Historical run opened from the history table: the id is the run-directory name.
        cfg = load_config()
        candidate = os.path.join(os.path.abspath(cfg["runs_root"]), _safe_name(job_id))
        state_path = os.path.join(candidate, "pipeline_state.json")
        if os.path.isfile(state_path):
            try:
                historical_status = load_state(state_path).get("status") or "unknown"
            except (OSError, ValueError):
                historical_status = "unknown"
            job = {"id": job_id, "run_dir": candidate, "state_path": state_path,
                   "status": historical_status, "error": None, "created": ""}
        else:
            raise AgentError("job not found")
    state = None
    if job.get("state_path") and os.path.isfile(job["state_path"]):
        try:
            state = load_state(job["state_path"])
        except (OSError, ValueError):
            state = None
    if state:
        steps = state.get("steps") or []
        done = sum(1 for s in steps if s.get("status") in ("completed", "failed", "cancelled"))
        job["status"] = state.get("status") or job.get("status")
        job["progress"] = {"done": done, "total": max(len(steps), 1),
                           "percent": round(100 * done / max(len(steps), 1))}
        return {"ok": True, "job": {k: job.get(k) for k in ("id", "run_dir", "status", "error", "created")},
                "progress": job["progress"], "state": state}
    return {"ok": True, "job": {k: job.get(k) for k in ("id", "run_dir", "status", "error", "created")},
            "progress": {"done": 0, "total": 1, "percent": 0}, "state": None}


def _run_thread(job, plan, resume=False):
    try:
        state = run_pipeline(plan, job["run_dir"], confirm=True, resume=resume,
                             max_attempts=int(job.get("max_attempts", 2)))
        job["status"] = state.get("status") or "failed"
        job["error"] = state.get("error")
    except Exception as exc:  # keep the job visible even on preflight/security errors
        job["status"] = "failed"
        job["error"] = "%s: %s" % (type(exc).__name__, exc)


def _start_run(body):
    cfg = load_config()
    plan = body.get("plan") or body.get("spec")
    if not isinstance(plan, dict):
        raise AgentError("plan/spec missing")
    plan = validate_plan(plan, cfg)
    run_dir = _new_run_dir(cfg, body.get("run_name") or "")
    job_id = hashlib.sha256((run_dir + str(time.time_ns())).encode()).hexdigest()[:12]
    state_path = os.path.join(run_dir, "pipeline_state.json")
    job = {"id": job_id, "run_dir": run_dir, "state_path": state_path, "status": "queued",
           "error": None, "created": time.strftime("%Y-%m-%dT%H:%M:%S"), "max_attempts": body.get("max_attempts", 2)}
    with _LOCK:
        _JOBS[job_id] = job
    t = threading.Thread(target=_run_thread, args=(job, plan), daemon=True)
    job["thread"] = t
    t.start()
    return {"ok": True, "job_id": job_id, "run_dir": run_dir}


def _resume(body):
    job_id = body.get("job_id")
    with _LOCK:
        job = _JOBS.get(job_id)
    if not job:
        raise AgentError("job not found")
    plan = body.get("plan") or {}
    if not job.get("state_path") or not os.path.isfile(job["state_path"]):
        raise AgentError("no pipeline state to resume")
    job["status"] = "queued"
    job["error"] = None
    t = threading.Thread(target=_run_thread, args=(job, plan, True), daemon=True)
    job["thread"] = t
    t.start()
    return {"ok": True, "job_id": job_id}


def _control(body):
    job_id = body.get("job_id")
    with _LOCK:
        job = _JOBS.get(job_id)
    if not job:
        raise AgentError("job not found")
    state = request_control(job["state_path"], body.get("action"))
    return {"ok": True, "state": state}


def _result(job_id):
    view = _job_view(job_id)
    state = view.get("state") or {}
    run_json = (state.get("artifacts") or {}).get("eval_run_json")
    run = {}
    if run_json and os.path.isfile(run_json):
        try:
            run = load_state(run_json)
        except (OSError, ValueError):
            run = {}
    report = ""
    if (state.get("artifacts") or {}).get("report") and os.path.isfile(state["artifacts"]["report"]):
        with open(state["artifacts"]["report"], encoding="utf-8-sig") as fh:
            report = fh.read()
    diagnosis = {}
    if (state.get("artifacts") or {}).get("diagnosis") and os.path.isfile(state["artifacts"]["diagnosis"]):
        try:
            diagnosis = load_state(state["artifacts"]["diagnosis"])
        except (OSError, ValueError):
            diagnosis = {}
    acceptance = {}
    if (state.get("artifacts") or {}).get("acceptance") and os.path.isfile(state["artifacts"]["acceptance"]):
        try:
            acceptance = load_state(state["artifacts"]["acceptance"])
        except (OSError, ValueError):
            acceptance = {}
    span = _span_rows(state)
    return {"ok": True, "state": state, "run": run, "report": report,
            "diagnosis": diagnosis, "acceptance": acceptance, "span": span,
            "artifacts": _artifact_entries(state),
            "errors": (diagnosis.get("errors") or [])[:50],
            "failure": {"status": state.get("status"), "error": state.get("error")}
            if state.get("status") in ("failed", "cancelled", "budget_exhausted", "paused") else None}


def _artifact_entries(state):
    """Expose real image/point-cloud artifacts without synthesizing any result."""
    evaldir = (state.get("artifacts") or {}).get("eval_dir")
    if not evaldir or not os.path.isdir(evaldir):
        return {}
    entries = {}
    metrics_path = os.path.join(evaldir, "metrics.json")
    metrics = {}
    if os.path.isfile(metrics_path):
        try:
            metrics = load_state(metrics_path)
        except (OSError, ValueError):
            metrics = {}
    schema = str(metrics.get("schema") or "")
    if schema.startswith("yuejian.image_anomaly"):
        visuals = []
        vdir = os.path.join(evaldir, "visuals")
        if os.path.isdir(vdir):
            for name in sorted(os.listdir(vdir)):
                if name.lower().endswith((".png", ".jpg", ".jpeg")):
                    visuals.append({"name": name, "path": os.path.join("visuals", name)})
        entries["image"] = {"kind": "image_anomaly", "metrics": metrics, "visuals": visuals[:24],
                            "note": "heatmap/overlay/mask are real files from the run; no synthetic image is shown"}
    if schema.startswith("yuejian.pointcloud") or os.path.isfile(os.path.join(evaldir, "predictions.jsonl")):
        preds = os.path.join(evaldir, "predictions.jsonl")
        sample = []
        if os.path.isfile(preds):
            try:
                with open(preds, encoding="utf-8-sig") as fh:
                    for _ in range(20):
                        line = fh.readline()
                        if not line.strip():
                            break
                        sample.append(json.loads(line))
            except (OSError, ValueError):
                sample = []
        visual = os.path.join(evaldir, "visuals", "index.html")
        entries["pointcloud"] = {"kind": "pointcloud_registration", "metrics": metrics.get("metrics") or metrics,
                                 "predictions_sample": sample,
                                 "visual_html": "visuals/index.html" if os.path.isfile(visual) else None,
                                 "note": "before/after transforms are shown from the run's real prediction rows"}
    return entries


def _model_diagnostics(body):
    from agent.model_diagnostics import diagnose_runs
    from agent.workbench_service import find_run
    run_ids = body.get("run_ids") or body.get("run_dirs") or body.get("runs") or []
    if isinstance(run_ids, str):
        run_ids = [x.strip() for x in run_ids.split(",") if x.strip()]
    resolved = []
    for item in run_ids:
        if os.path.isdir(str(item)) and os.path.isfile(os.path.join(str(item), "run.json")):
            resolved.append(str(item))
        else:
            try:
                resolved.append(find_run(item))
            except AgentError:
                resolved.append(str(item))
    if not resolved:
        raise AgentError("请选择至少一个运行记录")
    return diagnose_runs(resolved, high_conf_threshold=float(body.get("high_conf_threshold") or 0.9),
                         weak_min_support=int(body.get("weak_min_support") or 3),
                         sample_limit=int(body.get("sample_limit") or 1000),
                         slice_fields=body.get("slice_fields") or None)


def _data_diagnostics(body):
    from agent.data_diagnostics import diagnose_dataset, export_review_queue
    cfg = load_config()
    dataset = _resolve_dataset(body.get("dataset") or body.get("dataset_alias"))
    if not dataset:
        raise AgentError("dataset is required")
    alias = body.get("dataset_id") or body.get("dataset_alias") or body.get("dataset")
    result = diagnose_dataset(dataset, train_path=_resolve_dataset(body.get("train_path")) if body.get("train_path") else None,
                              version_root=body.get("version_root") or p14_workspace.versions_root(cfg),
                              text_field=body.get("text_field") or "evidence",
                              claim_field=body.get("claim_field"),
                              evidence_field=body.get("evidence_field"),
                              label_field=body.get("label_field"),
                              dataset_id=str(alias or os.path.abspath(dataset)),
                              review_root=p14_workspace.review_root(cfg),
                              scan_mode=body.get("scan_mode") or "quick",
                              max_rows=body.get("max_rows"),
                              review_page=int(body.get("review_page") or 1),
                              review_page_size=int(body.get("review_page_size") or 100))
    review_dir = os.path.join(p14_workspace.review_root(cfg), "exports")
    os.makedirs(review_dir, exist_ok=True)
    review_path = os.path.join(review_dir, time.strftime("%Y%m%d-%H%M%S") + "-review.jsonl")
    from agent.review_store import export, list_reviews
    export(result.get("dataset_id"), review_path, cfg=cfg)
    result["review_queue"]["export_path"] = review_path
    current = list_reviews(dataset_id=result.get("dataset_id"), cfg=cfg)
    status_counts = {x: 0 for x in ("open", "confirmed", "needs_fix", "ignored")}
    for item in current:
        status_counts[item.get("status") or "open"] = status_counts.get(item.get("status") or "open", 0) + 1
    result["review_queue"]["status_stats"] = status_counts
    result["review_queue"]["status"] = "open"
    return result


def _reliability(body):
    from agent.reliability_eval import build_report
    span = None
    if body.get("span_gold") and body.get("span_pred"):
        span = (body["span_gold"], body["span_pred"])
    error_rows = None
    if body.get("error_rows_path"):
        from agent.reliability_eval import _read_jsonl
        error_rows = _read_jsonl(body["error_rows_path"])
    claim_batch = None
    claim_single = None
    if body.get("claim_batch") is not None:
        claim_batch = body["claim_batch"]
    elif body.get("batch_path"):
        from agent.claim_verify import evaluate_batch
        from agent.data_diagnostics import _read_jsonl
        claim_batch = evaluate_batch(_read_jsonl(body["batch_path"]),
                                     answer_field=body.get("answer_field") or "answer",
                                     evidence_field=body.get("evidence_field") or "evidence",
                                     claim_field=body.get("claim_field"),
                                     model_dir=body.get("model_dir"))
    if body.get("answer") is not None or body.get("claim") is not None:
        from agent.claim_verify import run_single
        claim_single = run_single(answer=body.get("answer"), claim=body.get("claim"),
                                  evidence=body.get("evidence"), model_dir=body.get("model_dir"))
    return build_report(run_dir=body.get("run_dir"), span=span, error_rows=error_rows,
                        span_run_dir=body.get("span_run"), claim_batch=claim_batch,
                        claim_single=claim_single)


def _qone(query, name, default=None):
    value = (query or {}).get(name)
    if isinstance(value, (list, tuple)):
        return value[0] if value else default
    return value if value is not None else default


def _import_dataset(data, query):
    alias = _qone(query, "alias")
    filename = _qone(query, "filename", "import.jsonl")
    if not alias:
        alias = os.path.splitext(os.path.basename(filename))[0]
    return p14_workspace.register_dataset(alias, data=data, filename=filename)


def _import_predictions(data, query):
    alias = _qone(query, "alias")
    dataset = _qone(query, "dataset")
    filename = _qone(query, "filename", "predictions.jsonl")
    if not alias or not dataset:
        raise AgentError("alias and dataset are required for prediction import")
    return p14_workspace.register_predictions(alias, dataset, data=data, filename=filename,
                                               model_name=_qone(query, "model"))


def _import_model(body):
    return p14_workspace.register_model(body.get("alias"), body.get("path"),
                                        task=body.get("task") or "text_classification",
                                        family=body.get("family") or "local_hf")


def _run_workbench(body):
    from agent.workbench_service import run_generic, create_prediction_run
    if body.get("prediction_alias"):
        return {"ok": True, "result": create_prediction_run(
            body["prediction_alias"], dataset_alias=body.get("dataset") or body.get("dataset_alias"),
            model_name=body.get("model_name"))}
    return {"ok": True, "result": run_generic(
        body.get("dataset") or body.get("dataset_alias"),
        model_alias=body.get("model_alias"),
        prediction_alias=body.get("prediction_alias"),
        task=body.get("task") or "text_classification",
        kind=body.get("kind") or "classification",
        fields=body.get("fields"),
        labels=body.get("labels"),
        out_dir=body.get("out_dir"))}


def _artifact(job_id, rel_path):
    view = _job_view(job_id)
    state = view.get("state") or {}
    evaldir = (state.get("artifacts") or {}).get("eval_dir")
    if not evaldir:
        raise AgentError("run has no eval directory")
    root = os.path.realpath(evaldir)
    target = os.path.realpath(os.path.join(root, str(rel_path or "")))
    try:
        inside = os.path.commonpath([target, root]) == root
    except ValueError:
        inside = False
    if not inside or not os.path.isfile(target):
        raise AgentError("artifact not found under this run")
    ext = os.path.splitext(target)[1].lower()
    if ext == ".png":
        ctype = "image/png"
    elif ext in (".jpg", ".jpeg"):
        ctype = "image/jpeg"
    elif ext in (".html", ".htm"):
        ctype = "text/html; charset=utf-8"
    else:
        ctype = "application/json; charset=utf-8"
    with open(target, "rb") as fh:
        return fh.read(), ctype


def _span_rows(state):
    spec = state.get("spec") or {}
    if spec.get("task") != "span_eval":
        return None
    evaldir = (state.get("artifacts") or {}).get("eval_dir")
    if not evaldir:
        return None
    pred_path = os.path.join(evaldir, "span_predictions.jsonl")
    # executor raw path may be in run.json
    rj = os.path.join(evaldir, "run.json")
    if os.path.isfile(rj):
        try:
            raw = load_state(rj).get("raw") or {}
            pred_path = raw.get("predictions") or pred_path
        except (OSError, ValueError):
            pass
    ds = spec.get("dataset")
    if not ds or not os.path.isfile(ds) or not os.path.isfile(pred_path):
        return None
    gold = {}
    with open(ds, encoding="utf-8-sig") as fh:
        for line in fh:
            if not line.strip():
                continue
            r = json.loads(line); gold[str(r.get("id"))] = r
    preds = {}
    with open(pred_path, encoding="utf-8-sig") as fh:
        for line in fh:
            if not line.strip():
                continue
            r = json.loads(line); preds[str(r.get("id"))] = r
    rows = []
    for rid, g in gold.items():
        p = preds.get(rid) or {}
        rows.append({"id": rid, "answer": str(g.get("answer") or ""), "gold_spans": g.get("gold_spans") or [],
                     "pred_spans": p.get("spans") or [], "status": p.get("status")})
        if len(rows) >= 500:
            break
    return {"rows": rows, "total": len(gold)}


def _report(job_id):
    return _result(job_id)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        data = body if isinstance(body, bytes) else str(body).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _json(self, code, obj):
        self._send(code, json.dumps(obj, ensure_ascii=False, default=_json_default))

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        q = dict(urllib.parse.parse_qsl(self.path.split("?", 1)[1])) if "?" in self.path else {}
        if path in ("/", "/index.html"):
            self._send(200, _HTML.encode("utf-8"), "text/html; charset=utf-8")
        elif path == "/api/health":
            self._json(200, {"ok": True, "app": "yuejian-agent-studio", "bind": "127.0.0.1"})
        elif path == "/api/agent/bootstrap":
            self._json(200, _bootstrap())
        elif path == "/api/agent/planner-status":
            mode = (q.get("planner") or "auto").strip()
            if mode not in ("auto", "rule", "local_llm", "compatible_api", "llm"):
                return self._json(400, {"ok": False, "error": "bad planner mode"})
            return self._json(200, {"ok": True, "planner": planner_status(mode, load_config())})
        elif path == "/api/agent/datasets":
            self._json(200, _datasets())
        elif path == "/api/agent/models":
            self._json(200, _models())
        elif path == "/api/agent/plugins":
            self._json(200, _plugins_summary())
        elif path == "/api/agent/wizard":
            self._json(200, _wizard(q.get("dataset"), q.get("task", "relation_eval"), q.get("model_id")))
        elif path == "/api/agent/errors":
            self._json(200, _errors(q.get("id")))
        elif path == "/api/agent/history":
            self._json(200, _history())
        elif path == "/api/agent/memory":
            self._json(200, _memory(q))
        elif path == "/api/agent/job":
            self._json(200, _job_view(q.get("id")))
        elif path == "/api/agent/result":
            self._json(200, _result(q.get("id")))
        elif path == "/api/agent/model-diagnostics":
            try:
                self._json(200, {"ok": True, "report": _model_diagnostics(q)})
            except AgentError as exc:
                self._json(400, {"ok": False, "error": str(exc)})
        elif path == "/api/agent/data-versions":
            try:
                from agent.data_versions import list_versions, compare_versions
                cfg = load_config()
                if q.get("compare_a") and q.get("compare_b"):
                    return self._json(200, {"ok": True, "compare": compare_versions(
                        q.get("compare_a"), q.get("compare_b"))})
                self._json(200, {"ok": True, "versions": list_versions(
                    q.get("version_root") or p14_workspace.versions_root(cfg))})
            except Exception as exc:
                self._json(400, {"ok": False, "error": str(exc)})
        elif path == "/api/agent/review":
            try:
                from agent.review_store import list_reviews, export
                cfg = load_config()
                if q.get("export"):
                    path = q.get("export") if q.get("export") != "1" else os.path.join(
                        p14_workspace.review_root(cfg), "exports", time.strftime("%Y%m%d-%H%M%S") + "-review.jsonl")
                    return self._json(200, {"ok": True, "export": export(q.get("dataset_id"), path, cfg=cfg)})
                rv = list_reviews(
                    dataset_id=q.get("dataset_id"), issue_code=q.get("issue_code"),
                    status=q.get("status"), cfg=cfg,
                    page=int(q.get("page") or 0) or None,
                    page_size=int(q.get("page_size") or 0) or None,
                    keyword=q.get("keyword"))
                if isinstance(rv, dict):
                    payload = {"ok": True}
                    payload.update(rv)
                    self._json(200, payload)
                else:
                    self._json(200, {"ok": True, "items": rv})
            except Exception as exc:
                self._json(400, {"ok": False, "error": str(exc)})
        elif path == "/api/agent/dataset-row":
            try:
                from agent.data_diagnostics import _read_jsonl
                cfg = load_config()
                dataset = q.get("dataset_id")
                if not dataset:
                    raise AgentError("dataset_id is required")
                alias = p14_workspace.get_dataset(dataset, cfg=cfg)
                path = alias.get("path") if alias else dataset
                rows = _read_jsonl(path)
                idx = int(q.get("row_index") or -1)
                key = q.get("row_key") or ""
                row = None
                if 0 <= idx < len(rows):
                    row = rows[idx]
                elif key:
                    for i, item in enumerate(rows):
                        rid = str(item.get("id")) if isinstance(item, dict) else ""
                        if rid == key or rid + "#0" == key:
                            row, idx = item, i
                            break
                if row is None:
                    raise AgentError("row not found")
                self._json(200, {"ok": True, "row": row, "row_index": idx,
                                 "row_key": key or str(row.get("id")),
                                 "original_id": row.get("id"), "dataset_path": path})
            except Exception as exc:
                self._json(400, {"ok": False, "error": str(exc)})
        elif path == "/api/agent/workbench/resources":
            try:
                cfg = load_config()
                from agent.workbench_service import list_runs
                self._json(200, {"ok": True, "workspace": p14_workspace.workspace_info(cfg),
                                 "runs": list_runs(cfg)})
            except Exception as exc:
                self._json(400, {"ok": False, "error": str(exc)})
        elif path == "/api/agent/yuejian/status":
            try:
                from agent.yuejian_pipeline import pipeline_status
                cfg = load_config()
                model_dir = _resolve_yuejian_model({"model_alias": q.get("model_alias"),
                                                    "model_dir": q.get("model_dir")}, cfg)
                label_order = _parse_label_order(q.get("label_order"))
                self._json(200, {"ok": True, "status": pipeline_status(
                    cfg=cfg, model_dir=model_dir, label_order=label_order)})
            except Exception as exc:
                self._json(400, {"ok": False, "error": str(exc)})
        elif path == "/api/agent/artifact":
            try:
                data, ctype = _artifact(q.get("id"), q.get("path"))
                self._send(200, data, ctype)
            except AgentError as exc:
                self._json(404, {"ok": False, "error": str(exc)})
        elif path == "/api/agent/export":
            payload = _result(q.get("id"))
            fmt = q.get("format", "md")
            if fmt == "json":
                self._send(200, json.dumps(payload, ensure_ascii=False, default=_json_default),
                           "application/json; charset=utf-8")
            else:
                self._send(200, payload.get("report") or "# 无报告\n", "text/markdown; charset=utf-8")
        else:
            self._json(404, {"ok": False, "error": "not found"})

    def do_POST(self):
        path = self.path.split("?", 1)[0]
        q = dict(urllib.parse.parse_qsl(self.path.split("?", 1)[1])) if "?" in self.path else {}
        length = int(self.headers.get("Content-Length", 0) or 0)
        if path in ("/api/agent/imports/dataset", "/api/agent/imports/predictions"):
            try:
                data = self.rfile.read(length) if length else b""
                if path.endswith("/dataset"):
                    return self._json(200, {"ok": True, "dataset": _import_dataset(data, q)})
                return self._json(200, {"ok": True, "prediction": _import_predictions(data, q)})
            except (AgentError, OSError, ValueError) as exc:
                return self._json(400, {"ok": False, "error": str(exc), "error_code": "IMPORT_FAILED"})
        raw = self.rfile.read(length).decode("utf-8") if length else "{}"
        try:
            body = json.loads(raw or "{}")
            if self.path == "/api/agent/plan":
                return self._json(200, {"ok": True, "plan": _plan(body)})
            if self.path == "/api/agent/review/decision":
                from agent.review_store import decide
                return self._json(200, {"ok": True, "decision": decide(
                    body.get("review_id"), body.get("status"), body.get("note") or "",
                    reviewer=body.get("reviewer") or "local-user")})
            if self.path == "/api/agent/review/export":
                from agent.review_store import export
                cfg = load_config()
                path = body.get("path") or os.path.join(p14_workspace.review_root(cfg), "exports",
                                                       time.strftime("%Y%m%d-%H%M%S") + "-review.jsonl")
                return self._json(200, {"ok": True, "export": export(body.get("dataset_id"), path, cfg=cfg)})
            if self.path == "/api/agent/imports/model":
                return self._json(200, {"ok": True, "model": _import_model(body)})
            if self.path == "/api/agent/workbench/run":
                return self._json(200, _run_workbench(body))
            if self.path == "/api/agent/claim-check":
                from agent.claim_verify import run_single
                return self._json(200, {"ok": True, "report": run_single(
                    answer=body.get("answer"), claim=body.get("claim"), evidence=body.get("evidence"),
                    model_dir=body.get("model_dir"), source_id=body.get("id"))})
            if self.path == "/api/agent/claim-eval":
                from agent.claim_verify import evaluate_batch, error_taxonomy
                from agent.data_diagnostics import _read_jsonl
                if body.get("batch"):
                    rows = body["batch"]
                elif body.get("dataset"):
                    rows = _read_jsonl(_resolve_dataset(body["dataset"]))
                else:
                    raise AgentError("claim-eval needs batch rows or dataset")
                result = evaluate_batch(rows, answer_field=body.get("answer_field") or "answer",
                                        evidence_field=body.get("evidence_field") or "evidence",
                                        claim_field=body.get("claim_field"), model_dir=body.get("model_dir"))
                result["error_taxonomy"] = error_taxonomy(result.get("rows") or [])
                return self._json(200, {"ok": True, "report": result})
            if self.path == "/api/agent/model-diagnostics":
                try:
                    return self._json(200, {"ok": True, "report": _model_diagnostics(body)})
                except AgentError as exc:
                    return self._json(400, {"ok": False, "error": str(exc)})
            if self.path == "/api/agent/data-diagnostics":
                try:
                    return self._json(200, {"ok": True, "report": _data_diagnostics(body)})
                except (AgentError, OSError, ValueError) as exc:
                    return self._json(400, {"ok": False, "error": str(exc)})
            if self.path == "/api/agent/reliability":
                try:
                    return self._json(200, {"ok": True, "report": _reliability(body)})
                except (AgentError, OSError, ValueError) as exc:
                    return self._json(400, {"ok": False, "error": str(exc)})
            if self.path == "/api/agent/reliability/export":
                try:
                    report = _reliability(body)
                    root = p14_workspace.workspace_root(load_config())
                    reports = os.path.join(root, "reports")
                    os.makedirs(reports, exist_ok=True)
                    path = os.path.join(reports, "reliability-" + time.strftime("%Y%m%d-%H%M%S") + ".json")
                    with open(path, "w", encoding="utf-8", newline="\n") as fh:
                        json.dump(report, fh, ensure_ascii=False, indent=2)
                        fh.write("\n")
                    return self._json(200, {"ok": True, "report": report, "report_path": path})
                except (AgentError, OSError, ValueError) as exc:
                    return self._json(400, {"ok": False, "error": str(exc)})
            if self.path == "/api/agent/yuejian/run":
                from agent.yuejian_pipeline import run_pipeline
                from agent import __version__ as _app_version
                cfg = load_config()
                model_dir = _resolve_yuejian_model(body, cfg)
                use_model = body.get("use_model")
                if use_model is None:
                    use_model = bool(model_dir)
                order = _parse_label_order(body.get("label_order"))
                report = run_pipeline(
                    body.get("claim") or body.get("answer") or "", body.get("evidence") or "",
                    cfg=cfg, use_model=bool(use_model), model_dir=model_dir, label_order=order)
                relation = (report.get("stages") or {}).get("relation_verifier") or {}
                report["provenance"] = {
                    "software_version": _app_version,
                    "model_alias": str(body.get("model_alias") or body.get("model") or ""),
                    "model_dir": model_dir,
                    "label_order": order or (relation.get("model") or {}).get("label_order"),
                    "label_order_source": (relation.get("model") or {}).get("label_order_source"),
                    "actual_method": report.get("actual_method"),
                    "model_status": report.get("model_status"),
                }
                return self._json(200, {"ok": True, "report": report})
            if self.path == "/api/agent/yuejian/compare":
                from agent.yuejian_pipeline import compare_baseline
                from agent.data_diagnostics import _read_jsonl
                cfg = load_config()
                model_dir = _resolve_yuejian_model(body, cfg)
                rows = body.get("batch") or []
                if body.get("dataset"):
                    rows = _read_jsonl(_resolve_dataset(body["dataset"]))
                return self._json(200, {"ok": True, "report": compare_baseline(
                    rows, cfg=cfg, use_model=bool(body.get("use_model", True)),
                    model_dir=model_dir, label_order=_parse_label_order(body.get("label_order")))})
            if self.path == "/api/agent/plugins/toggle":
                from agent.plugins.state import set_enabled
                if not body.get("id"):
                    return self._json(400, {"ok": False, "error": "plugin id is required"})
                return self._json(200, {"ok": True, "state": set_enabled(
                    body["id"], bool(body.get("enabled")))})
            if self.path == "/api/agent/run":
                return self._json(200, _start_run(body))
            if self.path == "/api/agent/control":
                return self._json(200, _control(body))
            if self.path == "/api/agent/resume":
                return self._json(200, _resume(body))
            if self.path == "/api/agent/models/connect":
                from agent.config_store import save_model
                cfg = load_config()
                return self._json(200, {"ok": True, "model": save_model(
                    body.get("alias"), body.get("path"), body.get("task"), cfg=cfg)})
            if self.path == "/api/agent/wizard":
                return self._json(200, _wizard(body.get("dataset"), body.get("task", "relation_eval"),
                                               body.get("model_id")))
            if self.path == "/api/agent/datasets/import":
                from agent.config_store import save_dataset
                cfg = load_config()
                return self._json(200, {"ok": True, "dataset": save_dataset(
                    body.get("alias"), body.get("path"), cfg=cfg)})
            if self.path == "/api/agent/memory/note":
                cfg = load_config()
                project = body.get("project") or cfg.get("project")
                if not project:
                    raise AgentError("memory project is not configured")
                store = MemoryStore(cfg.get("runs_root"), project)
                store.add_note(body.get("record_id"), body.get("text"))
                return self._json(200, {"ok": True})
            if self.path == "/api/agent/memory/resume-plan":
                cfg = load_config()
                project = body.get("project") or cfg.get("project")
                if not project:
                    raise AgentError("memory project is not configured")
                store = MemoryStore(cfg.get("runs_root"), project)
                return self._json(200, {"ok": True, "draft": store.resume_plan(body.get("record_id"))})
            return self._json(404, {"ok": False, "error": "not found"})
        except AgentError as exc:
            return self._json(200, {"ok": False, "error": str(exc)})
        except ValueError as exc:
            return self._json(400, {"ok": False, "error": "bad JSON: %s" % exc})
        except Exception as exc:  # noqa: BLE001
            return self._json(200, {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)})


def main(argv=None):
    global _HTML
    from agent.studio_ui import STUDIO_HTML
    _HTML = STUDIO_HTML
    ap = argparse.ArgumentParser(description="YueJian Agent Studio (127.0.0.1 only)")
    ap.add_argument("--port", type=int, default=8877)
    ap.add_argument("--no-open", action="store_true")
    args = ap.parse_args(argv)
    try:
        httpd = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    except OSError:
        print("port %s busy; choose another --port" % args.port, file=sys.stderr)
        return 2
    print("Agent Studio: http://127.0.0.1:%d  (offline, 127.0.0.1 only)" % args.port)
    if not args.no_open:
        try:
            webbrowser.open("http://127.0.0.1:%d" % args.port)
        except Exception:
            pass
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
