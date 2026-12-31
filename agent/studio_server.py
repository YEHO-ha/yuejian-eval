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

_JOBS = {}
_LOCK = threading.Lock()
_HTML = None


def _json_default(o):
    return str(o)


def _safe_name(text):
    text = re.sub(r"[^0-9A-Za-z_.\-\u4e00-\u9fff]+", "-", str(text or "")).strip("-")
    return text[:60] or "agent-run"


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
    models = []
    for alias, entry in sorted((cfg.get("models") or {}).items()):
        models.append({"alias": alias, "task": entry.get("task"), "family": entry.get("family"),
                       "path": entry.get("path"), "labels": entry.get("labels"),
                       "max_length": entry.get("max_length"),
                       "authorized": bool((entry.get("authorization") or {}).get("approved"))})
    datasets = [{"alias": k, "path": v} for k, v in sorted(dataset_aliases(cfg).items())]
    return {"ok": True, "models": models, "datasets": datasets,
            "dataset_profiles": profile_all(cfg),
            "planner": planner_status("auto", cfg),
            "planners": {mode: planner_status(mode, cfg) for mode in ("auto", "rule", "local_llm", "compatible_api")},
            "runs_root": cfg.get("runs_root"),
            "project": cfg.get("project") or "default",
            "version": "1.0.0b1", "bind": "127.0.0.1",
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
                             "report_export": ["md", "json"]}}


def _resolve_dataset(alias_or_path):
    cfg = load_config()
    if alias_or_path in (cfg.get("datasets") or {}):
        return cfg["datasets"][alias_or_path]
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
    root = os.path.abspath(cfg["runs_root"])
    out = []
    if os.path.isdir(root):
        for name in sorted(os.listdir(root)):
            d = os.path.join(root, name)
            st = os.path.join(d, "pipeline_state.json")
            if not os.path.isfile(st):
                continue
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
                        "steps": len(state.get("steps") or [])})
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
    return {"ok": True, "datasets": profile_all(cfg)}


def _models():
    cfg = load_config()
    out = []
    for alias, entry in sorted((cfg.get("models") or {}).items()):
        out.append({"alias": alias, "task": entry.get("task"), "family": entry.get("family"),
                    "path": entry.get("path"),
                    "authorized": bool((entry.get("authorization") or {}).get("approved"))})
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
    run_dirs = body.get("run_dirs") or body.get("runs") or []
    if isinstance(run_dirs, str):
        run_dirs = [x.strip() for x in run_dirs.split(",") if x.strip()]
    return diagnose_runs(run_dirs, high_conf_threshold=float(body.get("high_conf_threshold") or 0.9),
                         weak_min_support=int(body.get("weak_min_support") or 3))


def _data_diagnostics(body):
    from agent.data_diagnostics import diagnose_dataset
    cfg = load_config()
    dataset = _resolve_dataset(body.get("dataset") or body.get("dataset_alias"))
    if not dataset:
        raise AgentError("dataset is required")
    version_root = body.get("version_root") or os.path.join(cfg["runs_root"], "_data_versions")
    result = diagnose_dataset(dataset, train_path=body.get("train_path"),
                              version_root=version_root,
                              text_field=body.get("text_field") or "evidence",
                              claim_field=body.get("claim_field"),
                              evidence_field=body.get("evidence_field"),
                              label_field=body.get("label_field"))
    from agent.data_diagnostics import export_review_queue
    review_dir = os.path.join(cfg["runs_root"], "_review")
    os.makedirs(review_dir, exist_ok=True)
    review_path = os.path.join(review_dir, time.strftime("%Y%m%d-%H%M%S") + "-review.jsonl")
    export_review_queue(result, review_path)
    result["review_queue"]["export_path"] = review_path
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
    return build_report(run_dir=body.get("run_dir"), span=span, error_rows=error_rows,
                        span_run_dir=body.get("span_run"))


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
                from agent.data_versions import list_versions
                cfg = load_config()
                self._json(200, {"ok": True, "versions": list_versions(
                    q.get("version_root") or os.path.join(cfg["runs_root"], "_data_versions"))})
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
        length = int(self.headers.get("Content-Length", 0) or 0)
        raw = self.rfile.read(length).decode("utf-8") if length else "{}"
        try:
            body = json.loads(raw or "{}")
            if self.path == "/api/agent/plan":
                return self._json(200, {"ok": True, "plan": _plan(body)})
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
