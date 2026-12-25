#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""results_dashboard — render audit JSON (e.g. knob_audit) into ONE self-contained HTML.

Visualization workbench item: turn machine reports into a single offline HTML page with
per-class F1 bars (before vs after), macro deltas and harm flags. No JS, no external
assets -> the file can be opened anywhere / attached to a contest submission.

Supported input schema (knob_audit.audit output):
  {"sets": [{"name","n","macro_before","macro_after","macro_delta_pp",
             "per_class": {"<cls>": {"F1_before","F1_after","delta"}}, "harmful", ...}],
   "summary": {"mean_macro_delta_pp", "any_harmful", ...}, "knob": {...}}

CLI:
  python -m yuejian_tools.results_dashboard --in audit.json [--in more.json ...] \
      [--out dash.html] [--title "..."]

Run knob_audit with --out and feed it here, e.g.:
  python -m yuejian_tools.knob_audit --set "n05|d.jsonl|p.jsonl" --down-insufficient .5 --out a.json
  python -m yuejian_tools.results_dashboard --in a.json --out dash.html
"""
import argparse
import html
import json
import os
import sys


def _load(path):
    with open(path, encoding="utf-8-sig") as fh:
        return json.load(fh)


def _bar(pct, color):
    pct = max(0.0, min(100.0, pct * 100.0))
    return ('<div style="background:#eee;border-radius:3px;height:14px;width:100%%;">'
            '<div style="background:%s;height:14px;border-radius:3px;width:%.1f%%;"></div></div>'
            % (color, pct))


def _set_card(s):
    rows = []
    for c, pc in s.get("per_class", {}).items():
        d = pc.get("delta", 0.0)
        col = "#4c9a2a" if d > 0 else ("#c0392b" if d < 0 else "#888")
        rows.append(
            "<tr><td>%s</td>"
            "<td style='width:38%%'>%s</td><td>%.3f</td>"
            "<td style='width:38%%'>%s</td><td>%.3f</td>"
            "<td style='color:%s'>%+.3f</td></tr>"
            % (html.escape(c), _bar(pc.get("F1_before", 0), "#9bb"), pc.get("F1_before", 0),
               _bar(pc.get("F1_after", 0), "#6a9"), pc.get("F1_after", 0), col, d))
    harm = s.get("harmful")
    badge = ("<span style='color:#c0392b;font-weight:bold'>⚠ 有类下跌</span>" if harm
             else "<span style='color:#4c9a2a;font-weight:bold'>✓ 无伤害</span>")
    return (
        "<div style='border:1px solid #ddd;border-radius:8px;padding:14px;margin:12px 0'>"
        "<h3 style='margin:0 0 6px'>%s <small style='color:#666'>(n=%s)</small> %s</h3>"
        "<div>macro %.4f → %.4f &nbsp; <b style='color:%s'>%+.2f pp</b></div>"
        "<table style='border-collapse:collapse;width:100%%;margin-top:8px;font-size:13px'>"
        "<tr><th align=left>类</th><th>F1 前</th><th></th><th>F1 后</th><th></th><th>Δ</th></tr>"
        "%s</table></div>"
        % (html.escape(str(s.get("name"))), s.get("n"), badge,
           s.get("macro_before", 0), s.get("macro_after", 0),
           ("#4c9a2a" if s.get("macro_delta_pp", 0) >= 0 else "#c0392b"), s.get("macro_delta_pp", 0),
           "".join(rows)))


def build(payloads, title="YueJian Eval — 审计可视化"):
    parts = []
    for p in payloads:
        knob = p.get("knob")
        if knob:
            parts.append("<div style='color:#555;font-size:13px'>旋钮: %s</div>"
                         % html.escape(json.dumps(knob, ensure_ascii=False)))
        summ = p.get("summary")
        if summ:
            parts.append("<div style='margin:6px 0;font-size:14px'>汇总: sets=%s, 均值Δmacro <b>%+.2f pp</b>, any_harmful=<b>%s</b></div>"
                         % (summ.get("n_sets"), summ.get("mean_macro_delta_pp", 0), summ.get("any_harmful")))
        for s in p.get("sets", []):
            parts.append(_set_card(s))
    return ("<!DOCTYPE html><html lang='zh'><head><meta charset='utf-8'>"
            "<title>%s</title></head><body style=\"font-family:-apple-system,Segoe UI,Roboto,sans-serif;"
            "max-width:900px;margin:24px auto;color:#222\">"
            "<h1 style='margin:0 0 4px'>%s</h1>"
            "<div style='color:#666;font-size:13px;margin-bottom:12px'>"
            "自包含离线报告 · 无 JS / 无外部资源 · 由 results_dashboard 生成</div>%s"
            "</body></html>" % (html.escape(title), html.escape(title), "".join(parts)))


def main(argv=None):
    ap = argparse.ArgumentParser(prog="results_dashboard", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--in", action="append", required=True, dest="inputs")
    ap.add_argument("--out", default=None)
    ap.add_argument("--title", default="YueJian Eval — 审计可视化")
    a = ap.parse_args(argv)
    doc = build([_load(x) for x in a.inputs], a.title)
    if a.out:
        with open(a.out, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(doc)
        print(json.dumps({"out": a.out, "bytes": len(doc.encode("utf-8")),
                          "self_contained": ("http" not in doc.split("<body")[0])}, ensure_ascii=False))
    else:
        sys.stdout.write(doc)
    return 0


if __name__ == "__main__":
    sys.exit(main())
