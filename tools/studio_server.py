"""YueJian Studio — local-first interactive eval workbench (stdio-free localhost Web UI).

Serves a single-page UI on 127.0.0.1 only (never a public interface) and computes everything with the
SAME engine the CLI uses (yuejian_eval.evaluate/compare/export_report, span_eval/span_backend). No metric
is re-implemented in JavaScript; the browser only renders what the Python core returns. Fully offline:
user files never leave the machine (no telemetry, no upload).

Flow: open → choose samples (+ optional predictions / baseline) → auto field-detect + manual mapping →
data check → run classification or character-span eval → metrics + per-sample errors (+span highlight) →
model comparison (paired by sample id, fixed denominator) → export JSON/CSV/Markdown.

CLI:
  python -m yuejian_tools.studio_server --port 8765 [--no-open]
  python tools/studio_server.py --port 8765
"""
import argparse
import base64
import csv
import io
import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import urllib.parse
import urllib.request
import zipfile
import uuid
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

_HERE = os.path.dirname(os.path.abspath(__file__))
# Set by POST /api/shutdown so a single-process launcher can stop gracefully (no OS kill needed).
_SHUTDOWN = threading.Event()
_JOBS = {}
_JOBS_LOCK = threading.Lock()
_ROOT = os.path.dirname(_HERE)
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)
import yuejian_eval as yj  # noqa: E402  (top-level module in source and installed wheel)

try:  # source checkout: tools.span_eval
    from tools.span_eval import build_spec as _span_build_spec, _validate_gold, _validate_preds, _metrics_md
except ImportError:  # installed package: yuejian_tools.span_eval
    from yuejian_tools.span_eval import build_spec as _span_build_spec, _validate_gold, _validate_preds, _metrics_md

try:  # span_backend is a top-level module in both source root and installed wheel
    from span_backend import char_span_prf
except ImportError:
    from tools.span_backend import char_span_prf

try:  # RC7 helpers (validation / quality / span csv / per-row stats)
    from tools import studio_rc7 as r7
    from tools import model_adapter as mad
except ImportError:
    from yuejian_tools import studio_rc7 as r7
    from yuejian_tools import model_adapter as mad

LABELS = ("supports", "refutes", "insufficient")
VERSION = getattr(yj, "VERSION", getattr(yj, "__version__", "0.6.0rc1"))


# ---------------------------------------------------------------- parsing helpers
def parse_rows(text):
    """Parse JSONL, a JSON array, or CSV text into a list of dict rows."""
    text = (text or "").strip()
    if not text:
        return []
    if text[0] in "[{":
        try:
            data = json.loads(text)
            if isinstance(data, list):
                return [r for r in data if isinstance(r, dict)]
        except ValueError:
            pass
        rows = []
        for i, line in enumerate(text.splitlines(), 1):
            if line.strip():
                try:
                    rows.append(json.loads(line))
                except ValueError as error:
                    raise ValueError("line %d: invalid JSON (%s)" % (i, error))
        return rows
    # CSV
    out = list(csv.DictReader(io.StringIO(text)))
    return out


def _pick(row, key):
    if not key:
        return None
    cur = row
    for part in str(key).split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return None
    return cur


def _norm_evidence(value):
    if value is None or value == "":
        return []
    if isinstance(value, list):
        out = []
        for i, e in enumerate(value):
            if isinstance(e, dict):
                out.append({"id": str(e.get("id") or ("E%d" % (i + 1))), "text": str(e.get("text", ""))})
            else:
                out.append({"id": "E%d" % (i + 1), "text": str(e)})
        return out
    if isinstance(value, str):
        s = value.strip()
        if s[:1] in "[{":
            try:
                parsed = json.loads(s)
                return _norm_evidence(parsed if isinstance(parsed, (list, dict)) else value)
            except ValueError:
                pass
        return [{"id": "E1", "text": value}]
    return [{"id": "E1", "text": str(value)}]


def _cols(rows):
    keys = []
    for r in rows[:50]:
        for k in r.keys():
            if k not in keys:
                keys.append(k)
    return keys


def auto_map(sample_rows, pred_rows):
    sc = set(_cols(sample_rows))

    def first(*names):
        for n in names:
            if n in sc:
                return n
        return ""

    m = {
        "s_id": first("id", "sample_id", "sid", "uid") or (sorted(sc)[0] if sc else ""),
        "s_question": first("question", "claim", "text", "query"),
        "s_answer": first("answer", "text", "claim", "passage"),
        "s_gold": (first("gold", "gold_label", "relation", "label") or ("reference.relation" if "reference" in sc else "")),
        "s_evidence": first("evidence", "evidence_text", "context"),
        "s_lang": first("lang", "language"),
        "s_group": first("group_id", "group", "source"),
    }
    pc = set(_cols(pred_rows)) if pred_rows else sc
    pm = {
        "p_id": (next(iter([n for n in ("id", "sample_id", "sid", "uid") if n in pc]), "") or (sorted(pc)[0] if pc else "")),
        "p_label": next(iter([n for n in ("pred", "prediction", "relation", "label", "pred_label") if n in pc]), ""),
        "p_status": next(iter([n for n in ("status",) if n in pc]), ""),
    }
    return {"samples": m, "preds": pm}


def task_guess(sample_rows, pred_rows):
    keys = set(_cols(sample_rows))
    if "gold_spans" in keys:
        return "span"
    return "classification"


# ---------------------------------------------------------------- canonical builders
def build_classification(sample_rows, pred_rows, mapping):
    sm = (mapping or {}).get("samples") or {}
    pm = (mapping or {}).get("preds") or {}
    samples = []
    evid_by_id = {}
    for i, row in enumerate(sample_rows):
        sid = _pick(row, sm.get("s_id"))
        sid = str(sid) if sid not in (None, "") else "row%d" % (i + 1)
        q = _pick(row, sm.get("s_question"))
        a = _pick(row, sm.get("s_answer"))
        q = str(q) if q not in (None, "") else (str(a) if a not in (None, "") else "")
        a = str(a) if a not in (None, "") else q
        ev = _norm_evidence(_pick(row, sm.get("s_evidence")))
        evid_by_id[sid] = [e["id"] for e in ev]
        gold = _pick(row, sm.get("s_gold"))
        if isinstance(gold, dict):
            gold = gold.get("relation")
        gold = str(gold).strip() if gold not in (None, "") else None
        samples.append({
            "id": sid, "question": q, "answer": a,
            "group_id": str(_pick(row, sm.get("s_group")) or "default"),
            "lang": str(_pick(row, sm.get("s_lang")) or "unknown"),
            "evidence": ev,
            "reference": {"relation": gold, "spans": None, "evidence_ids": None} if gold else None,
        })
    preds = []
    if pred_rows:
        for i, row in enumerate(pred_rows):
            pid = _pick(row, pm.get("p_id"))
            pid = str(pid) if pid not in (None, "") else samples[i]["id"] if i < len(samples) else "row%d" % (i + 1)
            status = str(_pick(row, pm.get("p_status")) or "completed")
            rec = {"id": pid, "status": status}
            if status == "completed":
                rel = _pick(row, pm.get("p_label"))
                rel = str(rel).strip() if rel not in (None, "") else "insufficient"
                rec["relation"] = rel
                if rel == "insufficient":
                    rec["evidence_ids"] = []
                else:
                    eids = evid_by_id.get(pid) or []
                    rec["evidence_ids"] = eids[:1]
                rec["spans"] = []
            else:
                rec["reason"] = str(_pick(row, "reason") or "imported non-completed")
            preds.append(rec)
    return samples, preds


def build_span(sample_rows, pred_rows, mapping):
    rows = []
    for i, row in enumerate(sample_rows):
        rid = _pick(row, "id") or ("row%d" % (i + 1))
        ans = _pick(row, "answer") or _pick(row, "text") or _pick(row, "context") or ""
        gs = _pick(row, "gold_spans")
        if isinstance(gs, str):
            try:
                gs = json.loads(gs)
            except ValueError:
                gs = None
        rec = {"id": str(rid), "answer": str(ans), "gold_spans": gs}
        src = _pick(row, "source")
        if src:
            rec["source"] = str(src)
        rows.append(rec)
    pred_map = {}
    for i, row in enumerate(pred_rows or []):
        rid = _pick(row, "id") or ("row%d" % (i + 1))
        st = _pick(row, "status") or "completed"
        spans = _pick(row, "spans") or []
        if isinstance(spans, str):
            try:
                spans = json.loads(spans)
            except ValueError:
                spans = []
        pred_map[str(rid)] = {"status": str(st), "spans": spans}
    return rows, pred_map


