# -*- coding: utf-8 -*-
"""Read-only HTML dashboard for Evaluation Agent run directories.

The dashboard is self-contained: no CDN, no JavaScript network calls, no writes to
run directories. It only renders facts already present in run.json/diagnosis.json.
"""
from __future__ import annotations

import html
import json
import os

from .contracts import AgentError
from .workbench import _key_metric, summarize_run


def _load(path):
    with open(path, encoding="utf-8-sig") as fh:
        return json.load(fh)


def _read_diag(run_dir):
    for name in ("diagnosis.json", "span_diagnosis.json"):
        p = os.path.join(run_dir, name)
        if os.path.isfile(p):
            try:
                return _load(p)
            except (OSError, ValueError):
                return None
    return None


def _link(path, label):
    return '<a href="%s">%s</a>' % (html.escape(path), html.escape(label))


def _fmt(value):
    if value is None:
        return "—"
    if isinstance(value, float):
        return "%.6g" % value
    return html.escape(str(value))


def build_dashboard(run_dirs, title="YueJian Evaluation Agent Workbench", base_dir=None):
    if not run_dirs:
        raise AgentError("dashboard needs at least one run directory")
    base_dir = os.path.abspath(base_dir or os.path.dirname(os.path.abspath(run_dirs[0])))
    rows = []
    for run_dir in run_dirs:
        run = summarize_run(run_dir)
        diag = _read_diag(run_dir) or {}
        files = []
        for name, label in (("agent_report.md", "report"), ("run.json", "run"),
                            ("diagnosis.json", "diagnosis"), ("span_diagnosis.json", "span diagnosis")):
            p = os.path.join(os.path.abspath(run_dir), name)
            if os.path.isfile(p):
                files.append(_link(os.path.relpath(p, base_dir).replace("\\", "/"), label))
        rows.append({
            "run": run,
            "diag": diag,
            "links": " · ".join(files) or "—",
        })
    completed = sum(1 for r in rows if r["run"].get("status") == "completed")
    failed = sum(1 for r in rows if r["run"].get("status") == "failed")
    models = sorted({str(r["run"].get("model")) for r in rows if r["run"].get("model")})
    body = []
    for item in rows:
        r, d = item["run"], item["diag"]
        status = html.escape(str(r.get("status")))
        status_class = "ok" if status == "completed" else "bad"
        key = _key_metric(r.get("metrics") or {})
        n_err = d.get("n_errors")
        supports_err = d.get("supports_errors")
        dom = d.get("dominant_error") or {}
        dom_text = "—"
        if dom:
            dom_text = "%s → %s (%s)" % (dom.get("gold"), dom.get("predicted_as"), dom.get("count"))
        body.append(
            "<tr>"
            "<td><code>%s</code></td>"
            "<td>%s</td><td>%s</td><td>%s</td>"
            "<td class=\"%s\">%s</td>"
            "<td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td>"
            "</tr>" % (
                html.escape(str(r.get("run_id"))), html.escape(str(r.get("task"))),
                html.escape(str(r.get("model"))), html.escape(str(r.get("dataset"))),
                status_class, status, html.escape(str(r.get("exit_code"))), _fmt(key),
                _fmt(n_err), _fmt(supports_err), html.escape(str(dom_text)), item["links"]))
    doc = """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>%s</title>
<style>
body{font-family:-apple-system,Segoe UI,Microsoft YaHei,sans-serif;margin:24px;color:#18212b;background:#f6f8fa}
h1{margin:0 0 4px;font-size:22px}.sub{color:#5d6b7a;margin-bottom:18px}
.cards{display:flex;gap:12px;margin-bottom:18px}.card{background:#fff;border:1px solid #dde4ea;border-radius:8px;padding:12px 16px;min-width:120px}
.card b{display:block;font-size:22px}table{border-collapse:collapse;width:100%%;background:#fff}
th,td{border:1px solid #dde4ea;padding:8px;text-align:left;vertical-align:top;font-size:13px}
th{background:#eef3f7}.ok{color:#087a45;font-weight:600}.bad{color:#b42318;font-weight:600}
code{font-size:12px;word-break:break-all}.note{color:#5d6b7a;font-size:12px;margin-top:12px}
</style></head><body>
<h1>%s</h1><div class="sub">Real run artifacts only · no synthetic metrics · no network</div>
<div class="cards"><div class="card">runs<b>%d</b></div><div class="card">completed<b>%d</b></div>
<div class="card">failed<b>%d</b></div><div class="card">models<b>%s</b></div></div>
<table><thead><tr><th>run</th><th>task</th><th>model</th><th>dataset</th><th>status</th>
<th>exit</th><th>key metric</th><th>errors</th><th>supports errors</th><th>dominant error</th><th>artifacts</th></tr></thead>
<tbody>%s</tbody></table>
<div class="note">key metric: relation uses macro_f1 when present, otherwise the average F1 of classes with gold support; span uses F1. Empty values mean the run artifact did not carry that field.</div>
</body></html>""" % (
        html.escape(title), html.escape(title), len(rows), completed, failed,
        html.escape(", ".join(models) or "—"), "\n".join(body))
    return doc


def write_dashboard(run_dirs, out_path, title="YueJian Evaluation Agent Workbench"):
    doc = build_dashboard(run_dirs, title=title, base_dir=os.path.dirname(os.path.abspath(out_path)))
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(doc)
    return out_path
