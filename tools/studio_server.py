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
import csv
import io
import json
import os
import shutil
import socket
import sys
import tempfile
import threading
import time
import traceback
import urllib.request
import uuid
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

_HERE = os.path.dirname(os.path.abspath(__file__))
# Set by POST /api/shutdown so a single-process launcher can stop gracefully (no OS kill needed).
_SHUTDOWN = threading.Event()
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

LABELS = ("supports", "refutes", "insufficient")
VERSION = getattr(yj, "VERSION", getattr(yj, "__version__", "0.5.98"))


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


def _decorate_items(result, samples):
    items = []
    acc_n = acc_hit = 0
    for sid, info in result.get("items", {}).items():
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


def run_classification(sample_rows, pred_rows, baseline_rows, mapping):
    samples_c, preds_c = build_classification(sample_rows, pred_rows, mapping)
    tmp = _workdir()
    try:
        sp = _tmp_write(tmp, "samples.jsonl", samples_c)
        pp = _tmp_write(tmp, "preds.jsonl", preds_c)
        samples = yj.load(sp)
        preds = yj.load(pp, samples)
        res = yj.evaluate(samples, preds)
        items = _decorate_items(res, samples)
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
        payload["metrics"] = {k: v for k, v in res.items() if k != "items"}  # includes accuracy
        return payload
    finally:
        for f in os.listdir(tmp):
            try:
                os.unlink(os.path.join(tmp, f))
            except OSError:
                pass
        os.rmdir(tmp)


def run_span(sample_rows, pred_rows, mapping):
    gold, pred_map = build_span(sample_rows, pred_rows, mapping)
    _validate_gold(gold)
    answer_by_id = {r["id"]: r["answer"] for r in gold}
    _validate_preds(pred_map, answer_by_id)
    m = char_span_prf(gold, pred_map)
    return {"ok": True, "task": "span", "n_samples": len(gold), "metrics": m,
            "gold": gold, "pred": pred_map}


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
        if self.path in ("/", "/index.html"):
            self._send(200, STUDIO_HTML.encode("utf-8"), "text/html; charset=utf-8")
        elif self.path == "/api/health":
            self._json(200, {"ok": True, "app": "yuejian-studio", "version": VERSION,
                             "engine": "yuejian_eval", "bind": "127.0.0.1"})
        elif self.path == "/api/demo":
            self._json(200, self._demo())
        elif self.path == "/api/store":
            self._json(200, self._store_list())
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
            if self.path == "/api/run":
                return self._api_run(body)
            if self.path == "/api/export":
                return self._api_export(body)
            if self.path == "/api/dataset_save":
                return self._json(200, self._dataset_save(body))
            if self.path == "/api/dataset_load":
                return self._json(200, self._dataset_load(body))
            if self.path == "/api/dataset_delete":
                return self._json(200, self._dataset_delete(body))
            if self.path == "/api/history_clear":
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
            self._record_run(body, res)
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
        root = _data_root(); idx = _load_index(root)
        did = "ds_" + uuid.uuid4().hex[:10]
        ddir = os.path.join(root, "datasets", did)
        os.makedirs(ddir, exist_ok=True)
        with open(os.path.join(ddir, "samples.jsonl"), "w", encoding="utf-8", newline="\n") as f:
            f.write(s)
        p = body.get("preds_text", "") or ""
        if p.strip():
            with open(os.path.join(ddir, "preds.jsonl"), "w", encoding="utf-8", newline="\n") as f:
                f.write(p)
        b = body.get("baseline_text", "") or ""
        if b.strip():
            with open(os.path.join(ddir, "baseline.jsonl"), "w", encoding="utf-8", newline="\n") as f:
                f.write(b)
        meta = {"id": did, "name": name, "task": body.get("task") or "classification",
                "created": _now(), "has_preds": bool(p.strip()), "has_baseline": bool(b.strip())}
        idx.setdefault("datasets", []).insert(0, meta)
        _save_index(root, idx)
        return {"ok": True, "id": did, "dataset": meta}

    def _dataset_load(self, body):
        did = body.get("id")
        root = _data_root(); idx = _load_index(root)
        meta = next((d for d in idx.get("datasets", []) if d["id"] == did), None)
        if not meta:
            return {"ok": False, "error": "dataset not found: %r" % did}
        ddir = os.path.join(root, "datasets", did)

        def rd(n):
            pth = os.path.join(ddir, n)
            if os.path.exists(pth):
                with open(pth, encoding="utf-8-sig") as f:
                    return f.read()
            return ""
        return {"ok": True, "task": meta["task"], "name": meta["name"],
                "samples_text": rd("samples.jsonl"), "preds_text": rd("preds.jsonl"),
                "baseline_text": rd("baseline.jsonl")}

    def _dataset_delete(self, body):
        did = body.get("id")
        root = _data_root(); idx = _load_index(root)
        before = len(idx.get("datasets", []))
        idx["datasets"] = [d for d in idx.get("datasets", []) if d["id"] != did]
        if len(idx["datasets"]) == before:
            return {"ok": False, "error": "dataset not found: %r" % did}
        _save_index(root, idx)
        shutil.rmtree(os.path.join(root, "datasets", did), ignore_errors=True)
        return {"ok": True}

    def _record_run(self, body, res):
        try:
            root = _data_root(); idx = _load_index(root)
            m = res.get("metrics", {}) or {}
            if res.get("task") == "span":
                summ = {k: m.get(k) for k in ("f1", "precision", "recall")}
            else:
                summ = {k: m.get(k) for k in ("macro_f1", "accuracy")}
            run = {"ts": _now(), "task": res.get("task"), "n_samples": res.get("n_samples"),
                   "dataset_id": body.get("dataset_id") or None, "metrics": summ}
            idx.setdefault("runs", []).insert(0, run)
            idx["runs"] = idx["runs"][:100]
            _save_index(root, idx)
        except OSError:
            pass

    def _api_export(self, body):
        fmt = body.get("fmt", "json")
        title = body.get("title", "YueJian Studio report")
        if fmt == "html":
            name, content = export_html(body, title)
        else:
            payload = body.get("payload") or {}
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