# ---------------------------------------------------------------- engine wrappers
def _tmp_write(dirpath, name, rows):
    p = os.path.join(dirpath, name)
    with open(p, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    return p


class JobCancelled(Exception):
    pass


def _confusion(items):
    labels = list(LABELS)
    matrix = {g: {p: 0 for p in labels} for g in labels}
    missing = {g: 0 for g in labels}
    for it in items:
        g = it.get("reference")
        if g not in labels:
            continue
        p = it.get("prediction")
        if it.get("status") != "completed" or p not in labels:
            missing[g] += 1
        else:
            matrix[g][p] += 1
    return {"labels": labels, "matrix": matrix, "missing": missing}


def _micro_weighted(items):
    from collections import defaultdict
    tp = defaultdict(int); fp = defaultdict(int); fn = defaultdict(int); support = defaultdict(int)
    n = 0
    for it in items:
        g = it.get("reference")
        if g not in LABELS:
            continue
        n += 1; support[g] += 1
        p = it.get("prediction") if it.get("status") == "completed" else None
        if p in LABELS:
            if g == p:
                tp[g] += 1
            else:
                fp[p] += 1; fn[g] += 1
        else:
            fn[g] += 1
    sum_tp = sum(tp.values()); sum_fp = sum(fp.values()); sum_fn = sum(fn.values())
    micro_p = sum_tp / (sum_tp + sum_fp) if (sum_tp + sum_fp) else None
    micro_r = sum_tp / (sum_tp + sum_fn) if (sum_tp + sum_fn) else None
    micro_f1 = (2 * micro_p * micro_r / (micro_p + micro_r)) if (micro_p and micro_r) else None
    wsum = 0.0; denom = 0
    for g in LABELS:
        s = support[g]
        if not s:
            continue
        p_ = tp[g] / (tp[g] + fp[g]) if (tp[g] + fp[g]) else 0.0
        r_ = tp[g] / (tp[g] + fn[g]) if (tp[g] + fn[g]) else 0.0
        f_ = (2 * p_ * r_ / (p_ + r_)) if (p_ + r_) else 0.0
        wsum += s * f_; denom += s
    return {"micro_f1": micro_f1, "micro_precision": micro_p, "micro_recall": micro_r,
            "weighted_f1": (wsum / denom) if denom else None}


def _decorate_items(result, samples, progress=None, cancel=None):
    entries = list(result.get("items", {}).items())
    total = len(entries)
    items = []
    acc_n = acc_hit = 0
    for idx, (sid, info) in enumerate(entries, 1):
        if cancel and cancel():
            raise JobCancelled()
        s = samples.get(sid, {})
        row = {"id": sid}
        row.update(info)
        row["question"] = s.get("question")
        row["answer"] = s.get("answer")
        row["evidence"] = s.get("evidence")
        row["lang"] = s.get("lang") or info.get("lang")
        if info.get("status") == "completed" and "reference" in info:
            acc_n += 1
            acc_hit += int(info.get("relation_ok") is True)
        items.append(row)
        if progress:
            progress("逐样本汇总", idx, total)
    result["accuracy"] = round(acc_hit / acc_n, 6) if acc_n else None
    return items


def _workdir():
    """A verified-writable scratch dir. Some confined sandboxes hand back an unusable TMP path, so we
    probe each candidate (explicit env, then cwd) by creating and removing a real file."""
    import uuid
    for base in (os.environ.get("YJ_STUDIO_TMP"), os.getcwd()):
        if not base:
            continue
        d = os.path.join(base, ".yjstudio_tmp_" + uuid.uuid4().hex[:8])
        try:
            os.makedirs(d)
            probe = os.path.join(d, ".probe")
            with open(probe, "w", encoding="utf-8") as fh:
                fh.write("x")
            os.unlink(probe)
            return d
        except OSError:
            continue
    return tempfile.mkdtemp(prefix="yjstudio_")


def run_classification(sample_rows, pred_rows, baseline_rows, mapping, progress=None, cancel=None):
    samples_c, preds_c = build_classification(sample_rows, pred_rows, mapping)
    tmp = _workdir()
    try:
        if progress:
            progress("构建引擎输入", 0, len(samples_c))
        sp = _tmp_write(tmp, "samples.jsonl", samples_c)
        pp = _tmp_write(tmp, "preds.jsonl", preds_c)
        samples = yj.load(sp)
        preds = yj.load(pp, samples)
        if cancel and cancel():
            raise JobCancelled()
        if progress:
            progress("运行引擎", 0, len(samples))
        res = yj.evaluate(samples, preds)
        items = _decorate_items(res, samples, progress, cancel)
        payload = {"ok": True, "task": "classification", "n_samples": len(samples), "items": items}
        if baseline_rows is not None:
            base_c = build_classification(sample_rows, baseline_rows, mapping)[1]
            bp = _tmp_write(tmp, "baseline.jsonl", base_c)
            base = yj.load(bp, samples)
            base_res = yj.evaluate(samples, base)
            yj.compare(base_res, res)  # mutates res items with outcome/changes
            payload["baseline_metrics"] = {k: v for k, v in base_res.items() if k != "items"}
            payload["regression"] = res.get("regression", {})
            payload["items"] = _decorate_items(res, samples)  # re-decorate after compare
            payload["baseline_confusion"] = _confusion(payload["items"])
        payload["metrics"] = {k: v for k, v in res.items() if k != "items"}  # includes accuracy
        payload["metrics"].update(_micro_weighted(payload["items"]))
        payload["confusion"] = _confusion(payload["items"])
        return payload
    finally:
        for f in os.listdir(tmp):
            try:
                os.unlink(os.path.join(tmp, f))
            except OSError:
                pass
        os.rmdir(tmp)


def run_span(sample_rows, pred_rows, mapping, progress=None, cancel=None):
    if progress:
        progress("解析数据", 0, len(sample_rows))
    gold, pred_map = build_span(sample_rows, pred_rows, mapping)
    _validate_gold(gold)
    answer_by_id = {r["id"]: r["answer"] for r in gold}
    _validate_preds(pred_map, answer_by_id)
    if cancel and cancel():
        raise JobCancelled()
    if progress:
        progress("运行引擎", 0, len(gold))
    m = char_span_prf(gold, pred_map)
    per = r7.per_row_span(gold, pred_map)
    return {"ok": True, "task": "span", "n_samples": len(gold), "metrics": m,
            "gold": gold, "pred": pred_map, "per_sample": per}


def _dataset_name(idx, did):
    for d in idx.get("datasets", []):
        if d.get("id") == did:
            return d.get("name")
    return None


_SENSITIVE_KEY = re.compile(r"(api[_-]?key|access[_-]?token|auth[_-]?token|token|secret|password|passwd|authorization|credential)", re.I)
_SECRET_VALUE = re.compile(
    r"(sk-[A-Za-z0-9_-]{8,}"
    r"|gh[pousr]_[A-Za-z0-9]{20,}"
    r"|github_pat_[A-Za-z0-9_]{20,}"
    r"|AKIA[0-9A-Z]{16}"
    r"|xox[baprs]-[A-Za-z0-9-]{10,}"
    r"|Bearer\s+[A-Za-z0-9._~+/-]{8,}={0,2}"
    r"|eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,})", re.I)
_KV_SECRET = re.compile(
    r"(?i)(api[_-]?key|access[_-]?token|auth[_-]?token|token|secret|password|passwd|authorization|credential)"
    r"\s*[:=]\s*[\"']?([^\s\"',;&}]+)")


def _sanitize_obj(obj, secrets=None):
    """Recursively mask secret-looking keys/values before packaging or logging."""
    if secrets is None:
        secrets = set()
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if _SENSITIVE_KEY.search(str(k)):
                if v not in (None, "", [], {}):
                    secrets.add(str(v))
                out[k] = "***REDACTED***"
            else:
                out[k] = _sanitize_obj(v, secrets)
        return out
    if isinstance(obj, list):
        return [_sanitize_obj(x, secrets) for x in obj]
    if isinstance(obj, str):
        for m in _KV_SECRET.finditer(obj):
            secrets.add(m.group(2))
        return _sanitize_text(obj, secrets)
    return obj


def _collect_secret_values(obj, secrets=None):
    """Collect values under sensitive keys plus key=value forms anywhere in strings."""
    if secrets is None:
        secrets = set()
    if isinstance(obj, dict):
        for k, v in obj.items():
            if _SENSITIVE_KEY.search(str(k)) and v not in (None, "", [], {}):
                secrets.add(str(v))
            _collect_secret_values(v, secrets)
    elif isinstance(obj, list):
        for x in obj:
            _collect_secret_values(x, secrets)
    elif isinstance(obj, str):
        for m in _KV_SECRET.finditer(obj):
            secrets.add(m.group(2))
    return secrets


def _sanitize_text(text, secrets=None):
    if not isinstance(text, str):
        return text
    for value in sorted((secrets or set()), key=len, reverse=True):
        if len(value) >= 3:
            text = text.replace(value, "***REDACTED***")
    text = _SECRET_VALUE.sub("***REDACTED***", text)
    text = _KV_SECRET.sub(lambda m: m.group(1) + "=***REDACTED***", text)
    return text


def _sanitize_files(files, run):
    """Final safety net: sanitize every text artifact before ZIP packing/hashing."""
    secrets = _collect_secret_values(run)
    for name, content in list(files.items()):
        if isinstance(content, str):
            files[name] = _sanitize_text(content, secrets)
        else:
            files[name] = content
    return files


def _record_run_data(body, res):
    """Persist one run (callable from handler and background job)."""
    try:
        root = _data_root(); idx = _load_index(root)
        m = res.get("metrics", {}) or {}
        if res.get("task") == "span":
            summ = {k: m.get(k) for k in ("f1", "precision", "recall")}
        else:
            summ = {k: m.get(k) for k in ("macro_f1", "accuracy", "micro_f1", "weighted_f1")}
        run = {"id": "run_" + uuid.uuid4().hex[:10], "ts": _now(), "task": res.get("task"),
               "dataset_id": body.get("dataset_id") or None,
               "dataset_name": body.get("dataset_name") or _dataset_name(idx, body.get("dataset_id")),
               "n_samples": res.get("n_samples"), "metrics": summ, "status": "ok",
               "params": body.get("mapping") or {},
               "config": {"task": res.get("task"), "dataset_id": body.get("dataset_id") or None,
                          "mapping": body.get("mapping") or {},
                          "baseline": bool(body.get("baseline_text"))}}
        idx.setdefault("runs", []).insert(0, run)
        idx["runs"] = idx["runs"][:200]
        _save_index(root, idx)
        return run
    except OSError:
        return None


def _templates():
    cls_s = '{"id":"c1","question":"Q1","answer":"A1","evidence":[{"id":"E1","text":"..."}],"gold":"supports"}\n{"id":"c2","question":"Q2","answer":"A2","evidence":[{"id":"E1","text":"..."}],"gold":"refutes"}\n'
    cls_p = '{"id":"c1","pred":"supports"}\n{"id":"c2","pred":"insufficient"}\n'
    span_s = '{"id":"s1","answer":"苹果属于水果","gold_spans":[[0,2]]}\n'
    span_p = '{"id":"s1","status":"completed","spans":[{"start":0,"end":2}]}\n'
    return {"ok": True,
            "classification": {"samples": cls_s, "preds": cls_p},
            "span": {"samples": span_s, "preds": span_p}}




def _infer_root():
    root = _data_root()
    d = os.path.join(root, "inferences")
    os.makedirs(d, exist_ok=True)
    return d


def _dataset_texts(did):
    root = _data_root(); idx = _load_index(root)
    meta = next((d for d in idx.get("datasets", []) if d["id"] == did), None)
    if not meta:
        raise ValueError("dataset not found: %s" % did)
    ddir = os.path.join(root, "datasets", did)
    def rd(name):
        p = os.path.join(ddir, name)
        return open(p, encoding="utf-8-sig").read() if os.path.exists(p) else ""
    return meta, rd("samples.jsonl"), rd("preds.jsonl"), rd("baseline.jsonl")


def _adapter_env_defaults(adapter_id, cfg):
    cfg = dict(cfg or {})
    if os.environ.get("YJ_LOCAL_MODEL_DIR") and not cfg.get("model_dir"):
        cfg["model_dir"] = os.environ["YJ_LOCAL_MODEL_DIR"]
    if os.environ.get("YJ_LOCAL_MODEL_CODE_DIR") and not cfg.get("code_dir"):
        cfg["code_dir"] = os.environ["YJ_LOCAL_MODEL_CODE_DIR"]
    return cfg


def _infer_run(job, body):
    job["status"] = "running"
    proc = None
    try:
        adapter_id = body.get("adapter_id")
        cfg = _adapter_env_defaults(adapter_id, body.get("config") or {})
        task = body.get("task") or "classification"
        if body.get("dataset_id"):
            meta, s_text, p_text, b_text = _dataset_texts(body["dataset_id"])
            dataset_meta = meta
        else:
            s_text = body.get("samples_text") or ""
            p_text = body.get("preds_text") or ""
            b_text = ""
            dataset_meta = {"id": None, "name": "ad-hoc"}
        samples = parse_rows(s_text)
        if not samples:
            raise ValueError("no samples to infer")
        job["progress"] = {"stage": "预检适配器", "processed": 0, "total": len(samples), "errors": 0}
        if job["_cancel"]:
            raise JobCancelled()
        adapter = mad.get_adapter(adapter_id, cfg)
        model_python = body.get("model_python") or cfg.get("python_exe") or os.environ.get("YJ_MODEL_PYTHON")
        use_sub = adapter_id.startswith("local-hf") and bool(model_python)
        if use_sub:
            v = adapter.validate_config()
            hard = [e for e in v.get("errors", []) if e.get("code") != "missing_dependency"]
            if hard:
                raise ValueError("适配器不可用：%s" % "; ".join(e.get("message", "") for e in hard))
            job["log"].append("模型文件校验通过；torch/transformers 依赖由独立 ML 解释器提供")
        else:
            st = adapter.status()
            if st.get("status") != mad.STATUS_READY:
                raise ValueError("适配器不可用：%s%s" % (st.get("status"), ("：" + st.get("detail", "")) if st.get("detail") else ""))
        iid = "inf_" + uuid.uuid4().hex[:10]
        idir = os.path.join(_infer_root(), iid); os.makedirs(idir, exist_ok=True)
        started = _now(); t0 = __import__("time").time()
        if use_sub:
            cfgp = os.path.join(idir, "adapter_config.json")
            with open(cfgp, "w", encoding="utf-8", newline="\n") as f:
                json.dump(cfg, f, ensure_ascii=False)
            sp = os.path.join(idir, "samples_in.jsonl")
            with open(sp, "w", encoding="utf-8", newline="\n") as f:
                for row in samples:
                    f.write(json.dumps(row, ensure_ascii=False) + "\n")
            outp = os.path.join(idir, "worker_result.json")
            worker = os.path.join(_HERE, "infer_worker.py")
            env = dict(os.environ)
            env["PYTHONPATH"] = _ROOT + os.pathsep + env.get("PYTHONPATH", "")
            env["PYTHONIOENCODING"] = "utf-8"
            job["log"].append("使用独立 ML 解释器：%s" % model_python)
            proc = subprocess.Popen([model_python, worker, "--adapter", adapter_id, "--config", cfgp,
                                     "--samples", sp, "--task", task, "--out", outp],
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                    encoding="utf-8", errors="replace", env=env)
            for line in proc.stdout:
                line = line.rstrip("\n")
                if line.startswith("PROGRESS\t"):
                    _, stage, i, n = line.split("\t")
                    _job_progress(job, stage, int(i), int(n))
                    if job["_cancel"]:
                        proc.terminate()
                        raise JobCancelled()
            rc = proc.wait()
            err = proc.stderr.read() if proc.stderr else ""
            if rc != 0 and not os.path.exists(outp):
                raise ValueError("推理子进程失败 rc=%s %s" % (rc, err[-800:]))
            with open(outp, encoding="utf-8-sig") as f:
                result = json.load(f)
            if result.get("status") == "failed" and not result.get("predictions"):
                raise ValueError(result.get("error") or "推理失败")
        else:
            result = adapter.predict_batch(samples, task=task,
                                           progress=lambda stg, i, n: (progress_update(job, stg, i, n)),
                                           cancel=lambda: job["_cancel"])
        elapsed = round(__import__("time").time() - t0, 2)
        preds = mad.to_engine_preds(result, task=task)
        failed = result.get("failed") or []
        pp = os.path.join(idir, "preds.jsonl")
        with open(pp, "w", encoding="utf-8", newline="\n") as f:
            for row in preds:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        fp = os.path.join(idir, "failed.jsonl")
        with open(fp, "w", encoding="utf-8", newline="\n") as f:
            for row in failed:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        meta = {"inference_id": iid, "job_id": job["id"], "created": started,
                "finished": _now(), "elapsed_sec": elapsed,
                "dataset_id": dataset_meta.get("id"), "dataset_name": dataset_meta.get("name"),
                "dataset_version": dataset_meta.get("version"), "dataset_sha256": dataset_meta.get("sha256"),
                "adapter": result.get("adapter") or adapter.metadata(),
                "adapter_id": adapter_id, "task": task,
                "config": {k: v for k, v in cfg.items() if k not in ("api_key", "key", "token")},
                "input_samples": len(samples), "completed": result.get("counts", {}).get("completed", len(preds)),
                "failed": len(failed), "cancelled": result.get("counts", {}).get("cancelled", 0),
                "status": result.get("status"), "coverage": round(len(preds) / max(1, len(samples)), 4),
                "schema_version": mad.SCHEMA_VERSION,
                "preds_path": "preds.jsonl", "preds_sha256": r7.sha256_text(open(pp, encoding="utf-8-sig").read()),
                "failed_path": "failed.jsonl"}
        mp = os.path.join(idir, "meta.json")
        with open(mp, "w", encoding="utf-8", newline="\n") as f:
            json.dump(meta, f, ensure_ascii=False, indent=2)
        root = _data_root(); idx = _load_index(root)
        idx.setdefault("inferences", []).insert(0, meta)
        _save_index(root, idx)
        job["result"] = {"inference": meta, "preview": preds[:5], "task": task,
                         "dataset_id": meta["dataset_id"]}
        job["progress"] = {"stage": "完成", "processed": len(samples), "total": len(samples),
                           "errors": len(failed)}
        job["status"] = "done"
    except JobCancelled:
        job["status"] = "cancelled"; job["log"].append("已取消，已完成结果若存在会保留为 partial")
        if proc and proc.poll() is None:
            proc.terminate()
    except Exception as exc:  # noqa: BLE001
        job["status"] = "error"; job["error"] = "%s: %s" % (type(exc).__name__, exc)
        job["log"].append(job["error"])


def progress_update(job, stage, processed, total):
    _job_progress(job, stage, processed, total)
    if job["_cancel"]:
        raise JobCancelled()


def _new_job(body, kind="eval"):
    jid = "job_" + uuid.uuid4().hex[:10]
    job = {"id": jid, "status": "queued", "created": _now(), "kind": kind,
           "progress": {"stage": "排队", "processed": 0, "total": 0, "errors": 0},
           "log": [], "result": None, "error": None, "_cancel": False}
    with _JOBS_LOCK:
        _JOBS[jid] = job
    target = _infer_run if kind == "infer" else _job_run
    threading.Thread(target=target, args=(job, body), daemon=True).start()
    return job


def _job_progress(job, stage, processed, total):
    job["progress"] = {"stage": stage, "processed": processed, "total": total,
                       "errors": job["progress"].get("errors", 0)}


def _job_run(job, body):
    job["status"] = "running"
    try:
        s_rows = parse_rows(body.get("samples_text", ""))
        p_rows = parse_rows(body.get("preds_text", "")) if body.get("preds_text") else []
        base_rows = parse_rows(body.get("baseline_text", "")) if body.get("baseline_text") else None
        task = body.get("task") or task_guess(s_rows, p_rows)
        mapping = body.get("mapping") or (auto_map(s_rows, p_rows) if task != "span" else None)
        v = r7.validate(s_rows, p_rows, task, mapping)
        job["progress"]["errors"] = len(v.get("errors") or [])
        job["log"].append("校验完成：%d 条错误" % job["progress"]["errors"])

        def progress(stage, proc, total):
            _job_progress(job, stage, proc, total)
            if job["_cancel"]:
                raise JobCancelled()

        if task == "span":
            res = run_span(s_rows, p_rows, mapping, progress, lambda: job["_cancel"])
        else:
            if not p_rows:
                raise ValueError("classification needs a predictions file")
            res = run_classification(s_rows, p_rows, base_rows, mapping, progress, lambda: job["_cancel"])
        job["log"].append("引擎完成：n=%s" % res.get("n_samples"))
        if res.get("ok") and body.get("record"):
            res["run"] = _record_run_data(body, res)
        job["result"] = res
        job["progress"] = {"stage": "完成", "processed": res.get("n_samples") or 0,
                           "total": res.get("n_samples") or 0, "errors": job["progress"].get("errors", 0)}
        job["status"] = "done" if res.get("ok") else "error"
        if not res.get("ok"):
            job["error"] = res.get("error")
    except JobCancelled:
        job["status"] = "cancelled"; job["log"].append("已取消")
    except Exception as exc:  # noqa: BLE001
        job["status"] = "error"; job["error"] = "%s: %s" % (type(exc).__name__, exc)
        job["log"].append(job["error"])


def _export(payload, fmt, title):
    task = payload.get("task")
    if task == "span":
        m = payload["metrics"]
        if fmt == "json":
            return "span_metrics.json", json.dumps({"title": title, "metrics": m}, ensure_ascii=False, indent=2)
        if fmt == "md":
            return "span_report.md", _metrics_md(m, title)
        raise ValueError("span export supports json/md, not %r" % fmt)
    # classification: rebuild result dict minimisation for export_report
    metrics = dict(payload["metrics"])
    metrics["items"] = {it["id"]: {k: it.get(k) for k in
                        ("status", "lang", "prediction", "reference", "relation_ok", "span_ok", "citation_ok")}
                        for it in payload.get("items", [])}
    body = yj.export_report(metrics, fmt=fmt, share=False)
    ext = {"json": "json", "md": "md", "csv": "csv"}[fmt]
    return "report." + ext, body


def _span_html(m, title):
    rows = "".join("<tr><td>%s</td><td>%s</td></tr>" % (k, m.get(k)) for k in
                   ("n_rows", "precision", "recall", "f1", "char_tp", "char_fp", "char_fn",
                    "gold_unknown", "unknown", "failed", "partial", "clean_rows",
                    "clean_scored", "clean_false_alarm_rate"))
    return ('<!doctype html><html><head><meta charset="utf-8"><title>%s</title>'
            '<style>body{font:14px system-ui;margin:24px}table{border-collapse:collapse}'
            'td,th{border:1px solid #ccc;padding:6px 10px}th{background:#eee}</style></head><body>'
            '<h2>%s</h2><table><tr><th>metric</th><th>value</th></tr>%s</table></body></html>'
            % (title, title, rows))


def export_html(body, title):
    """Rebuild from the user's real file text and render the SAME engine output as a standalone HTML."""
    s_rows = parse_rows(body.get("samples_text", ""))
    p_rows = parse_rows(body.get("preds_text", "")) if body.get("preds_text") else []
    mapping = body.get("mapping") or auto_map(s_rows, p_rows)
    task = body.get("task") or task_guess(s_rows, p_rows)
    if task == "span":
        gold, pred_map = build_span(s_rows, p_rows, mapping)
        _validate_gold(gold)
        _validate_preds(pred_map, {r["id"]: r["answer"] for r in gold})
        m = char_span_prf(gold, pred_map)
        return "span_report.html", _span_html(m, title)
    samples_c, preds_c = build_classification(s_rows, p_rows, mapping)
    tmp = _workdir()
    try:
        sp = _tmp_write(tmp, "s.jsonl", samples_c)
        pp = _tmp_write(tmp, "p.jsonl", preds_c)
        samples = yj.load(sp)
        preds = yj.load(pp, samples)
        res = yj.evaluate(samples, preds)
        html = yj.render(res, samples, preds, include_text=True)
        return "report.html", html
    finally:
        for f in os.listdir(tmp):
            try:
                os.unlink(os.path.join(tmp, f))
            except OSError:
                pass
        try:
            os.rmdir(tmp)
        except OSError:
            pass


# ---------------------------------------------------------------- local project store (datasets + run history)
def _data_root():
    """Return a writable, persistent Studio data directory (first writable candidate)."""
    cands = []
    if os.environ.get("YJ_STUDIO_HOME"):
        cands.append(os.environ["YJ_STUDIO_HOME"])
    cands.append(os.path.join(os.getcwd(), ".yuejian_studio"))
    cands.append(os.path.join(os.path.expanduser("~"), ".yuejian_studio"))
    cands.append(os.path.join(tempfile.gettempdir(), ".yuejian_studio"))
    for c in cands:
        try:
            os.makedirs(c, exist_ok=True)
            probe = os.path.join(c, ".w")
            with open(probe, "w", encoding="utf-8") as f:
                f.write("ok")
            os.remove(probe)
            return c
        except OSError:
            continue
    raise RuntimeError("no writable Studio data directory")


def _now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _load_index(root):
    p = os.path.join(root, "index.json")
    if os.path.exists(p):
        try:
            with open(p, encoding="utf-8-sig") as f:
                return json.load(f)
        except (OSError, ValueError):
            pass
    return {"datasets": [], "runs": []}


def _save_index(root, idx):
    with open(os.path.join(root, "index.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(idx, f, ensure_ascii=False, indent=1)


# ---------------------------------------------------------------- HTTP layer
class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        data = body if isinstance(body, bytes) else str(body).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _json(self, code, obj):
        self._send(code, json.dumps(obj, ensure_ascii=False))

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        q = dict(urllib.parse.parse_qsl(self.path.split("?", 1)[1])) if "?" in self.path else {}
        if path in ("/", "/index.html"):
            self._send(200, STUDIO_HTML.encode("utf-8"), "text/html; charset=utf-8")
        elif path == "/api/health":
            self._json(200, {"ok": True, "app": "yuejian-studio", "version": VERSION,
                             "engine": "yuejian_eval", "bind": "127.0.0.1"})
        elif path == "/api/demo":
            self._json(200, self._demo())
        elif path == "/api/store":
            self._json(200, self._store_list())
        elif path == "/api/templates":
            self._json(200, _templates())
        elif path == "/api/job_status":
            self._json(200, self._job_status(q.get("id")))
        elif path == "/api/adapters":
            mp = os.environ.get("YJ_MODEL_PYTHON", "")
            confs = {
                "local-hf": {"model_dir": os.environ.get("YJ_LOCAL_MODEL_DIR", "")},
                "local-hf-span": {"model_dir": os.environ.get("YJ_LOCAL_MODEL_DIR", ""),
                                  "code_dir": os.environ.get("YJ_LOCAL_MODEL_CODE_DIR", "")},
                "openai-compatible": {"base_url": os.environ.get("YJ_OPENAI_BASE_URL", ""),
                                      "model": os.environ.get("YJ_OPENAI_MODEL", ""),
                                      "api_key_env": os.environ.get("YJ_OPENAI_KEY_ENV", "")},
            }
            cats = mad.catalog(confs)
            if mp:
                for a in cats:
                    if a.get("adapter_id", "").startswith("local-hf"):
                        v = mad.get_adapter(a["adapter_id"], confs.get(a["adapter_id"], {})).validate_config()
                        hard = [e for e in v.get("errors", []) if e.get("code") != "missing_dependency"]
                        if not hard:
                            a["status"] = "ready"
                            a["status_detail"] = "依赖由独立 ML 解释器提供：%s" % mp
                            a["fix"] = ""
            self._json(200, {"ok": True, "adapters": cats, "model_python": mp})
        elif path == "/api/inference_list":
            root = _data_root(); idx = _load_index(root)
            self._json(200, {"ok": True, "inferences": idx.get("inferences", [])})
        elif path == "/api/settings":
            self._json(200, {"ok": True, "version": VERSION, "schema_version": mad.SCHEMA_VERSION,
                             "data_root": _data_root(), "bind": "127.0.0.1", "offline": True,
                             "model_python": os.environ.get("YJ_MODEL_PYTHON", ""),
                             "local_model_dir": os.environ.get("YJ_LOCAL_MODEL_DIR", ""),
                             "openai_key_present": bool(os.environ.get(os.environ.get("YJ_OPENAI_KEY_ENV", "YJ_OPENAI_KEY"), "")),
                             "tools": ["evaluate", "compare", "calibration", "selective_policy", "stress", "export_report"],
                             "shortcuts": [["Ctrl/Cmd+K", "聚焦当前页搜索"], ["Ctrl/Cmd+Enter", "运行评测"],
                                           ["Esc", "关闭弹窗"], ["Alt+1..6", "切换页面"]]})
        else:
            self._json(404, {"ok": False, "error": "not found"})

    def _demo(self):
        # Data ships INSIDE the package (yuejian_tools/data/span_w02); in a source checkout
        # that is tools/data/span_w02, so resolve relative to this module's own directory.
        d = os.path.join(_HERE, "data", "span_w02")
        try:
            with open(os.path.join(d, "spans_w02_samples.jsonl"), encoding="utf-8-sig") as f:
                s = f.read()
            with open(os.path.join(d, "w02_h0_preds.jsonl"), encoding="utf-8-sig") as f:
                p = f.read()
            return {"ok": True, "task": "span", "samples_text": s, "preds_text": p}
        except OSError as exc:
            return {"ok": False, "error": "demo data unavailable: %s" % exc}

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0) or 0)
        raw = self.rfile.read(length).decode("utf-8") if length else "{}"
        try:
            body = json.loads(raw or "{}")
        except ValueError as exc:
            return self._json(400, {"ok": False, "error": "bad request JSON: %s" % exc})
        try:
            if self.path == "/api/inspect":
                return self._api_inspect(body)
            if self.path == "/api/validate":
                return self._api_validate(body)
            if self.path == "/api/quality":
                return self._api_validate(body)
            if self.path == "/api/run":
                return self._api_run(body)
            if self.path == "/api/job_start":
                return self._json(200, {"ok": True, "job_id": _new_job(body)["id"]})
            if self.path == "/api/adapter_test":
                return self._api_adapter_test(body)
            if self.path == "/api/infer_start":
                return self._json(200, {"ok": True, "job_id": _new_job(body, kind="infer")["id"]})
            if self.path == "/api/inference_load":
                return self._json(200, self._api_inference_load(body))
            if self.path == "/api/inference_download":
                return self._json(200, self._api_inference_download(body))
            if self.path == "/api/dataset_diff":
                return self._json(200, self._api_dataset_diff(body))
            if self.path == "/api/run_zip":
                return self._json(200, self._api_run_zip(body))
            if self.path == "/api/job_status":
                return self._json(200, self._job_status(body.get("id")))
            if self.path == "/api/job_cancel":
                return self._json(200, self._job_cancel(body))
            if self.path == "/api/export":
                return self._api_export(body)
            if self.path == "/api/dataset_save":
                return self._json(200, self._dataset_save(body))
            if self.path == "/api/dataset_load":
                return self._json(200, self._dataset_load(body))
            if self.path == "/api/dataset_delete":
                return self._json(200, self._dataset_delete(body))
            if self.path == "/api/dataset_preview":
                return self._json(200, self._dataset_preview(body))
            if self.path == "/api/dataset_meta":
                return self._json(200, self._dataset_meta(body))
            if self.path == "/api/dataset_copy":
                return self._json(200, self._dataset_copy(body))
            if self.path == "/api/history_search":
                return self._json(200, self._history_search(body))
            if self.path == "/api/history_delete":
                return self._json(200, self._history_delete(body))
            if self.path == "/api/history_copy":
                return self._json(200, self._history_copy(body))
            if self.path == "/api/history_rerun":
                return self._json(200, self._history_rerun(body))
            if self.path == "/api/history_clear":
                if body.get("confirm", True) is False:
                    return self._json(200, {"ok": False, "error": "清空历史需要二次确认（confirm=true）"})
                root = _data_root(); idx = _load_index(root); idx["runs"] = []; _save_index(root, idx)
                return self._json(200, {"ok": True})
            if self.path == "/api/shutdown":
                _SHUTDOWN.set()
                return self._json(200, {"ok": True, "stopping": True})
            return self._json(404, {"ok": False, "error": "not found"})
        except ValueError as exc:
            return self._json(200, {"ok": False, "error": str(exc)})
        except Exception as exc:  # noqa: BLE001 - return readable error, never crash the server
            return self._json(200, {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)})

    def _api_adapter_test(self, body):
        aid = body.get("adapter_id")
        cfg = _adapter_env_defaults(aid, body.get("config") or {})
        try:
            adapter = mad.get_adapter(aid, cfg)
        except mad.AdapterError as exc:
            return self._json(200, {"ok": False, "error": exc.message, "error_code": exc.code, "fix": exc.fix})
        res = adapter.connect_test()
        if aid == "openai-compatible" and res.get("ok"):
            samples = parse_rows(body.get("samples_text") or "") if body.get("samples_text") else []
            if samples:
                res["preview"] = adapter.preview(samples[:1])
        return self._json(200, res)

    def _inference_find(self, iid):
        root = _data_root(); idx = _load_index(root)
        return next((x for x in idx.get("inferences", []) if x.get("inference_id") == iid), None)

    def _api_inference_load(self, body):
        meta = self._inference_find(body.get("id"))
        if not meta:
            return {"ok": False, "error": "inference not found"}
        base = os.path.join(_infer_root(), meta["inference_id"])
        preds = open(os.path.join(base, "preds.jsonl"), encoding="utf-8-sig").read() if os.path.exists(os.path.join(base, "preds.jsonl")) else ""
        if meta.get("dataset_id"):
            _, s_text, _, _ = _dataset_texts(meta["dataset_id"])
        else:
            s_text = ""
        return {"ok": True, "meta": meta, "samples_text": s_text, "preds_text": preds, "task": meta.get("task")}

    def _api_inference_download(self, body):
        meta = self._inference_find(body.get("id"))
        if not meta:
            return {"ok": False, "error": "inference not found"}
        base = os.path.join(_infer_root(), meta["inference_id"])
        which = body.get("which") or "preds"
        name = "preds.jsonl" if which == "preds" else "failed.jsonl"
        p = os.path.join(base, name)
        if not os.path.exists(p):
            return {"ok": False, "error": "%s not found" % name}
        return {"ok": True, "filename": "%s_%s" % (meta["inference_id"], name),
                "content": open(p, encoding="utf-8-sig").read()}

    def _api_dataset_diff(self, body):
        a = self._dataset_load({"id": body.get("a")})
        b = self._dataset_load({"id": body.get("b")})
        if not a.get("ok"):
            return {"ok": False, "error": "A: %s" % a.get("error")}
        if not b.get("ok"):
            return {"ok": False, "error": "B: %s" % b.get("error")}
        try:
            res = r7.dataset_diff(parse_rows(a["samples_text"]), parse_rows(b["samples_text"]))
        except ValueError as exc:
            return {"ok": False, "error": str(exc)}
        res["a"] = {"id": a["meta"]["id"], "name": a["meta"]["name"], "sha256": a["meta"].get("sha256"),
                    "version": a["meta"].get("version"), "count": (res.get("old_count"))}
        res["b"] = {"id": b["meta"]["id"], "name": b["meta"]["name"], "sha256": b["meta"].get("sha256"),
                    "version": b["meta"].get("version"), "count": (res.get("new_count"))}
        res["compared_at"] = _now()
        return res

    def _api_run_zip(self, body):
        root = _data_root(); idx = _load_index(root)
        run = next((r for r in idx.get("runs", []) if r.get("id") == body.get("id")), None)
        if not run:
            return {"ok": False, "error": "run not found"}
        did = run.get("dataset_id")
        files = {}
        manifest = {"run_id": run["id"], "software": "yuejian-eval", "version": VERSION,
                    "created": _now(), "run": run}
        files["manifest.json"] = json.dumps(_sanitize_obj(manifest), ensure_ascii=False, indent=2)
        files["metrics.json"] = json.dumps(_sanitize_obj(run.get("metrics") or {}), ensure_ascii=False, indent=2)
        rows_for_csv = []
        if did:
            load = self._dataset_load({"id": did})
            if load.get("ok"):
                s_rows = parse_rows(load["samples_text"])
                p_rows = parse_rows(load.get("preds_text", ""))
                task = load.get("task") or run.get("task")
                mapping = (run.get("config") or {}).get("mapping")
                try:
                    if task == "span":
                        res = run_span(s_rows, p_rows, mapping)
                        gold = {g["id"]: g for g in res.get("gold", [])}
                        for sid, st in (res.get("per_sample") or {}).items():
                            g = gold.get(sid, {})
                            rows_for_csv.append({"sample_id": sid, "status": "completed",
                                                 "gold": json.dumps(g.get("gold_spans"), ensure_ascii=False),
                                                 "pred": json.dumps((res.get("pred", {}).get(sid) or {}).get("spans"), ensure_ascii=False),
                                                 "tp": st.get("tp"), "fp": st.get("fp"), "fn": st.get("fn"),
                                                 "ok": not (st.get("fp") or st.get("fn"))})
                        files["metrics.json"] = json.dumps(res.get("metrics") or {}, ensure_ascii=False, indent=2)
                    else:
                        res = run_classification(s_rows, p_rows, None, mapping or auto_map(s_rows, p_rows))
                        for it in res.get("items", []):
                            rows_for_csv.append({"sample_id": it.get("id"), "status": it.get("status"),
                                                 "gold": it.get("reference"), "pred": it.get("prediction"),
                                                 "ok": it.get("relation_ok")})
                except Exception as exc:  # keep zip useful, record why details absent
                    files["errors.txt"] = "detail regeneration failed: %s: %s" % (type(exc).__name__, exc)
                if body.get("include_preds") and load.get("preds_text"):
                    files["preds.jsonl"] = load["preds_text"]
        import io as _io
        buf = _io.StringIO()
        writer = __import__("csv").DictWriter(buf, fieldnames=["sample_id", "status", "gold", "pred", "ok", "tp", "fp", "fn"], extrasaction="ignore")
        writer.writeheader()
        for row in rows_for_csv:
            writer.writerow(row)
        files["per_sample.csv"] = buf.getvalue()
        err_rows = [r for r in rows_for_csv if r.get("ok") is False or r.get("status") not in (None, "completed")]
        ebuf = _io.StringIO()
        ew = __import__("csv").DictWriter(ebuf, fieldnames=["sample_id", "status", "gold", "pred", "ok", "tp", "fp", "fn"], extrasaction="ignore")
        ew.writeheader()
        for row in err_rows:
            ew.writerow(row)
        files["errors.csv"] = ebuf.getvalue()
        files["report.md"] = _sanitize_text("# Experiment %s\n\n- task: %s\n- dataset: %s\n- metrics: %s\n" % (
            run["id"], run.get("task"), run.get("dataset_name"), json.dumps(run.get("metrics"), ensure_ascii=False)))
        files["run.log"] = _sanitize_text("\n".join(["created=%s" % run.get("ts"), "status=%s" % run.get("status"),
                                       "params=%s" % json.dumps(_sanitize_obj(run.get("params") or {}), ensure_ascii=False)]))
        files = _sanitize_files(files, run)
        zbuf = _io.BytesIO()
        with zipfile.ZipFile(zbuf, "w", zipfile.ZIP_DEFLATED) as z:
            for name, content in files.items():
                z.writestr(name, content.encode("utf-8") if isinstance(content, str) else content)
            sums = "".join("%s  %s\n" % (hashlib.sha256((content.encode("utf-8") if isinstance(content, str) else content)).hexdigest(), name)
                           for name, content in files.items())
            z.writestr("SHA256SUMS.txt", sums.encode("utf-8"))
        data = zbuf.getvalue()
        return {"ok": True, "filename": "%s_report.zip" % run["id"], "encoding": "base64",
                "content": base64.b64encode(data).decode("ascii"), "files": sorted(list(files) + ["SHA256SUMS.txt"]),
                "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}

    def _api_inspect(self, body):
        s_rows = parse_rows(body.get("samples_text", ""))
        p_rows = parse_rows(body.get("preds_text", "")) if body.get("preds_text") else []
        if not s_rows:
            return self._json(200, {"ok": False, "error": "samples file is empty or unparseable"})
        task = task_guess(s_rows, p_rows)
        return self._json(200, {
            "ok": True, "task": task,
            "samples": {"columns": _cols(s_rows), "count": len(s_rows), "preview": s_rows[:8],
                        "missing": _missing(s_rows)},
            "preds": {"columns": _cols(p_rows), "count": len(p_rows), "preview": p_rows[:8]} if p_rows else None,
            "auto_map": auto_map(s_rows, p_rows),
        })

    def _api_run(self, body):
        s_rows = parse_rows(body.get("samples_text", ""))
        p_rows = parse_rows(body.get("preds_text", "")) if body.get("preds_text") else []
        base_rows = parse_rows(body.get("baseline_text", "")) if body.get("baseline_text") else None
        mapping = body.get("mapping")
        task = body.get("task") or task_guess(s_rows, p_rows)
        if task == "span":
            res = run_span(s_rows, p_rows, mapping)
        elif not p_rows:
            return self._json(200, {"ok": False, "error": "classification needs a predictions file"})
        else:
            if not mapping:
                mapping = auto_map(s_rows, p_rows)
            res = run_classification(s_rows, p_rows, base_rows, mapping)
        if res.get("ok") and body.get("record"):
            res["run"] = self._record_run(body, res)
        return self._json(200, res)

    # ---- local project store (datasets + run history) ----
    def _store_list(self):
        root = _data_root(); idx = _load_index(root)
        return {"ok": True, "datasets": idx.get("datasets", []), "runs": idx.get("runs", [])}

    def _dataset_save(self, body):
        name = (body.get("name") or "").strip() or ("dataset " + _now())
        s = body.get("samples_text", "") or ""
        if not s.strip():
            return {"ok": False, "error": "samples data is empty; import files first"}
        p = body.get("preds_text", "") or ""
        b = body.get("baseline_text", "") or ""
        root = _data_root(); idx = _load_index(root)
        did = "ds_" + uuid.uuid4().hex[:10]
        ddir = os.path.join(root, "datasets", did)
        os.makedirs(ddir, exist_ok=True)
        with open(os.path.join(ddir, "samples.jsonl"), "w", encoding="utf-8", newline="\n") as f:
            f.write(s)
        if p.strip():
            with open(os.path.join(ddir, "preds.jsonl"), "w", encoding="utf-8", newline="\n") as f:
                f.write(p)
        if b.strip():
            with open(os.path.join(ddir, "baseline.jsonl"), "w", encoding="utf-8", newline="\n") as f:
                f.write(b)
        # preserve originals by content hash OUTSIDE the dataset dir (never deleted with dataset)
        orig = os.path.join(root, "originals"); os.makedirs(orig, exist_ok=True)
        for txt in (s, p, b):
            if txt.strip():
                op = os.path.join(orig, r7.sha256_text(txt) + ".txt")
                if not os.path.exists(op):
                    with open(op, "w", encoding="utf-8", newline="\n") as f:
                        f.write(txt)
        try:
            n_rows = len(parse_rows(s))
        except ValueError:
            n_rows = 0
        meta = {"id": did, "name": name, "task": body.get("task") or "classification",
                "version": 1, "parent_id": None, "created": _now(),
                "samples_count": n_rows, "sha256": r7.sha256_text(s),
                "preds_sha256": r7.sha256_text(p) if p.strip() else None,
                "baseline_sha256": r7.sha256_text(b) if b.strip() else None,
                "has_preds": bool(p.strip()), "has_baseline": bool(b.strip()),
                "source": body.get("source") or "upload",
                "source_note": body.get("source_note") or ""}
        idx.setdefault("datasets", []).insert(0, meta)
        _save_index(root, idx)
        return {"ok": True, "id": did, "dataset": meta}

    def _dataset_find(self, idx, did):
        return next((d for d in idx.get("datasets", []) if d["id"] == did), None)

    def _dataset_load(self, body):
        did = body.get("id")
        root = _data_root(); idx = _load_index(root)
        meta = self._dataset_find(idx, did)
        if not meta:
            return {"ok": False, "error": "dataset not found: %r" % did}
        ddir = os.path.join(root, "datasets", did)

        def rd(n):
            pth = os.path.join(ddir, n)
            if os.path.exists(pth):
                with open(pth, encoding="utf-8-sig") as f:
                    return f.read()
            return ""
        return {"ok": True, "task": meta["task"], "name": meta["name"], "meta": meta,
                "samples_text": rd("samples.jsonl"), "preds_text": rd("preds.jsonl"),
                "baseline_text": rd("baseline.jsonl")}

    def _dataset_preview(self, body):
        did = body.get("id")
        root = _data_root(); idx = _load_index(root)
        meta = self._dataset_find(idx, did)
        if not meta:
            return {"ok": False, "error": "dataset not found: %r" % did}
        ddir = os.path.join(root, "datasets", did)
        try:
            with open(os.path.join(ddir, "samples.jsonl"), encoding="utf-8-sig") as f:
                rows = parse_rows(f.read())
        except (OSError, ValueError) as exc:
            return {"ok": False, "error": str(exc)}
        return {"ok": True, "meta": meta, "count": len(rows), "columns": _cols(rows),
                "preview": rows[:10]}

    def _dataset_meta(self, body):
        did = body.get("id")
        root = _data_root(); idx = _load_index(root)
        meta = self._dataset_find(idx, did)
        if not meta:
            return {"ok": False, "error": "dataset not found: %r" % did}
        return {"ok": True, "dataset": meta}

    def _dataset_delete(self, body):
        did = body.get("id")
        root = _data_root(); idx = _load_index(root)
        meta = self._dataset_find(idx, did)
        if not meta:
            return {"ok": False, "error": "dataset not found: %r" % did}
        refs = [r for r in idx.get("runs", []) if r.get("dataset_id") == did]
        if refs and not body.get("force"):
            return {"ok": False, "error": "数据集被 %d 条实验引用，确认后才删除（force=true）" % len(refs),
                    "referenced": len(refs), "need_force": True}
        idx["datasets"] = [d for d in idx.get("datasets", []) if d["id"] != did]
        _save_index(root, idx)
        shutil.rmtree(os.path.join(root, "datasets", did), ignore_errors=True)
        return {"ok": True, "removed": did, "originals_kept": True}

    def _dataset_copy(self, body):
        did = body.get("id")
        root = _data_root(); idx = _load_index(root)
        meta = self._dataset_find(idx, did)
        if not meta:
            return {"ok": False, "error": "dataset not found: %r" % did}
        src = os.path.join(root, "datasets", did)
        nid = "ds_" + uuid.uuid4().hex[:10]
        dst = os.path.join(root, "datasets", nid)
        shutil.copytree(src, dst)
        new = dict(meta)
        new.update({"id": nid, "name": meta["name"] + "（副本）",
                    "version": int(meta.get("version") or 1) + 1,
                    "parent_id": did, "created": _now()})
        idx.setdefault("datasets", []).insert(0, new)
        _save_index(root, idx)
        return {"ok": True, "id": nid, "dataset": new}

    def _history_search(self, body):
        root = _data_root(); idx = _load_index(root)
        runs = idx.get("runs", [])
        q = (body.get("q") or "").lower()
        task = body.get("task") or ""
        did = body.get("dataset_id") or ""
        status = body.get("status") or ""
        dfrom = body.get("date_from") or ""
        dto = body.get("date_to") or ""
        out = []
        for r in runs:
            blob = ("%s %s %s" % (r.get("id", ""), r.get("dataset_name") or "", r.get("task") or "")).lower()
            if q and q not in blob:
                continue
            if task and r.get("task") != task:
                continue
            if did and r.get("dataset_id") != did:
                continue
            if status and r.get("status") != status:
                continue
            ts = r.get("ts") or ""
            if dfrom and ts[:10] < dfrom:
                continue
            if dto and ts[:10] > dto:
                continue
            out.append(r)
        return {"ok": True, "runs": out, "total": len(out)}

    def _history_delete(self, body):
        ids = body.get("ids") or ([body.get("id")] if body.get("id") else [])
        if not ids:
            return {"ok": False, "error": "no run id given"}
        root = _data_root(); idx = _load_index(root)
        before = len(idx.get("runs", []))
        idx["runs"] = [r for r in idx.get("runs", []) if r.get("id") not in ids]
        _save_index(root, idx)
        return {"ok": True, "removed": before - len(idx["runs"])}

    def _history_copy(self, body):
        root = _data_root(); idx = _load_index(root)
        run = next((r for r in idx.get("runs", []) if r.get("id") == body.get("id")), None)
        if not run:
            return {"ok": False, "error": "run not found"}
        return {"ok": True, "config": run.get("config") or {}, "run": run,
                "dataset_id": run.get("dataset_id"), "task": run.get("task")}

    def _history_rerun(self, body):
        root = _data_root(); idx = _load_index(root)
        run = next((r for r in idx.get("runs", []) if r.get("id") == body.get("id")), None)
        if not run:
            return {"ok": False, "error": "run not found"}
        did = run.get("dataset_id")
        load = self._dataset_load({"id": did})
        if not load.get("ok"):
            return {"ok": False, "error": "无法重跑：%s" % load.get("error")}
        s_rows = parse_rows(load["samples_text"])
        p_rows = parse_rows(load.get("preds_text", ""))
        task = load.get("task") or run.get("task")
        mapping = (run.get("config") or {}).get("mapping")
        if task == "span":
            res = run_span(s_rows, p_rows, mapping)
        else:
            res = run_classification(s_rows, p_rows, None, mapping or auto_map(s_rows, p_rows))
        if res.get("ok"):
            new = _record_run_data({"dataset_id": did, "dataset_name": run.get("dataset_name"),
                                    "mapping": mapping}, res)
            res["run"] = new
        return res

    def _record_run(self, body, res):
        return _record_run_data(body, res)

    def _api_validate(self, body):
        s_rows = parse_rows(body.get("samples_text", ""))
        p_rows = parse_rows(body.get("preds_text", "")) if body.get("preds_text") else []
        if not s_rows:
            return self._json(200, {"ok": False, "errors": [{"file": "samples", "row": 0, "field": "",
                                                             "code": "empty", "message": "samples empty",
                                                             "fix": "upload non-empty data"}],
                                    "quality": {}})
        task = body.get("task") or task_guess(s_rows, p_rows)
        mapping = body.get("mapping") or auto_map(s_rows, p_rows)
        res = r7.validate(s_rows, p_rows, task, mapping)
        res["task"] = task
        return self._json(200, res)

    def _job_status(self, jid):
        with _JOBS_LOCK:
            job = _JOBS.get(jid)
        if not job:
            return {"ok": False, "error": "job not found: %r" % jid}
        return {"ok": True, "id": job["id"], "status": job["status"],
                "progress": job["progress"], "log": job["log"],
                "result": job.get("result"), "error": job.get("error")}

    def _job_cancel(self, body):
        jid = body.get("id")
        with _JOBS_LOCK:
            job = _JOBS.get(jid)
        if not job:
            return {"ok": False, "error": "job not found"}
        job["_cancel"] = True
        return {"ok": True, "id": jid, "cancel_requested": True}

    def _api_export(self, body):
        fmt = body.get("fmt", "json")
        title = body.get("title", "YueJian Studio report")
        payload = body.get("payload") or {}
        task = body.get("task") or payload.get("task")
        if task == "span" and fmt in ("csv", "csv_details", "csv_summary"):
            if not payload.get("gold"):
                payload = run_span(parse_rows(body.get("samples_text", "")),
                                   parse_rows(body.get("preds_text", "")), body.get("mapping"))
            if fmt == "csv_summary":
                name, content = "span_summary.csv", r7.span_csv_summary(payload.get("metrics", {}))
            else:
                name, content = "span_details.csv", r7.span_csv_details(payload.get("gold", []), payload.get("pred", {}))
            if body.get("bom", True):
                content = "\ufeff" + content
            return self._json(200, {"ok": True, "filename": name, "content": content})
        if fmt == "html":
            name, content = export_html(body, title)
        else:
            name, content = _export(payload, fmt, title)
        return self._json(200, {"ok": True, "filename": name, "content": content})


def _missing(rows):
    total = len(rows)
    if not total:
        return {}
    out = {}
    for k in _cols(rows):
        empty = sum(1 for r in rows if r.get(k) in (None, ""))
        out[k] = round(empty / total, 4)
    return out


try:
    from tools.studio_ui_v7 import STUDIO_HTML
except ImportError:
    from yuejian_tools.studio_ui_v7 import STUDIO_HTML


STUDIO_HOST = "127.0.0.1"
DEFAULT_PORT = 8765


def _port_in_use(host, port, timeout=0.3):
    """True if something is already accepting TCP connections on host:port."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sk:
        sk.settimeout(timeout)
        return sk.connect_ex((host, int(port))) == 0


def _health_ok(port, timeout=0.8):
    """True only if this port is a live YueJian Studio (not some other program)."""
    try:
        with urllib.request.urlopen("http://127.0.0.1:%d/api/health" % int(port), timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8"))
        return bool(data.get("ok")) and data.get("app") == "yuejian-studio"
    except Exception:
        return False


def _wait_health(port, timeout=12.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if _health_ok(port):
            return True
        time.sleep(0.15)
    return False


def _pick_free_port(host, start, tries=20):
    for port in range(int(start), int(start) + tries + 1):
        if not _port_in_use(host, port):
            return port
    return None


def main(argv=None):
    ap = argparse.ArgumentParser(description="YueJian Studio localhost workbench (127.0.0.1 only)")
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    ap.add_argument("--no-open", action="store_true", help="do not open a browser")
    ap.add_argument("--strict-port", action="store_true", help="fail if --port is busy instead of auto-picking")
    args = ap.parse_args(argv)

    host = STUDIO_HOST  # bind loopback only, never a public interface
    port = int(args.port)

    try:
        # An existing Studio already on this port: just open it (idempotent restart).
        if _port_in_use(host, port):
            if _health_ok(port):
                url = "http://127.0.0.1:%d/" % port
                print("[i] YueJian Studio 已在 %s 运行，直接打开。" % url)
                if not args.no_open:
                    try:
                        webbrowser.open(url)
                    except Exception as exc:
                        print("[!] 打开浏览器失败：%s（请手动访问 %s）" % (exc, url))
                return 0
            # Port busy with a NON-Studio program.
            if args.strict_port:
                print("[X] 端口 %d 已被其他程序占用。" % port)
                print("    解决办法：关闭占用端口的程序，或换端口，例如  python -m yuejian_tools.studio_server --port 8766")
                return 2
            picked = _pick_free_port(host, port + 1)
            if picked is None:
                print("[X] %d~%d 端口均被占用，无法启动。请释放端口后重试。" % (port + 1, port + 20))
                return 2
            print("[!] 端口 %d 被其他程序占用，自动改用 %d。" % (port, picked))
            port = picked

        try:
            httpd = ThreadingHTTPServer((host, port), Handler)
        except OSError as exc:
            print("[X] 无法绑定 %s:%d -> %s" % (host, port, exc))
            print("    解决办法：换端口（如 --port 8766），或关闭占用该端口的程序。")
            return 2

        url = "http://127.0.0.1:%d/" % port
        _SHUTDOWN.clear()
        server_thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        server_thread.start()

        if not _wait_health(port, timeout=12.0):
            print("[X] 服务进程已启动但健康检查失败（/api/health 无响应）。")
            httpd.shutdown(); httpd.server_close()
            return 3

        print("YueJian Studio v%s 已就绪: %s" % (VERSION, url))
        print("bind=127.0.0.1 only · offline · data stays local · 按 Ctrl+C 停止")
        if not args.no_open:
            try:
                webbrowser.open(url)
            except Exception as exc:
                print("[!] 自动打开浏览器失败：%s（请手动访问 %s）" % (exc, url))
        try:
            while server_thread.is_alive() and not _SHUTDOWN.is_set():
                server_thread.join(0.5)
        except KeyboardInterrupt:
            print("\n正在停止…")
        finally:
            httpd.shutdown(); httpd.server_close()
            print("已停止。可重新运行本脚本再次启动。")
        return 0
    except Exception:
        print("[X] 启动异常：")
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
