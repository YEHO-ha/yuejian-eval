#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""calib_audit_report — one-shot offline "calibration + data-audit" workbench report.

Ties together the verified r468-r481 research plugins:
  * per-view macro-F1 / accuracy (error_attrib.diagnose)
  * label-free auto-calibration decision + macro before/after (calib_auto.adjust_probs)
  * multi-view label-noise triage buckets (error_attrib.triage) when >=2 prob views

Row: data {id,claim,evidence,gold}; probs {order,probs} aligned by row order.

CLI:
  python -m yuejian_tools.calib_audit_report --data set.jsonl --probs p1.jsonl \
      [--probs p2.jsonl ...] --label refutes [--auto-calib-trigger .28 --out r.json --html r.html]
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import error_attrib as ea  # noqa: E402
import calib_auto as ca  # noqa: E402


def _load(path):
    rows = []
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def build(data, views, label, trigger=0.28, weight=2.5, ratio=0.6, down_insufficient=1.0,
          target_class="supports"):
    if not views:
        raise ValueError("need >=1 prob view")
    for j, v in enumerate(views):
        if len(v) != len(data):
            raise ValueError("view %d len %d != data %d" % (j, len(v), len(data)))
    per_view = []
    for j, v in enumerate(views):
        rep = ea.diagnose(data, v, label)
        per_view.append({"view": j, "macro_f1": rep["macro_f1"],
                         "accuracy": rep["accuracy"], "per_class": rep["per_class"]})
    adj, info = ca.adjust_probs(views[0], trigger, weight, ratio, down_insufficient, target_class)
    before = ea.diagnose(data, views[0], label)
    after = ea.diagnose(data, adj, label)
    ac = dict(info)
    ac.update({"macro_before": before["macro_f1"], "macro_after": after["macro_f1"],
               "delta_pp": round(100 * (after["macro_f1"] - before["macro_f1"]), 2),
               "per_class_after": after["per_class"]})
    out = {"n": len(data), "label": label, "views": len(views),
           "per_view": per_view, "auto_calib": ac,
           "note": "macro-F1 over gold order; auto_calib scenario switch (mean_p_supports<trigger); not a global gain"}
    if len(views) >= 2:
        out["triage"] = ea.triage(data, views, label, overlap_min=0.20)
    return out


def render_html(rep, title="校准与数据审计报告"):
    def esc(x):
        return str(x).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    rows = []
    for v in rep["per_view"]:
        pc = ", ".join("%s P%.3f R%.3f F%.3f" % (c, d["P"], d["R"], d["F1"]) for c, d in v["per_class"].items())
        rows.append("<tr><td>view %d</td><td>%.4f</td><td>%.4f</td><td>%s</td></tr>" %
                    (v["view"], v["macro_f1"], v["accuracy"], esc(pc)))
    ac = rep["auto_calib"]
    tri = rep.get("triage")
    tri_html = ""
    if tri:
        trows = []
        for k, d in tri["buckets"].items():
            trows.append("<tr><td>%s</td><td>%d</td><td>%s</td><td>%s</td></tr>" %
                         (k, d.get("n", 0), d.get("frac_of_label", "-"),
                          d.get("mean_bigram_overlap", "-")))
        tri_html = ("<h2>多视图标签噪声分桶（label=%s）</h2>"
                    "<p>recall_multiview=%s，recall_if_exclude_suspected=%s（一致性=噪声代理，非金标）</p>"
                    "<table><tr><th>桶</th><th>n</th><th>占比</th><th>均重叠</th></tr>%s</table>" %
                    (esc(rep["label"]), tri.get("recall_multiview"),
                     tri.get("recall_if_exclude_suspected"), "".join(trows)))
    return """<!doctype html><html lang="zh"><head><meta charset="utf-8"><title>%s</title>
<style>body{font-family:system-ui,Arial,sans-serif;margin:24px;color:#222}
table{border-collapse:collapse;margin:8px 0}th,td{border:1px solid #ccc;padding:4px 8px;font-size:13px}
th{background:#f0f0f0}h1{font-size:20px}h2{font-size:16px;margin-top:20px}
.note{color:#666;font-size:12px}</style></head><body>
<h1>%s</h1>
<p class="note">n=%d　label=%s　views=%d</p>
<h2>各视图指标</h2>
<table><tr><th>view</th><th>macro-F1</th><th>accuracy</th><th>per-class (P/R/F1)</th></tr>%s</table>
<h2>自动校准（label-free 场景开关）</h2>
<table><tr><th>enabled</th><th>mean_p_supports</th><th>触发阈值</th><th>macro 前</th><th>macro 后</th><th>Δpp</th></tr>
<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr></table>
<p class="note">%s</p>
%s
</body></html>""" % (
        esc(title), esc(title), rep["n"], esc(rep["label"]), rep["views"],
        "".join(rows),
        ac.get("enabled"), ac.get("mean_p_supports"), ac.get("trigger"),
        ac.get("macro_before"), ac.get("macro_after"), ac.get("delta_pp"),
        esc(rep.get("note", "")), tri_html)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="calib_audit_report", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True)
    ap.add_argument("--probs", action="append", required=True)
    ap.add_argument("--label", required=True)
    ap.add_argument("--auto-calib-trigger", type=float, default=0.28)
    ap.add_argument("--weight", type=float, default=2.5)
    ap.add_argument("--ratio", type=float, default=0.6)
    ap.add_argument("--down-insufficient", type=float, default=1.0)
    ap.add_argument("--target-class", default="supports")
    ap.add_argument("--out", default=None)
    ap.add_argument("--html", default=None)
    a = ap.parse_args(argv)
    rep = build(_load(a.data), [_load(p) for p in a.probs], a.label,
                a.auto_calib_trigger, a.weight, a.ratio, a.down_insufficient,
                a.target_class)
    if a.out:
        json.dump(rep, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    if a.html:
        open(a.html, "w", encoding="utf-8").write(render_html(rep))
    print(json.dumps(rep, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