STUDIO_HTML = r'''<!doctype html><html lang="zh"><head><meta charset="utf-8">
<title>YueJian Studio</title>
<style>
:root{--bg:#0f1720;--card:#17222e;--fg:#e6edf3;--mut:#8ba0b3;--acc:#2ea8ff;--ok:#2ea86b;--warn:#d98a2b;--bad:#d94b4b}
*{box-sizing:border-box}body{margin:0;font:14px/1.5 system-ui,"Segoe UI",Arial;background:var(--bg);color:var(--fg)}
header{padding:10px 16px;background:#0b1219;border-bottom:1px solid #22303d;display:flex;gap:12px;align-items:center}
header b{font-size:16px}header .tag{color:var(--mut);font-size:12px}
main{padding:16px;max-width:1200px;margin:0 auto}
.card{background:var(--card);border:1px solid #22303d;border-radius:8px;padding:14px;margin-bottom:14px}
h3{margin:0 0 8px}label{color:var(--mut);font-size:12px}
input[type=file]{color:var(--fg)}select,input[type=text]{background:#0e1720;color:var(--fg);border:1px solid #2a3a49;border-radius:6px;padding:4px 6px}
button{background:var(--acc);color:#04121f;border:0;border-radius:6px;padding:7px 14px;font-weight:600;cursor:pointer}
button.ghost{background:#243241;color:var(--fg)}button:disabled{opacity:.5;cursor:not-allowed}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px}
.kpi{background:#0e1720;border:1px solid #22303d;border-radius:6px;padding:10px}
.kpi .v{font-size:22px;font-weight:700}.kpi .l{color:var(--mut);font-size:12px}
table{width:100%;border-collapse:collapse;font-size:13px}th,td{border-bottom:1px solid #22303d;padding:5px 6px;text-align:left}
th{color:var(--mut);font-weight:600;position:sticky;top:0;background:var(--card)}
.map{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:8px}
.map .row{display:flex;flex-direction:column}
.row table td{font-size:12px}
.badge{padding:1px 7px;border-radius:10px;font-size:12px}
.b-ok{background:#12351f;color:#4ad07f}.b-bad{background:#3a1717;color:#ff7b7b}.b-warn{background:#3a2d12;color:#e9b356}
.hl{background:#3a2d12;color:#ffd479;border-radius:2px}
.scroll{max-height:420px;overflow:auto}
.muted{color:var(--mut)}.err{color:var(--bad)}
.flex{display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.clickable{cursor:pointer}.clickable:hover{background:#1b2735}
.detail>td{background:#0b1219;color:#c8d4df;font-size:12px;white-space:pre-wrap}
.nav{display:flex;gap:6px;margin-left:12px}
.tab{background:#243241;color:var(--fg);border:0;border-radius:6px;padding:6px 12px;cursor:pointer;font-weight:600}
.tab.active{background:var(--acc);color:#04121f}
</style></head><body>
<header><b>🐟 YueJian Studio</b>
<nav class="nav"><button class="tab active" onclick="show('home')">🏠 首页</button><button class="tab" onclick="show('work')">🧪 评测工作台</button><button class="tab" onclick="show('data')">📚 数据集</button><button class="tab" onclick="show('hist')">🕘 历史</button></nav>
<span class="tag" id="ver"></span></header>
<main>
 <section id="view-home" class="view">
  <div class="card"><h3>欢迎使用 YueJian Studio</h3>
   <p class="muted">本地离线科研评测工作台：导入样本与预测 → 字段映射 → 分类 / 字符级 Span 评测 → 指标总览 · 逐样本错误 · Span 高亮 → 模型对比 → 导出 JSON/CSV/MD/HTML。也可保存数据集、查看运行历史。数据全程不出本机。</p>
   <div id="homeStats" class="grid"></div>
   <div class="flex" style="margin-top:12px"><button onclick="show('work')">开始评测 →</button><button class="ghost" onclick="show('data')">📚 数据集</button><button class="ghost" onclick="show('hist')">🕘 历史</button></div>
  </div>
 </section>
 <section id="view-work" class="view" style="display:none">
  <div class="card">
   <h3>1 · 导入数据（真实文件，本地读取）</h3>
   <div class="grid">
    <div><label>Samples 文件（JSONL / CSV）</label><br><input type="file" id="fs" accept=".jsonl,.json,.csv,.txt"></div>
    <div><label>Predictions 文件（可选·分类必需）</label><br><input type="file" id="fp" accept=".jsonl,.json,.csv,.txt"></div>
    <div><label>Baseline 预测（可选·用于对比）</label><br><input type="file" id="fb" accept=".jsonl,.json,.csv,.txt"></div>
   </div>
   <div class="flex" style="margin-top:10px">
    <label>任务：</label>
    <select id="task"><option value="classification">分类/关系</option><option value="span">字符级 Span</option></select>
    <button class="ghost" id="btnInspect">检查 & 预览</button>
    <span id="insMsg" class="muted"></span>
   </div>
  </div>
  <div class="card" id="mapCard" style="display:none">
   <h3>2 · 字段映射（自动识别，可手动改）</h3>
   <div class="map" id="mapArea"></div>
  </div>
  <div class="card" id="runCard" style="display:none">
   <h3>3 · 运行评测</h3>
   <div class="flex"><button id="btnRun">▶ 运行</button><button class="ghost" id="btnCompare" style="display:none">⇄ 与 baseline 对比</button>
    <span id="runMsg" class="muted"></span></div>
  </div>
  <div id="out"></div>
 </section>
 <section id="view-data" class="view" style="display:none">
  <div class="card"><h3>📚 数据集（本地保存，离线）</h3>
   <div class="flex"><input type="text" id="dsName" placeholder="数据集名称" style="flex:1"><button id="btnSaveDs">保存当前导入为数据集</button><span id="storeMsg" class="muted"></span></div>
   <div id="dsTable" style="margin-top:10px"></div>
  </div>
 </section>
 <section id="view-hist" class="view" style="display:none">
  <div class="card"><h3>🕘 运行历史</h3><div class="flex"><button class="ghost" id="btnClearHist">清空历史</button><span class="muted">最近 20 条</span></div><div id="runTable" style="margin-top:10px"></div></div>
 </section>
 <div id="selftest" style="display:none"></div>
</main>
<script>
const $=s=>document.querySelector(s);
let ST={s:'',p:'',b:'',map:null,task:'classification',lastPayload:null};
async function post(url,body){const r=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});return await r.json();}
function readFile(inp){return new Promise(res=>{const f=inp.files[0];if(!f)return res('');const rd=new FileReader();rd.onload=()=>res(rd.result);rd.readAsText(f,'utf-8');});}
fetch('/api/health').then(r=>r.json()).then(h=>{$('#ver').textContent='v'+h.version;});
loadStore();
async function inspect(){ST.s=await readFile($('#fs'));ST.p=await readFile($('#fp'));ST.b=await readFile($('#fb'));await inspectText();}
async function inspectText(){
 ST.task=$('#task').value||ST.task;
 const r=await post('/api/inspect',{samples_text:ST.s,preds_text:ST.p});
 if(!r.ok){$('#insMsg').innerHTML='<span class="err">'+r.error+'</span>';return;}
 ST.task=r.task; $('#task').value=r.task;
 $('#insMsg').textContent='samples '+r.samples.count+' 行 · preds '+(r.preds?r.preds.count:0)+' 行 · 任务='+r.task;
 buildMap(r.auto_map,r.samples.columns,r.preds?r.preds.columns:[]);
 $('#mapCard').style.display='block';$('#runCard').style.display='block';
 $('#btnCompare').style.display=ST.b?'inline-block':'none';
}
function sel(id,cols,val){return '<select id="'+id+'"><option value="">(无)</option>'+cols.map(c=>'<option'+(c===val?' selected':'')+'>'+c+'</option>').join('')+'</select>';}
function buildMap(am,sc,pc){
 const S=am.samples,P=am.preds;
 const f=(lbl,id,cols,val)=>'<div class="row"><label>'+lbl+'</label>'+sel(id,cols,val)+'</div>';
 $('#mapArea').innerHTML=
  f('sample id','m_sid',sc,S.s_id)+f('question','m_q',sc,S.s_question)+f('answer','m_a',sc,S.s_answer)+
  f('gold 标签','m_g',sc,S.s_gold)+f('evidence','m_e',sc,S.s_evidence)+f('lang','m_l',sc,S.s_lang)+f('group','m_gr',sc,S.s_group)+
  f('pred id','m_pid',pc,P.p_id)+f('pred 标签','m_pl',pc,P.p_label)+f('pred status','m_ps',pc,P.p_status);
}
function curMap(){return{samples:{s_id:$('#m_sid').value,s_question:$('#m_q').value,s_answer:$('#m_a').value,s_gold:$('#m_g').value,s_evidence:$('#m_e').value,s_lang:$('#m_l').value,s_group:$('#m_gr').value},preds:{p_id:$('#m_pid')?$('#m_pid').value:'',p_label:$('#m_pl')?$('#m_pl').value:'',p_status:$('#m_ps')?$('#m_ps').value:''}};}
async function run(cmp){
 ST.map=curMap();$('#runMsg').textContent='运行中…';
 const body={samples_text:ST.s,preds_text:ST.p,task:ST.task,mapping:ST.map,record:true,dataset_id:window._curDs||null};
 if(cmp&&ST.b)body.baseline_text=ST.b;
 const r=await post('/api/run',body);
 if(!r.ok){$('#runMsg').innerHTML='<span class="err">'+r.error+'</span>';return;}
 $('#runMsg').textContent='完成 · '+r.n_samples+' 样本';ST.lastPayload=r;
 render(r,cmp); if(typeof loadStore==='function')loadStore();
}
function kpi(v,l){return '<div class="kpi"><div class="v">'+(v==null?'N/A':v)+'</div><div class="l">'+l+'</div></div>';}
function render(r,cmp){
 let h='';
 if(r.task==='span'){
  const m=r.metrics;
  h+='<div class="card"><h3>Span 指标</h3><div class="grid">'+kpi(m.precision,'precision')+kpi(m.recall,'recall')+kpi(m.f1,'F1')+kpi(m.n_rows,'rows')+kpi(m.clean_false_alarm_rate,'clean 误报率')+'</div></div>';
  h+='<div class="card"><h3>逐样本（Span 高亮）</h3><div class="scroll"><table><thead><tr><th>id</th><th>status</th><th>answer · gold/pred 高亮</th></tr></thead><tbody>'+r.gold.map(g=>{const pm=r.pred[g.id]||{};return '<tr class="clickable" data-id="'+g.id+'" onclick="detail(this)"><td>'+g.id+'</td><td>'+(pm.status||'unknown')+'</td><td>'+hl(g.answer,g.gold_spans,pm.spans)+'</td></tr>';}).join('')+'</tbody></table></div></div>';
  window._span={gold:r.gold,pred:r.pred};
  $('#out').innerHTML=h;return;
 }
 const m=r.metrics;
 h+='<div class="card"><h3>指标总览</h3><div class="grid">'+kpi(m.macro_f1==null?'N/A':m.macro_f1.toFixed(4),'macro-F1')+kpi(m.accuracy==null?'N/A':m.accuracy,'accuracy')+kpi(m.total,'samples')+kpi(m.scored,'scored')+kpi(m.coverage,'coverage')+'</div>';
 h+='<table style="margin-top:10px"><thead><tr><th>class</th><th>P</th><th>R</th><th>F1</th></tr></thead><tbody>'+Object.entries(m.per_class||{}).map(([k,v])=>'<tr><td>'+k+'</td><td>'+fmt(v.precision)+'</td><td>'+fmt(v.recall)+'</td><td>'+fmt(v.f1)+'</td></tr>').join('')+'</tbody></table></div>';
 if(cmp&&r.baseline_metrics){h+='<div class="card"><h3>模型对比（baseline → current）</h3><div class="grid">'+kpi(fmt(r.baseline_metrics.macro_f1),'baseline macro-F1')+kpi(fmt(r.metrics.macro_f1),'current macro-F1')+'</div>'+buckets(r.regression||{})+'</div>';}
 h+='<div class="card"><h3>逐样本错误复核</h3><div class="flex"><input type="text" id="q" placeholder="搜索 id / 文本" style="flex:1" oninput="filt()"><label><input type="checkbox" id="onlyErr" onchange="filt()"> 仅错误/异常</label></div><div class="scroll"><table id="tbl"><thead><tr><th>id</th><th>status</th><th>gold</th><th>pred</th><th>relation</th><th>outcome</th><th>文本</th></tr></thead><tbody>'+r.items.map(it=>row(it)).join('')+'</tbody></table></div></div>';
 h+='<div class="card"><h3>导出</h3><div class="flex"><button class="ghost" onclick="exp(\'json\')">JSON</button><button class="ghost" onclick="exp(\'csv\')">CSV</button><button class="ghost" onclick="exp(\'md\')">Markdown</button><button class="ghost" onclick="exp(\'html\')">HTML</button></div></div>';
 $('#out').innerHTML=h; window._items=r.items;
}
function fmt(v){return v==null?'N/A':(+v).toFixed(4);}
function row(it){const ok=it.relation_ok;const b=it.status!=='completed'?'<span class="badge b-warn">'+it.status+'</span>':(ok?'<span class="badge b-ok">✓</span>':'<span class="badge b-bad">✗</span>');const txt=((it.question||'')+' '+(it.answer||'')).slice(0,80);return '<tr class="clickable" data-id="'+it.id+'" data-err="'+(it.status!=='completed'||ok===false?1:0)+'" onclick="detail(this)"><td>'+it.id+'</td><td>'+it.status+'</td><td>'+it.reference+'</td><td>'+(it.prediction||'')+'</td><td>'+b+'</td><td>'+(it.outcome||'')+'</td><td class="muted">'+esc(txt)+'</td></tr>';}
function detail(tr){
 const id=tr.getAttribute('data-id');const nx=tr.nextElementSibling;
 if(nx&&nx.classList&&nx.classList.contains('detail')){nx.remove();return;}
 let h='';
 const it=(window._items||[]).find(x=>String(x.id)===String(id));
 const sp=window._span;
 if(it){
  h='<td colspan="7"><b>'+esc(String(it.id))+'</b> · status='+esc(it.status||'')+' · gold='+esc(it.reference||'')+' · pred='+esc(it.prediction||'')+' · relation_ok='+it.relation_ok+'<br>Q: '+esc(it.question||'')+'<br>A: '+esc(it.answer||'')+'</td>';
 }else if(sp){
  const g=(sp.gold||[]).find(x=>String(x.id)===String(id));const p=(sp.pred||{})[id]||{};
  h='<td colspan="3"><b>'+esc(String(id))+'</b> · status='+esc(p.status||'')+'<br>answer: '+esc(g&&g.answer||'')+'<br>gold_spans: '+JSON.stringify(g&&g.gold_spans)+'<br>pred_spans: '+JSON.stringify(p.spans)+'</td>';
 }else{h='<td colspan="7">id='+esc(String(id))+'</td>';}
 const dr=document.createElement('tr');dr.className='detail';dr.innerHTML=h;tr.parentNode.insertBefore(dr,tr.nextSibling);
}
function esc(s){return (s||'').replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));}
function buckets(reg){return '<table style="margin-top:8px"><tbody>'+['保持正确','修复','退化','持续错误','未完成','预测变化','预测不变'].filter(k=>reg[k]).map(k=>'<tr><td>'+k+'</td><td>'+(reg[k]||0)+'</td></tr>').join('')+'</tbody></table>';}
function hl(ans,gold,pred){ans=ans||'';let marks=[];(gold||[]).forEach(s=>marks.push([s[0],s[1],'#2ea86b'])); (pred||[]).forEach(s=>marks.push([s.start,s.end,'#d98a2b']));marks.sort((a,b)=>a[0]-b[0]);let out='',pos=0;for(const[m0,m1,c]of marks){if(m0<pos)continue;out+=esc(ans.slice(pos,m0))+'<span class="hl" style="background:'+c+'33;color:#fff">'+esc(ans.slice(m0,m1))+'</span>';pos=m1;}out+=esc(ans.slice(pos));return out;}
function filt(){const q=($('#q').value||'').toLowerCase();const oe=$('#onlyErr').checked;[...document.querySelectorAll('#tbl tbody tr')].forEach(tr=>{const t=tr.textContent.toLowerCase();tr.style.display=((!q||t.includes(q))&&(!oe||tr.dataset.err==='1'))?'':'none';});}
async function exp(fmt2){const r=await post('/api/export',{payload:ST.lastPayload,fmt:fmt2,title:'YueJian Studio report',samples_text:ST.s,preds_text:ST.p,baseline_text:ST.b,task:ST.task,mapping:ST.map});if(!r.ok){alert(r.error);return;}const blob=new Blob([r.content],{type:'text/plain'});const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=r.filename;a.click();}
async function loadStore(){try{const s=await (await fetch('/api/store')).json();if(s.ok)renderStore(s);}catch(e){}}
function show(v){['home','work','data','hist'].forEach(k=>{const el=document.getElementById('view-'+k);if(el)el.style.display=(k===v?'block':'none');});try{const bs=document.querySelectorAll('.tab');bs.forEach(b=>b.classList&&b.classList.remove('active'));}catch(e){}try{if(typeof event!=='undefined'&&event&&event.target&&event.target.classList)event.target.classList.add('active');}catch(e){}}
function renderStore(s){
 const nd=s.datasets.length,nr=s.runs.length,lr=s.runs[0];
 const hs=document.getElementById('homeStats'); if(hs)hs.innerHTML='<div class="kpi"><div class="v">'+nd+'</div><div class="l">数据集</div></div><div class="kpi"><div class="v">'+nr+'</div><div class="l">运行次数</div></div>'+(lr?'<div class="kpi"><div class="v">'+esc(lr.task)+'</div><div class="l">最近任务</div></div>':'');
 const dt=document.getElementById('dsTable'); if(dt)dt.innerHTML=s.datasets.length?'<table><tbody>'+s.datasets.map(d=>'<tr><td>'+esc(d.name)+'</td><td class="muted">'+esc(d.task)+' · '+esc(d.created)+'</td><td><button class="ghost" onclick="loadDs(\''+d.id+'\')">打开</button> <button class="ghost" onclick="delDs(\''+d.id+'\')">删除</button></td></tr>').join('')+'</tbody></table>':'<span class="muted">（还没有保存的数据集）</span>';
 const rt=document.getElementById('runTable'); if(rt)rt.innerHTML=s.runs.length?'<table><tbody>'+s.runs.slice(0,20).map(r=>'<tr><td class="muted">'+esc(r.ts)+'</td><td>'+esc(r.task)+'</td><td>n='+r.n_samples+'</td><td class="muted">'+esc(JSON.stringify(r.metrics))+'</td></tr>').join('')+'</tbody></table>':'<span class="muted">（还没有运行记录）</span>';
 const b=document.getElementById('btnSaveDs');if(b)b.onclick=saveDs;const c=document.getElementById('btnClearHist');if(c)c.onclick=clearHist;
}
async function clearHist(){if(!confirm('清空运行历史？'))return;await post('/api/history_clear',{});loadStore();}
async function saveDs(){const name=($('#dsName').value||'').trim();const r=await post('/api/dataset_save',{name:name,samples_text:ST.s,preds_text:ST.p,baseline_text:ST.b,task:ST.task});if(!r.ok){alert(r.error);return;}window._curDs=r.id;loadStore();const m=$('#storeMsg');if(m)m.textContent='已保存 '+(r.dataset&&r.dataset.name||'');}
async function loadDs(id){const r=await post('/api/dataset_load',{id:id});if(!r.ok){alert(r.error);return;}ST.s=r.samples_text;ST.p=r.preds_text;ST.b=r.baseline_text||'';ST.task=r.task;window._curDs=id;document.querySelector('#task').value=r.task;await inspectText();show('work');const m=$('#storeMsg');if(m)m.textContent='已载入 '+r.name;}
async function delDs(id){if(!confirm('删除该数据集？'))return;await post('/api/dataset_delete',{id:id});if(window._curDs===id)window._curDs=null;loadStore();}
$('#btnInspect').onclick=inspect;$('#btnRun').onclick=()=>run(false);$('#btnCompare').onclick=()=>run(true);
if(location.search.indexOf('selftest')>=0){(async()=>{try{
 const d=await (await fetch('/api/demo')).json();
 ST.s=d.samples_text;ST.p=d.preds_text;ST.task=d.task;document.querySelector('#task').value=d.task;
 await run(false);
 const m=(ST.lastPayload&&ST.lastPayload.metrics)||{};
 const rows=document.querySelectorAll('#out table tbody tr').length;
 const hl=document.querySelectorAll('#out .hl').length;
 let dlen=0;try{const first=(window._items&&window._items[0])||(window._span&&window._span.gold[0])||{id:'x'};const fake={getAttribute:()=>String(first.id),nextElementSibling:null,parentNode:{insertBefore:(dr)=>{window.__d=dr.innerHTML;}}};detail(fake);dlen=(window.__d||'').length;}catch(e){}
 document.getElementById('selftest').textContent='SELFTEST '+JSON.stringify({ok:!!ST.lastPayload,task:ST.task,f1:m.f1,n_rows:m.n_rows,rows,hl,detail:dlen});
}catch(e){document.getElementById('selftest').textContent='SELFTEST_ERR '+(e&&e.message||e);}})();}
</script></body></html>'''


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
